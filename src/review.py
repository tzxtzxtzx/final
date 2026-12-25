"""Build an offline, initially unlabelled worksheet from raw records, never from AI labels."""
from pathlib import Path
import json
from audit import read, original, digest, require, DATA, OUT, TABLE


def payload():
    actions = {}
    for r in read(TABLE/'actions.csv'):
        actions.setdefault((r['agent'],r['instance_id']),[]).append(r)
    sources = {(r['agent'],r['instance_id']):r['sha256'] for r in read(OUT/'sources.csv')}
    runs = []
    for s in read(OUT/'summary.csv'):
        a,t = key = s['agent'],s['instance_id']
        body = (DATA/'raw'/a/(t+'.json')).read_bytes()
        require(digest(body)==sources[key],key)
        raw = json.loads(body)
        steps = []
        for i,j,call,command,obs in original(a,raw):
            if call is not None:
                item, = [x for x in raw[i]['tool_calls'] if x['id']==call]
                if item['function']['name']=='execute_bash':
                    command = json.loads(item['function']['arguments'])['command']
                else:
                    command = item['function']['name']+'\n'+item['function']['arguments']
            steps.append(dict(index=i,reply=j,call=call,cmd=command,obs=obs))
        require(len(steps)==len(actions[key])==int(s['raw_steps']),key)
        checks = []
        for n,(step,r) in enumerate(zip(steps,actions[key]),1):
            require(step['index']==int(r['source_index']) and n==int(r['step']),(key,n))
            checks.append([r['event'],r['has_error']])
        runs.append(dict(id=s['audit_id'],name=a+' / '+t,raw='data/raw/'+a+'/'+t+'.json',
                         sha256=sources[key],steps=steps,checks=checks))
    cases = []
    notes = Path('docs/audit.md').read_text(encoding='utf8').splitlines()
    for row in read(OUT/'outcomes.csv'):
        cid = row['case_id']
        comment, = [line for line in notes if line.startswith('- **'+cid+' ')]
        logs = json.loads((DATA/'audit'/(cid+'.json')).read_bytes())
        for entry in logs:
            evidence, = [r for r in read(OUT/'evidence.csv') if r['case_id']==cid and int(r['step'])==entry['step']]
            require(digest(entry['observation'].encode())==evidence['observation_sha256'],cid)
        cases.append(dict(id=cid,row=row,logs=logs,comment=comment.replace('**','').replace(chr(96),'')[2:]))
    return dict(runs=runs,cases=cases)


def main():
    content = json.dumps(payload(),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    version = digest(content.encode())[:16]
    html = Path(__file__).with_name('review.html').read_text(encoding='utf8')
    dst = DATA/'audit'/'开始复核.html'
    if dst.exists():
        old = dst.read_text(encoding='utf8')
        previous = old.split('<script id="data" type="application/json">',1)[1].split('</script>',1)[0]
        old_version = digest(previous.encode())[:16]
        if old_version != version:
            archive = dst.with_name(f'review-{old_version}.html')
            if not archive.exists():
                archive.write_bytes(dst.read_bytes())
            elif archive.read_text(encoding='utf8') != old:
                raise ValueError('Existing review archive differs. Preserve both pages before updating.')
    dst.write_text(html.replace('__VERSION__',version).replace('__DATA__',content),encoding='utf8')
    print(dst,version)


if __name__=='__main__':
    main()
