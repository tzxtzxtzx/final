"""Score paired outcomes only when both reference runs are accepted."""
from itertools import product
from benchmark import load,write


def classify(r):
    a,b=r['A'],r['B']
    if len(a)!=len(b):
        raise ValueError('unpaired mutants')
    if not a:
        return 'missing'
    gain=b.count('P')<a.count('P')
    if r['ref']!='PP':
        return 'invalid_rise' if gain else 'invalid'
    if r['skips'].split('>')[0]!=r['skips'].split('>')[-1]:
        return 'review'
    if 'E' in a+b:
        return 'error_review'
    return 'rise' if gain else 'other'


def model(params):
    """Abstract argument sequences, not executions of Django or psql."""
    p=list(params)
    expected=p+['db']
    return [int(x!=expected) for x in (['db']+p,['db'],p*2+['db'],p[::-1]+['db'])]


def sweep():
    for n in range(5):
        for p in product('xy',repeat=n):
            base,m1,m2,m3=model(p)
            yield dict(length=n,args=''.join(p),base=base,m1=m1,m2=m2,m3=m3)


def trace_candidates():
    import re,json
    from transfer import events,trace
    for r in load('transfer_pairs'):
        if (r['test'],r['src'],r['before'],r['after'])!=('1','0','pass','fail'):
            continue
        seq=list(events.openhands(json.loads(trace(r['agent'],r['task'])[0].read_bytes())))
        a,b=[seq[int(r[k])-1] for k in ('first','second')]
        assert a[1].strip()==b[1].strip()
        x,y=[int(re.findall(r'Ran (\d+) test',z[2])[-1]) for z in (a,b)]
        yield dict(agent=r['agent'],task=r['task'],first=r['first'],second=r['second'],
                   old=x,new=y,failures='|'.join(re.findall(r'^(?:FAIL|ERROR): (\w+)',b[2],re.M)))


if __name__=='__main__':
    write('oracle_check.csv',[dict(task=r['task'],pair=r['pair'],ref=r['ref'],base=r['base'],
          n=len(r['A']),raw_A=len(r['A'])-r['A'].count('P'),raw_B=len(r['B'])-r['B'].count('P'),
          decision=classify(r)) for r in load('loss_audit')])
    write('oracle_model.csv',list(sweep()))
    write('oracle_traces.csv',list(trace_candidates()))
