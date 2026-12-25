"""Further checks after the planned holdout analysis. No historical command is run."""
from collections import defaultdict
import re
import json
import numpy as np
from analyze_more import (SWE, OH, DATA, CACHE, OUT, AGENTS, read, role, write,
                          patches, paired, motion, trajectories, contrast)

# File-level textual clues. These labels do not assert the author's intention.
SIGNALS = {
    'framework': r'(?m)^\s*(?:import (?:unittest|pytest)\b|from (?:unittest|pytest)\b|@pytest\.|class \w+\([^)]*TestCase|def test_\w+\s*\()',
    'assertion': r'(?m)^\s*(?:assert\s|self\.assert\w+\()',
    'guard': r"""(?m)^\s*if\s+__name__\s*==\s*['"]__main__['"]""",
    'output': r'(?m)^\s*print\s*\(',
}


def clues(text):
    return {k:int(bool(re.search(v,text))) for k,v in SIGNALS.items()}


def content(r, codes):
    t,a=r['instance_id'],r['agent']
    base=DATA/'oracle'/a/t if r['sample']=='original' else CACHE/t/a
    doc=(base/'patch.diff').read_text(encoding='utf8')
    added={}
    for part in re.split(r'^diff --git ',doc, flags=re.M)[1:]:
        file=part.splitlines()[0].split(' b/',1)[1]
        head,_,tail=part.partition('\n@@ ')
        if '--- /dev/null' not in head and 'new file mode ' not in head:continue
        added[file]='\n'.join(l[1:] for l in tail.splitlines() if l.startswith('+'))
    assert len(added)==r['added'] and r['added_gold']==0
    narrow=broad=0
    for j,(file,body) in enumerate(sorted(added.items()),1):
        root='/' not in file and file.endswith('.py') and file!='setup.py'
        c=clues(body)
        signal=bool(root and not c['framework'] and c['output'])
        strong=bool(signal and (role(t,file)=='probe_name' or c['guard']))
        narrow+=strong
        broad+=signal
        codes.append(dict(sample=r['sample'],agent=a,instance_id=t,file_no=j,role=role(t,file),
                          root_python=int(root),**c,print_filter=int(signal),combined_filter=int(strong)))
    union=r['reference']+r['outside_gold']
    r.update(no_print=r['hits']/(union-broad),combined=r['hits']/(union-narrow),
             n_combined=narrow,n_print=broad)


def supplementary(records):
    codes=[]; groups=defaultdict(dict)
    for r in records:
        content(r,codes)
        groups[r['instance_id']][r['agent']]=r
    write('file_clues',codes)
    controls=[]; profile=[]; inputs=[]
    for t,p in sorted(groups.items()):
        a,b=p[SWE],p[OH]
        good=[x for x in (a,b) if x['status']=='success']
        winner=('both_success' if len(good)==2 else 'both_failure' if not good else good[0]['agent'])
        for m in ('full','combined','no_print','existing','coverage','added','line_recall','line_jaccard'):
            controls.append(dict(sample=a['sample'],instance_id=t,group=winner,metric=m,
                                 sweagent=a[m],openhands=b[m],difference=a[m]-b[m]))
        if len(good)==1:
            w,l=(a,b) if winner==SWE else (b,a)
            info=dict(sample=w['sample'],instance_id=t,repo=t.rsplit('-',1)[0],winner=winner,
                      failure=l['status'])
            for side,run in [('win',w),('loss',l)]:
                for m in ('reference','hits','extra_existing','added','n_combined','n_print',
                          'line_recall','line_jaccard','full','existing','coverage'):
                    info[side+'_'+m]=run[m]
            inputs.append(info)
    write('dashboard_data',inputs)
    write('fixed_agent_deltas',controls)
    for sample in ('original','extension'):
        for g in ('both_success','both_failure',SWE,OH,'discordant'):
            for m in ('full','combined','no_print','existing','coverage','added','line_recall','line_jaccard'):
                dif=[]
                for row in controls:
                    if row['sample']!=sample or row['metric']!=m:continue
                    if g=='discordant' and row['group'] in AGENTS:
                        dif.append(row['difference']*(1 if row['group']==SWE else -1))
                    elif row['group']==g:dif.append(row['difference'])
                if not dif:continue
                s=contrast(dif)
                profile.append(dict(sample=sample,group=g,metric=m,
                                    direction='success-failure' if g=='discordant' else 'SWE-OH',
                                    **{k:s[k] for k in ('n','high','low','tie','mean','median')}))
    write('controls',profile)
    # Verify both individual reports for the omitted tasks, even after first mismatch.
    conflict=[]
    for rec in read(OUT/'omissions.csv'):
        t=rec['instance_id']
        for a in AGENTS:
            raw=json.loads((CACHE/t/a/'report.json').read_bytes())[t]
            conflict.append(dict(instance_id=t,agent=a,list_resolved=int(rec['expected_winner']==a),
                                 report_resolved=int(raw['resolved'])))
    write('label_audit',conflict,['instance_id','agent','list_resolved','report_resolved'])
    # Evaluate every actual-position hit in original and extra pairs without conditioning on the file score.
    strata=[]
    for sample in ('original','extension'):
        for selector in ('all','both_cover','equal_file_score','exclude_django','both_hit','no_added'):
            items=[r for r in inputs if r['sample']==sample and
                   {'all':True,'both_cover':r['win_coverage']==r['loss_coverage']==1,
                    'equal_file_score':r['win_full']==r['loss_full'],
                    'exclude_django':r['repo']!='django__django',
                    'both_hit':min(r['win_line_recall'],r['loss_line_recall'])>0,
                    'no_added':r['win_added']==r['loss_added']==0}[selector]]
            for field in ['line_recall','line_jaccard','full','existing']:
                dd=[r['win_'+field]-r['loss_'+field] for r in items]
                q=contrast(dd)
                strata.append(dict(sample=sample,subset=selector,metric=field,
                                   **{k:q[k] for k in ('high','low','tie','n','median','mean')}))
    write('subsets',strata)


def phases(moves):
    results=[]
    for a in AGENTS:
        for outcome in ['success','failure']:
            group=[r for r in moves if r['agent']==a and (r['status']=='success')==(outcome=='success')]
            for i in range(5,81,5):
                for key in ('first_edit','source_at'):
                    reached=sum(x[key]!=None and round(x[key]*x['steps'])<=i for x in group)
                    finished=sum(x['steps']<i for x in group)
                    results.append(dict(agent=a,outcome=outcome,step=i,metric=key,n=len(group),
                                        shorter=finished,reached=reached))
    write('milestones',results)
    out=[]
    for a in AGENTS:
        group=[r for r in moves if r['agent']==a]
        for m in ('source_at','source_step','pre_source_tests','et_cycles','line_recall','line_jaccard'):
            for repo in ['none']+sorted({x['instance_id'].rsplit('-',1)[0] for x in group}):
                vals=[[x[m] for x in group if x['instance_id'].rsplit('-',1)[0]!=repo and
                      (x['status']=='success')==s and x[m] is not None] for s in (True,False)]
                u,v=vals
                out.append(dict(agent=a,metric=m,omit=repo,n_success=len(u),n_failure=len(v),
                                delta=np.mean(np.sign(np.subtract.outer(u,v)))))
    write('leave_one_repo',out)


def dashboard():
    path=OUT/'lab.html'
    prefix,rest=path.read_text(encoding='utf8').split('/*START*/')
    suffix=rest.split('/*END*/')[1]
    data=dict(rows=read(OUT/'dashboard_data.csv'),
              controls=[r for r in read(OUT/'controls.csv') if r['group'].startswith('both_')
                        and r['metric'] in ('full','existing','coverage')])
    payload=json.dumps(data,separators=(',',':')).replace('<',r'\u003c')
    path.write_text(prefix+'/*START*/'+payload+'/*END*/'+suffix,encoding='utf8',newline='\n')


if __name__=='__main__':
    moves=motion()
    data=patches()
    paired(data)
    trajectories(moves,data)
    supplementary(data)
    phases(moves)
    dashboard()
    print('Process:',len(moves),'patches:',len(data),'paired:',len(read(OUT/'dashboard_data.csv')))
