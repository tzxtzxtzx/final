"""Causal-order evidence monitor: no labels, patch or reference argument."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT/'deepening'))
from corpus import CACHE, DATA, extra_trace, digest, read, source_edit, summaries, state_of, role
from process import replacement
from sensitivity import query_kind
import events


def save(name, rows):
    with (HERE/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        out = csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)


def actions(raw, agent, task):
    """Validate tool reply order. Only completed calls can be passed to the monitor."""
    args, tools = {}, {}
    if agent=='openhands':
        ordered, completed = [], []
        for msg in raw:
            if msg['role']=='assistant':
                if len(ordered)!=len(completed):
                    raise ValueError('unfinished turn')
                for c in msg.get('tool_calls') or []:
                    ordered.append(c['id'])
                    tools[c['id']] = c['function']['name']
                    args[c['id']] = json.loads(c['function']['arguments'])
            elif msg['role']=='tool':
                completed.append(msg['tool_call_id'])
        if ordered!=completed or len(set(ordered))!=len(ordered):
            raise ValueError('ambiguous response order')
    calls = (events.sweagent if agent=='sweagent' else events.openhands)(raw)
    parsed = (e for e in events.parse(agent,task,raw) if e['event']!='error')
    for e,(_,cmd,obs,cid) in zip(parsed,calls,strict=True):
        op = e['event']
        src = source_edit(e,task)
        probe = op=='test' and not query_kind(cmd)
        phase = ('S' if src else 'T' if probe else 'R' if op in ('read','search')
                 else 'E' if op=='edit' else 'O')
        request = (json.dumps([tools[cid],args[cid]],sort_keys=True,ensure_ascii=False)
                   if cid is not None else cmd)
        change = None
        if src and e['subtype']=='str_replace':
            try:
                change = replacement(agent,cmd,args.get(cid))
            except (KeyError,ValueError):
                pass
        yield dict(step=e['step'],phase=phase,error=int(e['has_error']),op=op,
                   test=state_of(summaries(obs)) if probe else '', subtype=e['subtype'],
                   req=digest((op+'\0'+e['subtype']+'\0'+request).encode()),
                   obs=digest(obs.encode()) if obs.strip() else '',change=change,
                   files=tuple(e['files']),nonempty=bool(cmd.strip()),
                   reset=(e['subtype']=='git_state' and not cmd.strip().startswith('git add ')) or
                         (op=='edit' and not src and not e['has_error'] and
                          any(role(task,f)=='source' for f in e['files'])))


def grams(s):
    return (s[i:i+3] for i in range(len(s)-2))


def refine(history,previous):
    # A per-file trigram delta telescopes only when both two-character edges
    # are preserved. For unknown boundaries abstain from rejecting a match.
    bag=Counter()
    for step,f,old,new in history:
        if step<=previous:
            continue
        if min(len(old),len(new))<2 or old[:2]!=new[:2] or old[-2:]!=new[-2:]:
            return 'unknown'
        bag.subtract((f,g) for g in grams(old))
        bag.update((f,g) for g in grams(new))
    return 'different' if any(bag.values()) else 'same'


def monitor(stream):
    same, earlier, edits, ids = {}, {}, {}, {}
    balance, states, valid = Counter(), {():0}, True
    history=[]
    epoch = 0
    for x in stream:
        step, req, phase = x['step'],x['req'],x['phase']
        ids.setdefault(req,len(ids)+1)
        eligible = x['nonempty'] and (phase in ('R','T') or x['error'])
        pair = (req,x['obs'])
        prior = same.get(pair) if eligible and x['obs'] else None
        event, link = '', None
        revisit = None
        if x['op']=='edit' and not x['error']:
            if phase=='S' and valid and len(x['files'])==1 and x['change']:
                f = x['files'][0]
                old,new = x['change']
                history.append((step,f,old,new))
                balance.subtract((f,c) for c in old)
                balance.update((f,c) for c in new)
                state = tuple(sorted((k,v) for k,v in balance.items() if v))
                revisit = states.get(state)
                states[state]=step
            elif phase=='S' or x['subtype'] in ('restore','undo_edit'):
                valid = False
        if x.get('reset'):
            valid = False
        if prior:
            event = 'failed_repeat' if x['error'] or x['test']=='fail' else (
                'read_repeat' if phase=='R' else 'test_repeat')
            link = prior
        if eligible and x['obs']:
            same[pair] = step
        if x['op']=='edit' and not x['error']:
            for f in x['files']:
                prev = edits.pop(f,None)
                if x['change']:
                    old,new = x['change']
                    if prev and old!=new and (old,new)==prev[1][::-1]:
                        event,link = 'inverse',prev[0]
                    edits[f] = (step,x['change'])
            if not x['files']:
                edits.clear()
        if x['subtype'] in ('git_state','cleanup'):
            edits.clear()
        last = earlier.get(req)
        repeat = bool(eligible and last)
        yield dict(step=step,phase=phase,op=x['op'],error=x['error'],test=x['test'],request=ids[req],
                   repeat=int(repeat),same_epoch=int(repeat and last[1]==epoch),event=event,link=link,
                   prior=last[0] if repeat else None,revisit=revisit,tracked=int(valid),
                   trigram=refine(history,revisit) if revisit is not None else '')
        if eligible:
            earlier[req]=step,epoch
        if (x['op']=='edit' and not x['error']) or x['subtype'] in ('cleanup','git_state','environment','directory'):
            epoch+=1
            same.clear()


def read_traces():
    index = {(x['agent'],x['instance_id']):x for x in read(ROOT/'deepening/runs.csv')}
    frozen = {(r['agent'],r['instance_id']):r['sha256'] for r in read(ROOT/'results/paired_60/inputs.csv')
              if r['artifact']=='raw'}
    extra = {r['key']:r['sha256'] for r in read(ROOT/'deepening/inputs.csv')}
    out = []
    for (agent,task),info in sorted(index.items()):
        key = extra_trace(task,agent)
        if info['sample']=='original':
            path = DATA/'raw'/agent/(task+'.json')
            sha = frozen[agent,task]
        else:
            path = CACHE/key
            sha = extra[key]
        blob = path.read_bytes()
        assert digest(blob)==sha
        seq = list(monitor(actions(json.loads(blob),agent,task)))
        assert ''.join(x['phase'] for x in seq)==info['phases']
        meta = dict(sample=info['sample'],instance_id=task,agent=agent)
        out.extend(dict(**meta,**x) for x in seq)
    assert len(out)==13139
    save('events',out)


def grouped():
    seq = defaultdict(list)
    for r in read(HERE/'events.csv'):
        for k in ('step','error','repeat','same_epoch','request'):
            r[k] = int(r[k])
        seq[r['instance_id'],r['agent']].append(r)
    return seq


if __name__=='__main__':
    read_traces()
