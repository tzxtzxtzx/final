"""Read archived output only. Never infer exit status from success words."""
import json,re
from whole_context import archive
from whole_inputs import steps,DATA,load,write,digest,signature,path

RUN=re.compile(r'^(?:cd\s+[^;&|\n]+\s*&&\s*)?(?:python(?:3(?:\.\d+)?)?|[\w./-]+/python3?)\s+([\w./-]+\.py)\s*$')
FAIL=re.compile(r'(?im)^\s*(?:error:\s*)?AssertionError\b')
DONE=re.compile(r'(?i)\b(?:all (?:the )?(?:tests?|checks?|cases?|test cases?)(?: (?:have|are|were))? (?:completed|done|passed|successful|finished)|tests? completed|testing complete)\b')
STATUS=re.compile(r'(?i)\[command finished with exit code\s+(-?\d+)\]')


def classify(o):
    o=re.sub(r'\x1b\[[\d;]*m','',o).replace('\r','')
    errors=list(FAIL.finditer(o))
    done=list(DONE.finditer(o))
    codes=STATUS.findall(o)
    return dict(error=int(bool(errors)),completed=int(bool(done)),
                after=int(bool(errors and done and done[-1].start()>errors[-1].start())),
                traceback=int('Traceback (most recent call last)' in o),
                code=codes[-1] if len(codes)==1 else '')


def corpus():
    yield from archive()
    for v in load('whole_manifest'):
        blob=path(v['agent'],v['task']).read_bytes()
        if digest(blob)!=v['sha']:
            raise ValueError('archive changed')
        yield v['task'],v['agent'],'expanded',blob


def main():
    rows=[]
    for t,a,layer,blob in corpus():
        for k,c,o,args in steps('sweagent' if layer=='external' else a,json.loads(blob)):
            run=RUN.fullmatch(c.strip())
            if run:
                rows.append(dict(task=t,agent=a,layer=layer,step=k,file=signature(run[1]),
                                 observation=digest(o.encode()),**classify(o)))
    write('signal_runs.csv',rows)
    print(len(rows),sum(v['error'] for v in rows),sum(v['after'] for v in rows))


if __name__=='__main__':
    main()
