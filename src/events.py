"""Offline adapters. Inputs are data, never executable commands."""
import json
import re
import shlex
import posixpath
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


def copy_targets(line):
    """Only infer literal destinations. Never expand shell syntax."""
    if any(symbol in line for symbol in ('$', '*', '?', '|', ';', '\n', chr(96))):
        return []
    paths = []
    for part in line.split('&&'):
        try:
            words = shlex.split(part)
        except ValueError:
            return []
        if paths and words and words[0] in ('python','python3'):
            break
        if len(words)!=3 or words[0] not in ('cp','mv') or words[1].startswith('-'):
            return []
        _,source,dest = words
        if dest.endswith('/') or dest in ('.','..'):
            dest=posixpath.join(dest,posixpath.basename(source))
        paths.append(dest)
    return paths


def classify(cmd):
    line = re.sub(r'^(?:cd\s+\S+\s*(?:&&|;|\n)\s*)+','',cmd.strip())
    line = re.sub(r'^(?:env\s+)?(?:\w+=\S+\s+)+','',line)
    if not line:
        return 'other','empty',[]
    if line == 'think':
        return 'aux','think',[]
    if line.startswith('for ') and re.search(r'\bpython3?\s',line):
        return 'test','loop',[]
    restore = re.fullmatch(r'git (?:checkout (?:HEAD )?-- |restore (?:-- )?)([^-;&|\n][^;&|\n]*)',line)
    if restore:
        try:
            return 'edit','restore',shlex.split(restore[1])
        except ValueError:
            return 'other','invalid_restore',[]
    if line.startswith('rm '):
        return 'aux','cleanup',[]
    if line.startswith('mkdir '):
        return 'aux','directory',[]
    if line.startswith(('cp ','mv ')):
        cwd = re.match(r'^cd\s+(\S+)\s*&&',cmd.strip())
        base = cwd[1] if cwd else ''
        targets = [posixpath.normpath(posixpath.join(base,p)) for p in copy_targets(line)]
        return 'edit','copy_move',targets
    if re.match(r'^git (?:add|reset|checkout|restore|stash|commit|clean|switch)\b',line):
        return 'aux','git_state',[]
    if re.match(r'^(?:pip3?|python3? -m pip|conda|uv pip)\s+(install|uninstall)\b',line):
        return 'aux','environment',[]
    if re.match(r'^(?:cat|echo|printf)\s',line):
        target = re.search(r'(?:^|\s)>>?\s*([^\s;&|]+)',line.splitlines()[0])
        if target and target[1] != '/dev/null':
            return 'edit','redirect',[target[1].strip("'\"")]
    if re.match(r'^echo\s+[^;&|]*\$\{?[A-Za-z_]\w*',line):
        return 'read','environment',[]
    match = re.match(r'str_replace_editor\s+(\w+)\s+([^\n]+)',line)
    if match:
        op, path = match.groups()
        path = re.split(r'\s+--',path)[0].strip("'\"")
        if op in ('view','create','insert','str_replace','undo_edit'):
            return ('read' if op=='view' else 'edit'),op,[path]
        return 'other',op,[path]
    for pattern, kind, sub in [
        (r'^(submit|finish)\b','submit','finish'),
        (r'^pylint\s','test','lint'),
        (r'^git tag\s*\|','search','tags'),
        (r'^readlink\s','read','path'),
        (r'^(mv|cp|touch|sed\s+-i)\s','edit','shell'),
        (r'^(?:\./)?(?:bin/test|runtests\.py|pytest|py\.test|tox)(?:\s+--help|\s+-h)\s*$','read','help'),
        (r'^(?:\./)?(?:bin/test|runtests\.py|py\.test)\b','test','suite'),
        (r'^(?:python3?\s+-m\s+)?(?:pytest|unittest)\b','test','suite'),
        (r'^(python[23]?|bin/test|tox)\b','test','script'),
        (r'^(?:grep|rg|find|ls|git grep|git ls-files|tree|which)\b','search','shell'),
        (r'^(?:cat|head|tail|less|sed|pwd|wc|awk|diff|git (?:diff|status|log|show|rev-parse))\b','read','shell'),
    ]:
        if re.match(pattern,line):
            return kind, sub, []
    return 'other',line.split(' ',1)[0][:40],[]


# A numbered line in an editor response can contain a doctest traceback.
ERROR_LINE = re.compile(
    r'^(?:[ \t]*Traceback \(most recent call last\)|ERROR:|SyntaxError:)', re.M)
# argparse may also be exercised inside a passing suite. Only accept a
# terminal usage error, optionally followed by OpenHands tool metadata.
TEST_DIAGNOSTIC = re.compile(
    r"^(?:(?:\S*/)?python(?:\d+(?:\.\d+)*)?: "
    r"(?:No module named |Error while finding module specification for )"
    r"|\S+: error: unrecognized arguments:[^\r\n]*"
    r"(?=\s*(?:\Z|\[(?:The command completed|Command finished) with exit code ))"
    r"|!+[ \t]+Interrupted: [1-9]\d* errors? during collection\b)", re.M)


TOOL_STATUS = re.compile(
    r'^\[(?:Command finished|The command completed) with exit code (-?\d+)\.?\]\s*\Z', re.M)
PLAIN_STATUS = re.compile(r'exit code\s*[:=]?\s*(-?\d+)', re.I)
EDITOR_FAILURE = {
    'str_replace': re.compile(r'No replacement was performed[.,]'),
    'create': re.compile(r'The parent directory [^\r\n]+ does not exist\.'),
}
# A script may treat a nonzero subcommand status as expected. Only count
# explicit failed checks paired with a printed status, never that number alone.
CHECK_FAILURE = re.compile(r'^Exit code:[ \t]*-?\d+[ \t]*\r?\n✗[ \t]+\S', re.M)


def feedback_status(kind, obs, subtype=None):
    status = TOOL_STATUS.search(obs) or PLAIN_STATUS.search(obs)
    code = int(status[1]) if status else None
    failed = bool(code or ERROR_LINE.search(obs)
                  or (kind == 'edit' and subtype in EDITOR_FAILURE
                      and EDITOR_FAILURE[subtype].match(obs))
                  or (kind == 'test' and (TEST_DIAGNOSTIC.search(obs)
                                          or CHECK_FAILURE.search(obs))))
    return code, failed


def parse(agent, task, raw):
    adapter = {'sweagent':sweagent,'openhands':openhands}[agent]
    for step,(index,cmd,obs,call_id) in enumerate(adapter(raw),1):
        kind,sub,paths = classify(cmd)
        paths = [re.sub(r'^/(?:testbed|workspace/[^/]+)/','',p) for p in paths]
        code, failed = feedback_status(kind, obs, sub)
        row = dict(traj_id=agent+'__'+task,agent=agent,instance_id=task,step=step,
                   source_index=index,call_id=call_id,event=kind,subtype=sub,files=paths,
                   command=cmd[:500],exit_code=code,has_error=failed,
                   internal_check_failed=bool(kind=='test' and CHECK_FAILURE.search(obs)))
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
    seen = set()
    repeated = missing = 0
    for edit in edits:
        paths = edit['files']
        missing += not paths
        repeated += bool(seen.intersection(paths))
        seen.update(paths)
    return dict(n_steps=n, first_edit=edits[0]['step']/n if edits else None,
                test_rate=counts['test']/n, edits=len(edits),
                repeat_rate=repeated/len(edits) if edits and not missing else None,
                unknown_edit_paths=missing,other=counts['other'],
                auxiliary=counts['aux'],errors=sum(r['event']=='error' for r in rows))
