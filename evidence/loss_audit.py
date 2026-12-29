"""Audit actual paired outcomes. Keep source types and eligibility separate."""
from collections import defaultdict
from benchmark import load,write


def support_checks(a,b):
    keys={k for k in set(a)|set(b) if k.startswith('m')}
    valid=[{k for k in keys if x.get(k) in {'F','P','E'}} for x in (a,b)]
    reasons=[]
    if valid[0]!=valid[1]:
        reasons.append('different_support')
    if not any(a[k] in {'P','F'} and b[k] in {'P','F'} for k in valid[0]&valid[1]):
        reasons.append('no_completed_pair')
    return reasons


def audit(a,b,*,legacy=False):
    valid={'F','P','E'}
    common=sorted(k for k in a.keys() & b.keys() if k.startswith('m') and a[k] in valid and b[k] in valid)
    flags=[]
    if (a['ref'],b['ref'])==('P','F'):
        flags.append('reference_rejected')
    if (a['base'],b['base'])==('F','P'):
        flags.append('base_missed')
    if (a['agent'],b['agent'])==('F','P'):
        flags.append('submission_signal_lost')
    if a['ref']!='P' or b['ref']!='P':
        flags.append('reference_review')
    if a['skipped']!=b['skipped']:
        flags.append('skip_change')
    if not common:
        flags.append('no_mutants')
    if any(x[k] not in ('P','F') for x in (a,b) for k in ('base','ref','agent')):
        flags.append('execution_review')
    same=bool(common) and all(a[k]==b[k] for k in common)
    lost=[k for k in common if a[k]!='P' and b[k]=='P']
    gain=[k for k in common if a[k]=='P' and b[k]!='P']
    if lost:
        flags.append('mutant_lost')
    strict=(same and 'submission_signal_lost' in flags and
            not set(flags).intersection({'reference_review','skip_change','execution_review'}))
    if not legacy:
        reasons=support_checks(a,b)
        strict=strict and not reasons
        if common:
            flags.extend(reasons)
    return dict(ref=a['ref']+b['ref'],base=a['base']+b['base'],submission=a['agent']+b['agent'],
                sizes=a['tests']+'>'+b['tests'],skips=a['skipped']+'>'+b['skipped'],
                modes='|'.join(common),A=''.join(a[k] for k in common),B=''.join(b[k] for k in common),
                same_vector=int(same) if common else '',lost='|'.join(lost),gain='|'.join(gain),
                strict_candidate=int(strict),flags='|'.join(flags) or 'none')


def pairs():
    profiles={(r['task'],r['version']):r for r in load('ast_profiles')}
    for s in load('ast_sample'):
        if s['selected']!='1':
            continue
        t=s['task'].split('-')[-1]
        versions=[]
        for v in 'AB':
            p=profiles[t,v]
            assert p['stable']=='1'
            versions.append(dict(tests=str(int(p['ran'])+int(p['skipped'])),**p,
                                 **{r['mode']:r[v] for r in load('ast_pairs') if r['task']==t}))
        yield dict(task=s['task'],pair='upstream_edit',**audit(*versions))
    scores={(r['task'],r['pair'],r['version']):r for r in load('matrix_scores')}
    blobs=defaultdict(set)
    for r in load('matrix_runs'):
        if r['step']!='0':
            blobs[r['task'],r['pair'],r['mode']].add(r['source_blob'])
    for p in load('matrix_inputs'):
        t=p['task'].split('-')[-1]
        for mode in ['base','ref','agent','m1','m2','m3']:
            assert len(blobs[t,p['pair'],mode])==1
        yield dict(task=p['task'],pair=p['pair']+'-'+p['second'],
                   **audit(*(scores[t,p['pair'],v] for v in 'AB')))


if __name__=='__main__':
    write('loss_audit.csv',list(pairs()))
