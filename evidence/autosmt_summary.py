"""Keep frozen, diagnostic and conservative results separate."""
from collections import Counter
from benchmark import load,write

DECIDED={'both','equal','narrower','wider'}


def summarize():
    units={v['unit']:v for v in load('autosmt_units')}
    text={(v['unit'],v['group']):v for v in load('autosmt_text')}
    for stage in ('frozen','text','strict'):
        rows=[]
        for row in load('autosmt_results'):
            v=units[row['unit']]
            if stage!='frozen':
                extra=text.get((row['unit'],row['group']))
                if extra and row['status']=='unknown' and not extra['conflicts']:
                    row['status']=extra['status']
            if stage=='strict' and any(v[k]=='0' or v[k]!=v[k+'_ir'] for k in ('old','new')):
                row['status']='incomplete'
            rows.append(row)
        for repo in ['all']+sorted({v['task'].split('__')[0] for v in units.values()}):
            def selected(v):
                return v['layer']=='reference' and repo in ('all',v['task'].split('__')[0])
            source=[v for v in units.values() if selected(v)]
            part=[v for v in rows if selected(v)]
            counts=Counter(v['status'] for v in part)
            ok=[v for v in part if v['status'] in DECIDED]
            joint=[v for v in ok if max(int(v['left']),int(v['right']))>1]
            yield dict(stage=stage,repo=repo,hunks=len(source),removed=sum(int(v['removed']) for v in source),
                       bilateral=sum(min(int(v['old']),int(v['new']))>0 for v in source),
                       solved_units=len({v['unit'] for v in ok}),tasks=len({v['task'] for v in ok}),
                       joint_units=len({v['unit'] for v in joint}),joint_tasks=len({v['task'] for v in joint}),
                       joint_groups=len(joint),groups=len(ok),
                       **{s:counts[s] for s in sorted(DECIDED|{'unknown','unsupported','empty','incomplete'})})


if __name__=='__main__':
    write('autosmt_summary.csv',list(summarize()))
