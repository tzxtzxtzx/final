"""Re-check patch prefixes independently of the AST fragment parser."""
import re
from autosmt_run import predictions,DATA,DIR,load,write,signature


def scan(p):
    selected=False
    counters=dict(files=0,removed=0,added=0,other_old=0,other_new=0)
    python=False
    for line in p.splitlines():
        if line.startswith('diff --git '):
            selected=python=False
        if line.startswith('+++ '):
            path=line[4:].split('\t')[0]
            python=path.endswith('.py')
            selected=python and bool({'tests','test','testing'}&set(path.split('/')[:-1]))
            counters['files']+=int(selected)
        if python and line[:1] in ('+','-') and re.search(r'\bassert\w*',line[1:]):
            label=('removed' if line[0]=='-' else 'added') if selected else (
                    'other_old' if line[0]=='-' else 'other_new')
            counters[label]+=1
    return counters


def main():
    sources={'sonar':predictions(DATA/'full_sonar.jsonl'),'sage':predictions(DATA/'sage_valid.json')}
    rows=[]
    for r in load('autosmt_inventory'):
        if r['layer']=='reference' or r['status']!='included':
            continue
        t,a=r['task'],r['agent']
        p=sources[a][t] if r['layer']=='supplement' else (DIR/a/(t+'.diff')).read_text(encoding='utf8')
        if signature(p)!=r['sha']:
            raise ValueError('patch changed')
        result=scan(p)
        if any(result.values()):
            rows.append(dict(task=t,agent=a,**result))
    write('autosmt_audit.csv',rows)
    print(len(rows),{k:sum(r[k] for r in rows) for k in result})


if __name__=='__main__':
    main()
