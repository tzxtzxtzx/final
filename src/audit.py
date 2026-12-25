"""Read-only evidence checks. Never execute logged commands or publish raw payloads."""
from settings import SEED, CONFIG
import csv
import hashlib
import json
import random
import re
from pathlib import Path
from collections import defaultdict, Counter

from download import SUB, S3, DATA

OUT = Path('audit')
TABLE = Path('results/paired_60')
CODES = dict(R='read', S='search', E='edit', T='test', A='aux', U='submit', O='other')


def read(path):
    with path.open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (OUT/name).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def require(ok, info):
    if not ok:
        raise ValueError(info)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def feedback_contains(obs, excerpt):
    # Ignore quoted script echoes and numeric suffixes such as '0 passed' in '10 passed'.
    if excerpt == 'Drawing successful':
        return excerpt in obs.splitlines()
    return re.search(r'(?<!\d)' + re.escape(excerpt) + r'(?!\d)', obs) is not None


def original(agent, obj):
    if agent=='sweagent':
        for i,r in enumerate(obj['trajectory']):
            yield i,i,None,r['action'],r.get('observation') or ''
        return
    replies={}
    for i,m in enumerate(obj):
        if m['role']=='tool':
            key=m['tool_call_id']
            require(key not in replies,'duplicate tool result')
            content=m['content']
            if isinstance(content,list):
                content='\n'.join(b.get('text','') for b in content)
            replies[key]=(i,content)
    for i,m in enumerate(obj):
        if m['role']!='assistant':
            continue
        for call in m.get('tool_calls') or []:
            key=call['id']
            j,obs=replies.pop(key,(-1,''))
            f=call['function']
            cmd=f['name']
            args=json.loads(f['arguments'])
            if cmd=='execute_bash':
                cmd=args['command']
            elif cmd=='str_replace_editor':
                cmd=' '.join([cmd,args['command'],args['path']])
            yield i,j,key,cmd,obs
    require(not replies,'unmatched tool output')


def main():
    features={(r['agent'],r['instance_id']):r for r in read(TABLE/'features.csv')}
    align={(r['agent'],r['instance_id']):r for r in read(TABLE/'alignment.csv')}
    actions=defaultdict(list)
    for r in read(TABLE/'actions.csv'):
        actions[r['agent'],r['instance_id']].append(r)
    rng=random.Random(SEED)
    sample=[k for a in SUB for k in rng.sample(sorted(k for k in features if k[0]==a),CONFIG["review_per_agent"])]
    reviews={(r['agent'],r['instance_id']):r for r in read(OUT/'review_labels.csv')}
    require(sample==list(reviews),'sampling frame changed')
    cases={}
    for pair in read(OUT/'selection.csv'):
        t=pair['instance_id']
        require(len({features[a,t]['resolved'] for a in SUB})==2,t)
        for a,prefix in zip(SUB,['swe','oh']):
            cases[a,t]=(pair['pair']+('-S' if prefix=='swe' else '-O'),
                        int(pair[prefix+'_edit']),int(pair[prefix+'_check']),pair[prefix+'_excerpt'])
    require(len(cases)==20 and sum(features[k]['resolved']=='True' for k in cases)==10,'case balance')
    sources,summary,steps,evidence,outcomes=[],[],[],[],[]
    local=DATA/'audit'
    local.mkdir(exist_ok=True)
    for k in dict.fromkeys(sample+list(cases)):
        a,t=k
        feature=features[k]
        body=(DATA/'raw'/a/(t+'.json')).read_bytes()
        require(digest(body)==feature['sha256'],k)
        raw=list(original(a,json.loads(body)))
        rows=[json.loads(s) for s in (DATA/'visible'/a/(t+'.jsonl')).read_text(encoding='utf8').splitlines()]
        parsed=[r for r in rows if r['event']!='error']
        require(len(raw)==len(parsed)==len(actions[k])==int(feature['n_steps']),k)
        require(Counter(r['step'] for r in rows if r['event']=='error')==
                Counter(r['step'] for r in parsed if r['has_error']),k)
        for n,((i,j,key,cmd,obs),r,pub) in enumerate(zip(raw,parsed,actions[k]),1):
            require(n==r['step']==int(pub['step']) and i==r['source_index']==int(pub['source_index'])
                    and r['call_id']==key and r['command']==cmd[:500] and r['event']==pub['event']
                    and r['has_error']==bool(int(pub['has_error'])),(k,n))
        base=S3+SUB[a]+'/'
        tail=t+'/'+t+'.traj' if a=='sweagent' else t+'.json'
        logs=base+'logs/'+t+'/'
        directory=DATA/'oracle'/a/t
        report=(directory/'report.json').read_bytes()
        patch=(directory/'patch.diff').read_bytes()
        result=json.loads(report)[t]
        require(str(result['resolved'])==feature['resolved'],k)
        ident=dict(agent=a,instance_id=t,resolved=result['resolved'])
        sources.append(dict(**ident,trajectory=base+'trajs/'+tail,sha256=digest(body),
                            report=logs+'report.json',report_sha256=digest(report),
                            patch=logs+'patch.diff',patch_sha256=digest(patch)))
        if k in reviews:
            review=reviews[k]
            tags=review['labels']
            probes=set(map(int,review['environment_steps'].split()))
            require(len(tags)==len(raw),k)
            # Keep an unlabelled, offline worksheet separate from the AI review.
            form=local/(review['audit_id']+'-review.csv')
            if not form.exists():
                def safe(text):
                    return "'"+' '.join(text.split())[:320]
                with form.open('x',encoding='utf-8-sig',newline='') as f:
                    w=csv.writer(f)
                    w.writerow(['任务','Agent','步号','原始索引','反馈索引','动作摘要','反馈开头','反馈结尾',
                                '人工类别','人工错误判断','备注','复核人','日期'])
                    for n,(i,j,_,cmd,obs) in enumerate(raw,1):
                        w.writerow([t,a,n,i,j,safe(cmd),safe(obs[:320]),safe(obs[-320:]),'','','','',''])
            for n,(tag,r) in enumerate(zip(tags,parsed),1):
                i,j,_,cmd,obs=raw[n-1]
                if n in probes:
                    require(tag=='T' and any(v in cmd for v in ('version','--help')), (k,n))
                steps.append(dict(audit_id=review['audit_id'],step=n,source_index=i,reply_index=j,
                                  review=CODES[tag],parsed=r['event'],match=CODES[tag]==r['event'],
                                  env_query=n in probes,error_flag=r['has_error']))
            summary.append(dict(audit_id=review['audit_id'],**ident,raw_steps=len(raw),
                                parsed_steps=len(parsed),matched=sum(CODES[v]==r['event'] for v,r in zip(tags,parsed)),
                                errors=feature['errors'],missing_reply=sum(x[1]<0 for x in raw),
                                tests=tags.count('T'),env_queries=len(probes),tests_without_queries=tags.count('T')-len(probes)))
        if k in cases:
            cid,edit,check,quote=cases[k]
            status=result['tests_status']
            counts={name+'_'+label:len(status[name][label]) for name in ('FAIL_TO_PASS','PASS_TO_PASS')
                    for label in ('success','failure')}
            outcomes.append(dict(case_id=cid,**ident,steps=len(raw),edits=feature['edits'],
                                 file_jaccard=align[k]['file_jaccard'],hunk=align[k]['hunk_overlap'],
                                 truncated=feature['truncated'],**counts))
            extracts=[]
            for n,kind,excerpt in [(edit,'edit','has been edited.'),(check,'test',quote)]:
                i,j,key,cmd,obs=raw[n-1]
                require(parsed[n-1]['event']==kind and feedback_contains(obs,excerpt),(cid,n))
                if kind=='edit':
                    excerpt=obs.split('has been edited.')[0]+'has been edited.'
                    require(excerpt.startswith('The file /') and len(excerpt)<180,cid)
                evidence.append(dict(case_id=cid,**ident,step=n,source_index=i,reply_index=j,
                                     event=kind,observation_excerpt=excerpt,observation_sha256=digest(obs.encode())))
                extracts.append(dict(step=n,source_index=i,reply_index=j,call_id=key,command=cmd,observation=obs))
            (local/(cid+'.json')).write_text(json.dumps(extracts,ensure_ascii=False,indent=2),encoding='utf8')
    for name,items in [('sources',sources),('summary',summary),('steps',steps),
                       ('evidence',sorted(evidence,key=lambda r:r['case_id'])),
                       ('outcomes',sorted(outcomes,key=lambda r:r['case_id']))]:
        save(name+'.csv',items)
    print(len(sources),'unique runs,',len(steps),'reviewed steps,',len(evidence),'case excerpts')


if __name__=='__main__':
    main()
