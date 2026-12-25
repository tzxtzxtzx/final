"""Retrospective check against reconstructed states. Never used for runtime features."""
from collections import Counter, defaultdict
from signals import grouped, ROOT, read, save


def main():
    events = grouped()
    seen,rows = defaultdict(set), []
    texts={(r['instance_id'],r['agent'],int(r['step'])):r for r in read(ROOT/'diagnostics/text_states.csv')}
    files = read(ROOT/'deepening/replay_steps.csv')
    for r in files:
        k = (r['instance_id'],r['agent'])
        x = events[k][int(r['step'])-1]
        assert x['phase']=='S'
        exact=texts[*k,x['step']]
        rows.append(dict(instance_id=k[0],agent=k[1],sample=x['sample'],step=x['step'],
                         text=int(exact['returned']),prior_text_step=exact['prior_text_step'],
                         tracked=int(x['tracked']),balance=int(x['revisit']!=''),trigram=x['trigram'],
                         refined=int(x['trigram'] in ('same','unknown')),prior_balance=x['revisit'],
                         snapshot=r['snapshot'],inverse=int(x['event']=='inverse'),
                         revisited=int(int(r['net'])==0 or r['state'] in seen[k]),
                         order=int(r['order']),link=x['link']))
        seen[k].add(r['state'])
    save('revisits',rows)
    summary=[]
    for sample in ('original','extension','all'):
        for a in ('sweagent','openhands','both'):
            sub=[r for r in rows if a in (r['agent'],'both') and sample in (r['sample'],'all')]
            for metric in ('inverse','balance','refined','revisited'):
                d=Counter((r[metric],r['text']) for r in sub)
                summary.append(dict(sample=sample,agent=a,rule=metric,n=len(sub),
                                    tracked=sum(r['tracked'] for r in sub),
                                    tp=d[1,1],fp=d[1,0],fn=d[0,1],tn=d[0,0]))
    save('revisit_checks',summary)


if __name__=='__main__':
    main()
