"""Read-only cross-check of the frozen audit sample, raw logs and local exports."""
import argparse
import csv
import hashlib
import json
import random
from html import escape
from pathlib import Path

from settings import CONFIG, SEED, SUB


def check(ok, where):
    if not ok:
        raise ValueError(where)


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def enumerate_raw(agent, obj):
    if agent == 'sweagent':
        for i, row in enumerate(obj['trajectory']):
            yield i, i, None, row['action'], row.get('observation') or ''
        return
    replies = {}
    for j, msg in enumerate(obj):
        if msg['role'] == 'tool':
            token = msg['tool_call_id']
            check(token and token not in replies, ('duplicate reply', j))
            content = msg['content']
            if isinstance(content, list):
                content = '\n'.join(part.get('text', '') for part in content)
            replies[token] = j, content
    for i, msg in enumerate(obj):
        if msg['role'] != 'assistant':
            continue
        for call in msg.get('tool_calls') or []:
            token = call['id']
            check(token in replies, ('missing reply or duplicate call', i))
            j, obs = replies.pop(token)
            check(j > i, ('reply order', i))
            fn = call['function']
            cmd = (json.loads(fn['arguments'])['command'] if fn['name'] == 'execute_bash'
                   else fn['name'] + '\n' + fn['arguments'])
            yield i, j, token, cmd, obs
    check(not replies, 'unpaired replies')


def verify(primary, extra, preview=False):
    audit = Path('data/audit')
    text = (audit / '开始复核.html').read_text(encoding='utf8')
    body = text.split('<script id="data" type="application/json">')[1].split('</script>')[0]
    page = json.loads(body)
    raw = primary.read_bytes()
    first, second = json.loads(raw), json.loads(extra.read_bytes())
    check(first['version'] == second['version'] == sha(body.encode())[:16], 'version')
    check(second['type'] == 'supplement-v1' and second['source'] == sha(raw), 'parent')
    runs = page['runs']
    ids = [r['id'] for r in runs]
    check(ids == [f'A{i:02}' for i in range(1, 11)], 'audit IDs')
    cases = {c['id'] for c in page['cases']}
    check(len(cases) == 20, 'cases')
    answers = first['answers']
    pending = {c for c in cases if answers[c+'-1']['label'] != 'ok'}
    follow = second['answers']
    check(set(follow) == set(ids) | pending, 'supplement IDs')
    for k, item in follow.items():
        choices = (['逐项核对完整', '发现遗漏、重复或错配'] if k in ids
                   else ['原叙述有依据', '需要更正'])
        check(item['result'] in choices + ['仍存疑'] and item['note'].strip() and item['time'], k)
    base = Path('results/paired_60')
    features = table(base/'features.csv')
    actions = table(base/'actions.csv')
    steps = table('audit/steps.csv')
    sources = {(s['agent'], s['instance_id']):s['sha256'] for s in table('audit/sources.csv')}
    rng = random.Random(SEED)
    sample = [(a, t) for a in SUB for t in rng.sample(
        sorted(r['instance_id'] for r in features if r['agent'] == a), CONFIG['review_per_agent'])]
    expected = {c+'-1' for c in cases}
    sheet = ['<!doctype html><meta charset="utf-8"><title>原件索引速查</title>',
             '<style>body{font:16px/1.6 system-ui;margin:3%;color:#143047}nav{position:sticky;top:0;background:white;padding:10px}a{margin-right:12px}details{border-bottom:1px solid #ddd}summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere}h2{scroll-margin-top:70px}</style>',
             '<nav>'+''.join(f'<a href="#{k}">{k}</a>' for k in ids)+'</nav>',
             '仅供本机查阅。每行依次为页面步号、原件动作与回复下标、分歧提示、原始命令开头。展开看命令及反馈。分歧不等于错类。请另开原件检查是否漏步。']
    for run, (agent, task) in zip(runs, sample, strict=True):
        key = run['id']
        path = Path('data/raw')/agent/(task+'.json')
        data = path.read_bytes()
        check(path.as_posix() == run['raw'] and sha(data) == sources[agent, task] == run['sha256'], key)
        events = [r for r in actions if (r['agent'],r['instance_id']) == (agent,task)]
        log = [r for r in steps if r['audit_id'] == key]
        if preview:
            sheet.append(f'<h2 id="{key}">{key}　{escape(task)}　{len(log)} 步</h2>'
                         f'<a target="_blank" rel="noopener" href="../../{escape(path.as_posix())}">打开原件</a>')
        diffs = {'label':[], 'error':[], '?':[]}
        rows = zip(enumerate_raw(agent, json.loads(data)), run['steps'], events, log,
                   run['checks'], strict=True)
        for n, ((i,j,token,cmd,obs), display, event, entry, labels) in enumerate(rows, 1):
            ident = f'{key}-{n}'
            expected.add(ident)
            check(display == dict(index=i, reply=j, call=token, cmd=cmd, obs=obs), ident)
            check(int(event['step']) == int(entry['step']) == n and
                  int(entry['source_index']) == int(event['source_index']) == i and
                  int(entry['reply_index']) == j, ident)
            check(labels == [event['event'], event['has_error']], ident)
            for name, label in zip(('label','error'), labels):
                value = answers[ident][name]
                if value != label:
                    diffs['?' if value == '?' else name].append(n)
            if preview:
                flags = ' '.join(s for s, col in [('类别分歧','label'), ('错误分歧','error'),
                                                   ('存疑','?')] if n in diffs[col])
                head = escape(' '.join(cmd.split())[:95] or '（空动作）')
                sheet.append(f'<details><summary>{n}　[{i} → {j}]　<mark>{flags}</mark> {head}</summary>'
                             f'<pre>{escape(token or "")}\n{escape(cmd)}\n\n{escape(obs)}</pre></details>')
        print(key, len(log), *(sorted(set(v)) for v in diffs.values()), follow[key]['result'])
    check(set(answers) == expected, 'answer IDs')
    for k in sorted(pending):
        print(k, follow[k]['result'])
    if preview:
        (audit/'原件索引速查.html').write_text('\n'.join(sheet), encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('primary', type=Path)
    parser.add_argument('extra', type=Path)
    parser.add_argument('--preview', action='store_true', help='Write a private local HTML index')
    args = parser.parse_args()
    verify(args.primary, args.extra, args.preview)
