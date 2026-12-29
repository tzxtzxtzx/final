"""Read-only search for removed checks near failing test methods."""
import re,json,hashlib
from collections import Counter
from benchmark import write


def candidates(text):
    method=path=''
    found=set()
    for line in text.splitlines():
        if line.startswith('diff --git '):
            path=line.partition(' b/')[2]
        if line.startswith(('diff --git ','@@ ')):
            method=''
        match=re.search(r'\bdef (test_\w+)\(',line)
        if match and line.startswith((' ','-','@@ ')):
            method=match[1]
        if ('/tests/' in path or path.startswith('tests/')) and re.match(r'^-\s*(?:with\b.*)?(?:self\.assert\w+\(|assert\b|pytest\.raises\()',line):
            found.add((path,method))
    return found


def scan():
    from real_inputs import CACHE,BASE,ROOT,AGENTS
    seen=set()
    counts=Counter()
    for agent in AGENTS:
        for root in (CACHE,BASE,ROOT/'logs'):
            for path in sorted((root/agent).glob('*/patch.diff')):
                task=path.parent.name
                rp=path.with_name('report.json')
                if (task,agent) in seen or not rp.exists():
                    continue
                seen.add((task,agent))
                r=json.loads(rp.read_bytes())[task]
                raw=path.read_bytes()
                if not raw.strip() or r.get('resolved') or not r.get('patch_successfully_applied'):
                    continue
                counts['unresolved']+=1
                fail=[s for role in ['FAIL_TO_PASS','PASS_TO_PASS']
                      for s in r.get('tests_status',{}).get(role,{}).get('failure',[])]
                methods=set(candidates(raw.decode(errors='replace')))
                if methods:
                    counts['edited']+=1
                for path,method in sorted(methods):
                    for label in fail:
                        for name in re.findall(r'\btest_\w+(?=\s*\(|\[|$)',label):
                            if name==method or (not method and (path in label or path[:-3].replace('/','.').removeprefix('tests.') in label)):
                                yield dict(agent=agent,task=task,method=name,path=path,patch=hashlib.sha256(raw).hexdigest())
    print(counts)


if __name__=='__main__':
    hits=[dict(items) for items in dict.fromkeys(tuple(r.items()) for r in scan())]
    print(len(hits))
    write('loss_candidates.csv',hits)
