"""Build a private, offline supplement. Run from the project root."""
import json
import sys
from pathlib import Path

from audit import DATA, OUT, digest, read, require
from check_review import summary
from review import payload


def main(export):
    root = DATA / 'audit'
    page = (root / '开始复核.html').read_text(encoding='utf8')
    content = page.split('<script id="data" type="application/json">')[1].split('</script>')[0]
    data = json.loads(content)
    version = digest(content.encode())[:16]
    source = export.read_bytes()
    state = json.loads(source)
    issues = summary(state, data, version)['cases_to_review']
    require(data == json.loads(json.dumps(payload())), '页面与当前材料不符')
    sources = {(r['agent'], r['instance_id']): r for r in read(OUT / 'sources.csv')}
    cards = []
    for run in data['runs']:
        key = run['id']
        obj = json.loads(Path(run['raw']).read_bytes())
        rows = []
        for n, step in enumerate(run['steps'], 1):
            i, j = step['index'], step['reply']
            if isinstance(obj, list):
                calls = [c for c in obj[i]['tool_calls'] if c['id'] == step['call']]
                require(len(calls) == 1 and obj[j]['tool_call_id'] == step['call'], key)
                raw = [calls[0], obj[j]]
            else:
                r = obj['trajectory'][i]
                raw = {k: r.get(k) for k in ('action', 'observation')}
            old = state['answers'][f'{key}-{n}']
            rows.append([i, j, raw, step, '?' in (old['label'], old['error'])])
        cards.append(dict(id=key, title=run['name'], path=run['raw'], rows=rows,
                          note=state['verdicts'][key], sha=run['sha256']))
    for c in data['cases']:
        key, row = c['id'], c['row']
        if key not in issues:
            continue
        a, t = row['agent'], row['instance_id']
        hashes = sources[a, t]
        directory = DATA / 'oracle' / a / t
        path = DATA / 'raw' / a / (t + '.json')
        for file, field in [(path, 'sha256'), (directory/'patch.diff', 'patch_sha256'),
                            (directory/'report.json', 'report_sha256')]:
            require(digest(file.read_bytes()) == hashes[field], str(file))
        ref = DATA / 'oracle' / 'references' / (t + '.json')
        base = json.loads(ref.read_bytes())['rows'][0]['row']
        require(base['instance_id'] == t, key)
        sections = {}
        if key == 'P09-S':
            raw = json.loads(path.read_bytes())
            sections['第 117 步及退出状态'] = {**{k: raw['trajectory'][116].get(k)
                                             for k in ('action', 'observation')},
                                          'exit_status': raw['info']['exit_status']}
        for name, patch in [('提交', (directory/'patch.diff').read_text(encoding='utf8')),
                            ('参考', base['patch'])]:
            sections[name+'文件头'] = '\n'.join(x for x in patch.splitlines() if x.startswith('diff --git '))
            sections[name+'完整补丁'] = patch
        sections['官方报告'] = json.loads((directory/'report.json').read_bytes())[t]
        cards.append(dict(id=key, title=a+' / '+t, path=path.as_posix(),
                          note=state['answers'][key+'-1']['note'], sections=sections,
                          comment=c['comment'], directory=directory.as_posix(), ref=ref.as_posix()))
    bundle = dict(version=version, source=digest(source), cards=cards)
    template = Path(__file__).with_suffix('.html').read_text(encoding='utf8')
    target = root / '最终核对.html'
    target.write_text(template.replace('__BUNDLE__', json.dumps(bundle, ensure_ascii=False)
                                       .replace('<', r'\u003c')), encoding='utf8')
    print(target, version, len(cards), sum(len(x.get('rows', [])) for x in cards))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
