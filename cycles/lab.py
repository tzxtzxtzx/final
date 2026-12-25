"""Create a static retrospective case browser. No commands or output text embedded."""
import json
from archive import HERE,read


def main():
    cases={(r['agent'],r['instance_id']):dict(agent=r['agent'],task=r['instance_id'],step=int(r['step']),
            label=r['tier'],batch=r['batch'],truth=int(r['resolved']) if r['resolved'] else None,
            closed=int(r['closed']),branch=r['branch'],changed=int(r['new_endpoint']),steps=[])
            for r in read(HERE/'evidence.csv')}
    anchors={(r['agent'],r['instance_id'],int(r['step'])):int(r['prior']) for r in read(HERE/'edits.csv')
             if r['reference']=='1'}
    for r in read(HERE/'steps.csv'):
        key=r['agent'],r['instance_id']
        if key not in cases:
            continue
        k=int(r['step'])
        if r['phase'] not in 'STE':
            continue
        cases[key]['steps'].append([k,r['phase'],int(r['request']),r['test'],int(r['error']),
                  anchors.get((*key,k)),int(r['v3']) if r['v3'] else None,int(r['script']),int(r['negative'])])
    p=HERE/'lab.html'
    html=p.read_text(encoding='utf8')
    data=json.dumps(list(cases.values()),separators=(',',':')).replace('<',r'\u003c')
    html=html.split('/*START*/')[0]+'/*START*/'+data+'/*END*/'+html.split('/*END*/')[1]
    p.write_text(html,encoding='utf8',newline='\n')


if __name__=='__main__':
    main()
