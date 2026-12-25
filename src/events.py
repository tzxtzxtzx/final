"""Offline adapters. Inputs are data, never executable commands."""
import json
import re
from collections import Counter


def sweagent(raw):
    for i, item in enumerate(raw['trajectory']):
        yield i, item['action'], item.get('observation') or '', None


def openhands(raw):
    replies = {m['tool_call_id']: m['content'] for m in raw if m['role']=='tool'}
    for i, m in enumerate(raw):
        if m['role'] != 'assistant':
            continue
        for call in m.get('tool_calls') or []:
            f = call['function']
            args = json.loads(f['arguments'])
            name = f['name']
            if name=='str_replace_editor':
                cmd = f"{name} {args['command']} {args['path']}"
            elif name=='execute_bash':
                cmd = args['command']
            else:
                cmd = name
            obs = replies.get(call['id'], '')
            if isinstance(obs,list):
                obs = '\n'.join(block.get('text','') for block in obs)
            yield i, cmd, obs, call['id']


def classify(cmd):
    line = re.sub(r'^cd\s+\S+\s*&&\s*','',cmd.strip())
    line = re.sub(r'^(?:\w+=\S+\s+)+','',line)
    if line.startswith('for ') and re.search(r'\bpython3?\s',line):
        return 'test','loop',[]
    if line.startswith(('git checkout HEAD -- ','git checkout -- ')):
        return 'edit','restore',[line.split(' -- ',1)[1]]
    if line.startswith('rm '):
        return 'other','cleanup',[]
    if re.match(r'^git (?:add|reset|checkout|restore|stash)\b',line):
        return 'other','git_state',[]
    match = re.match(r'str_replace_editor\s+(\w+)\s+([^\n]+)',line)
    if match:
        op, path = match.groups()
        path = re.split(r'\s+--',path)[0].strip("'\"")
        if op in ('view','create','insert','str_replace','undo_edit'):
            return ('read' if op=='view' else 'edit'),op,[path]
        return 'other',op,[path]
    for pattern, kind, sub in [
        (r'^(submit|finish)\b','submit','finish'),
        (r'^(mv|cp|touch|sed\s+-i)\s','edit','shell'),
        (r'^(?:python3?\s+-m\s+)?(?:pytest|unittest)\b','test','suite'),
        (r'^(python[23]?|bin/test|tox)\b','test','script'),
        (r'^(?:grep|rg|find|ls|git grep)\b','search','shell'),
        (r'^(?:cat|head|tail|less|sed|pwd|wc|git (?:diff|status|log|show))\b','read','shell'),
    ]:
        if re.match(pattern,line):
            return kind, sub, []
    return 'other',line.split(' ',1)[0][:40],[]


def parse(agent, task, raw):
    adapter = {'sweagent':sweagent,'openhands':openhands}[agent]
    for step,(index,cmd,obs,call_id) in enumerate(adapter(raw),1):
        kind,sub,paths = classify(cmd)
        paths = [re.sub(r'^/(?:testbed|workspace/[^/]+)/','',p) for p in paths]
        status = re.search(r'exit code\s*[:=]?\s*(-?\d+)',obs,re.I)
        code = int(status[1]) if status else None
        failed = bool(code or re.search(r'Traceback \(most recent call last\)|^ERROR:|^SyntaxError:',obs,re.M))
        row = dict(traj_id=agent+'__'+task,agent=agent,instance_id=task,step=step,
                   source_index=index,call_id=call_id,event=kind,subtype=sub,files=paths,
                   command=cmd[:500],exit_code=code,has_error=failed)
        yield row
        if failed:
            yield dict(row,event='error',subtype='observation')


def features(rows):
    actions = [r for r in rows if r['event']!='error']
    n = len(actions)
    if not n:
        raise ValueError('no actions')
    counts = Counter(r['event'] for r in actions)
    edits = [r for r in actions if r['event']=='edit']
    files = [p for r in edits for p in r['files']]
    return dict(n_steps=n, first_edit=edits[0]['step']/n if edits else None,
                test_rate=counts['test']/n, edits=len(edits),
                repeat_rate=1-len(set(files))/len(edits) if edits and len(files)==len(edits) else None,
                unknown_edit_paths=len(edits)-len(files),other=counts['other'],
                errors=sum(r['event']=='error' for r in rows))
