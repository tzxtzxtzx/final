"""Compare evidence filters on a fixed set of passing SWE-agent calls."""
from statistics import mean
from collections import Counter, defaultdict
from contrast import write, OUT
from csv import DictReader


def load(name):
    with (OUT/(name+'.csv')).open(encoding='utf8') as f:
        return list(DictReader(f))


def main():
    calls = {(r['task'],r['step']):r for r in load('tests') if r['agent']=='sweagent'}
    methods = {
        'any_pass':lambda r: True,
        'last_source':lambda r: r['later_source_edit']=='0',
        'last_source_and_test':lambda r: r['later_source_edit']==r['later_test_edit']=='0',
        'replay_and_test':lambda r: r['same_source']=='1' and r['later_test_edit']=='0'}
    rows, audits = [], []
    for sample in ['original','extension','all']:
        for name,method in methods.items():
            by_task = defaultdict(list)
            cm = Counter()
            for x in load('snapshots'):
                if x['summary']!='pass' or x['stable']!='1' or (sample!='all' and x['sample']!=sample):
                    continue
                key = x['task'],x['step']
                if key not in calls:
                    continue
                r = calls[key]
                if r['summary']!='pass':
                    raise ValueError(key)
                y,p = int(x['same_both']),int(method(r))
                if sample=='all':
                    audits.append(dict(task=key[0],step=key[1],method=name,truth=y,keep=p))
                cm[y,p] += 1
                by_task[x['task']].append(int(y!=p))
            rows.append(dict(sample=sample,method=name,tasks=len(by_task),calls=sum(cm.values()),
                             tp=cm[1,1],fp=cm[0,1],fn=cm[1,0],tn=cm[0,0],
                             precision=cm[1,1]/(cm[1,1]+cm[0,1]),recall=cm[1,1]/(cm[1,1]+cm[1,0]),
                             macro_error=mean(mean(v) for v in by_task.values()),
                             tasks_with_errors=sum(any(v) for v in by_task.values())))
    write('benchmark.csv',rows)
    repos = sorted({r['task'].rsplit('-',1)[0] for r in audits})
    checks = []
    for omitted in repos:
        for method in methods:
            errors = defaultdict(list)
            for r in audits:
                task = r['task']
                if r['method']==method and task.rsplit('-',1)[0]!=omitted:
                    errors[task].append(r['truth']!=r['keep'])
            checks.append(dict(omit_repo=omitted,method=method,n=len(errors),
                               macro_error=mean(mean(v) for v in errors.values())))
    write('leave_repo.csv',checks)


if __name__=='__main__':
    main()
