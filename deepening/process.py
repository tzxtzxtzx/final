"""Trace-only exploration. Label joins and ground-truth patch comparisons are downstream."""
from collections import Counter, defaultdict
import json
import shlex
from itertools import groupby
import numpy as np

from corpus import CACHE, DATA, LEGACY, ROOT, digest, extra_trace, read, save, source_edit, summaries, state_of
import events
from sensitivity import query_kind
from selection import interval


def replacement(agent, cmd, args):
    if agent == 'openhands':
        old, new = args['old_str'], args.get('new_str') or ''
    else:
        parts = shlex.split(cmd)
        if len(parts)!=7 or parts[3]!='--old_str' or parts[5]!='--new_str':
            raise ValueError('unsupported')
        old, new = parts[4], parts[6]
    if not old or not isinstance(new, str):
        raise ValueError('unsupported')
    return old, new


def trace(r, frozen):
    t, a = r['instance_id'], r['agent']
    path = DATA/'raw'/a/(t+'.json') if r['sample']=='original' else CACHE/extra_trace(t,a)
    blob = path.read_bytes()
    if r['sample']=='original':
        assert digest(blob) == frozen[t,a,'raw']
    raw = json.loads(blob)
    args = {}
    if a == 'openhands':
        calls = [c for msg in raw if msg['role']=='assistant' for c in msg.get('tool_calls',[])]
        replies = [m['tool_call_id'] for m in raw if m['role']=='tool']
        args = {c['id']: json.loads(c['function']['arguments']) for c in calls}
        assert len(args)==len(calls)==len(replies) and set(args)==set(replies)
    stream = (events.sweagent if a=='sweagent' else events.openhands)(raw)
    sequence = [e for e in events.parse(a, t, raw) if e['event']!='error']
    for e, (_,cmd,obs,cid) in zip(sequence,stream,strict=True):
        src = source_edit(e,t)
        probe = e['event']=='test' and not query_kind(cmd)
        e['test'] = state_of(summaries(obs)) if probe else ''
        e['src'] = src
        e['phase'] = ('S' if src else 'T' if probe else 'R' if e['event'] in ('read','search')
                      else 'E' if e['event']=='edit' else 'O')
        if src and e['subtype']=='str_replace':
            if a=='sweagent':
                e['snapshot'] = raw['trajectory'][e['source_index']]['state'].get('diff')
            try:
                e['replace'] = replacement(a, cmd, args.get(cid))
            except (KeyError, ValueError):
                pass
    return sequence


def after(events, index, horizon=None):
    rest = events[index+1:] if horizon is None else events[index+1:index+1+horizon]
    return next((e['phase'] for e in rest if e['phase'] in ('S','T')), '-')


def quartiles(sequence):
    return ''.join(x['phase'] for x in sequence)


def features(sequence):
    text = quartiles(sequence)
    edits = [i for i,p in enumerate(text) if p=='S']
    if not edits:
        return dict(first=None,last=None,loops=0, source_files=0, revisits=0,
                    first_burst=0,after_last=None, before_first=None, tail_pass=None,
                    tail_fail=None, tail_unknown=None)
    first, last = edits[0], edits[-1]
    sub = ''.join(k for k,_ in groupby(ch for ch in text if ch in 'ST'))
    files = [tuple(sequence[i]['files']) for i in edits]
    tail = {e['test'] for e in sequence[last+1:]}
    return dict(first=(first+1)/len(text), last=(last+1)/len(text),
                loops=max(0,sub.count('S')-1), source_files=len(set(files)),
                revisits=len(files)-len(set(files)),
                first_burst=text[first:].split('T')[0].count('S'),
                after_last=text[last+1:].count('T'), before_first=text[:first].count('T'),
                tail_pass=int('pass' in tail), tail_fail=int('fail' in tail),
                tail_unknown=int(not {'pass','fail'} & tail))


def compare_pairs(rows, keys):
    out = []
    for cohort in ('original','extension'):
        by_task = defaultdict(dict)
        for r in rows:
            if r['sample']==cohort:
                by_task[r['instance_id']][r['resolved']] = r
        for key in keys:
            dif = [g[1][key]-g[0][key] for g in by_task.values()
                   if len(g)==2 and g[1][key] is not None and g[0][key] is not None]
            if not dif:
                continue
            d = np.array(dif)
            out.append(dict(sample=cohort,metric=key,n=len(d),higher=sum(d>0),lower=sum(d<0),
                            equal=sum(d==0),diff=d.mean(),**interval(d)))
    return out


def response(items):
    rows = []
    for r, seq in items:
        for i, e in enumerate(seq):
            if e['test'] not in ('pass','fail'):
                continue
            later = seq[i+1:]
            src = next((j for j,v in enumerate(later,1) if v['src']),None)
            rows.append(dict(sample=r['sample'],agent=r['agent'],instance_id=r['instance_id'],
                             step=i+1, summary=e['test'], after_edit=int(any(x['src'] for x in seq[:i])),
                             remaining=len(later), next_action=after(seq,i), next5=after(seq,i,5),
                             distance=src,edit5=int(src is not None and src<=5)))
    save('feedback',rows)
    result = []
    for s in ('original','extension'):
        for mode in ('all','five_remaining','after_source'):
            sub = [x for x in rows if x['sample']==s and
                   (mode=='all' or mode=='five_remaining' and x['remaining']>=5 or
                    mode=='after_source' and x['after_edit'])]
            for group in ('sweagent','openhands','both'):
                block = [x for x in sub if group in (x['agent'],'both')]
                lookup = defaultdict(lambda:defaultdict(list))
                for x in block:
                    lookup[x['instance_id'],x['agent']][x['summary']].append(x['edit5'])
                dif = [np.mean(p['fail'])-np.mean(p['pass']) for p in lookup.values() if len(p)==2]
                both = [p for p in lookup.values() if len(p)==2]
                result.append(dict(sample=s,mode=mode,agent=group,
                                   calls_pass=sum(x['summary']=='pass' for x in block),
                                   calls_fail=sum(x['summary']=='fail' for x in block),runs=len(both),
                                   edit_after_pass=np.mean([np.mean(p['pass']) for p in both]) if both else None,
                                   edit_after_fail=np.mean([np.mean(p['fail']) for p in both]) if both else None,
                                   diff=np.mean(dif) if dif else None))
    save('responses',result)


def permutation(items):
    # Conditional on each run's event inventory. Shuffle source/test order only.
    rng = np.random.default_rng(20261228)
    stats = []
    for r, seq in items:
        text = ''.join(x['phase'] for x in seq if x['phase'] in 'ST')
        m, n = text.count('S'), text.count('T')
        if m<2 or not n:
            continue
        actual = features(seq)['loops']
        shuffled = rng.permuted(np.tile(np.array(list(text))=='S',(2000,1)),axis=1)
        blocks = shuffled[:,0].astype(int)+(shuffled[:,1:] & ~shuffled[:,:-1]).sum(axis=1)
        sim = blocks-1
        expected = n*(m-1)/(m+n)
        stats.append(dict(sample=r['sample'],agent=r['agent'],instance_id=r['instance_id'],
                          edits=m,tests=n,observed=actual,expected=expected,simulated=sim.mean(),
                          lower=float(np.mean(sim<=actual)),diff=actual-expected))
    save('order',stats)


def study(items):
    rows, phases = [], []
    old = {(r['instance_id'],r['agent']):r for r in read(ROOT/'explore/process.csv')}
    for r, seq in items:
        t, a = r['instance_id'], r['agent']
        text = quartiles(seq)
        if r['sample']=='original':
            expected = old[t,a]
            assert (len(seq),text.count('T'),text.count('S')) == tuple(
                int(expected[k]) for k in ('steps','test_count','src_edits'))
        meta = dict(sample=r['sample'],instance_id=t,agent=a,resolved=int(r['status']=='success'))
        for i, q in enumerate(np.array_split(np.arange(len(seq)),4),1):
            if not len(q):
                continue
            group = [seq[j] for j in q]
            phases.append(dict(**meta,quarter=i,steps=len(q),
                               **{k:sum(e['phase']==k for e in group)/len(q) for k in 'RSTEO'},
                               error=sum(e['has_error'] for e in group)/len(q)))
        rows.append(dict(**meta,steps=len(seq),source=text.count('S'),tests=text.count('T'),
                         **features(seq), phases=text))
    save('runs',rows)
    save('quarters',phases)
    save('process_pairs',compare_pairs(rows, list(rows[0])[4:-1]))
    response(items)
    permutation(items)


def gather(cohort=None):
    frozen = {(r['instance_id'],r['agent'],r['artifact']):r['sha256']
              for r in read(ROOT/'results/paired_60/inputs.csv')}
    return [(r, trace(r,frozen)) for r in LEGACY if not cohort or r['sample']==cohort]


if __name__=='__main__':
    study(gather())
