"""Inert reconstruction and scoped, signed AST changes. No execution of benchmark code."""
import ast
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
import re
import sys
import time
import warnings

from corpus import CACHE, HOME, LEGACY, digest, file_index, gold, legacy_patch, panel, positions, save

ART = CACHE/'deep'/'features.jsonl'
HEADER = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@')


def sections(patch):
    return {p.split('\n', 1)[0].split(' b/', 1)[1]: p.split('\n')[1:]
            for p in re.split(r'^diff --git ', patch, flags=re.M)[1:]}


def apply_text(base, lines, notes=None):
    """Require exact old coordinates, context and hunk lengths. Ignore final newline."""
    original = base.split('\n')
    if original[-1] == '':
        original.pop()
    out = []
    cursor = 0
    remaining = [0, 0]
    active = False
    for line in lines:
        if not line or line.startswith('\\'):
            continue
        if line.startswith('@@ '):
            match = HEADER.match(line)
            if not match or any(remaining):
                raise ValueError('hunk_header')
            a, n, b, m = (int(x) if x is not None else 1 for x in match.groups())
            start = a - int(n > 0)
            if not cursor <= start <= len(original):
                raise ValueError('old_offset')
            out.extend(original[cursor:start])
            if len(out) != b - int(m > 0):
                raise ValueError('new_offset')
            cursor = start
            remaining = [n, m]
            active = True
        elif active:
            if line[0] not in ' +-':
                raise ValueError('marker')
            if line[0] != '+':
                if cursor >= len(original) or original[cursor] != line[1:]:
                    raise ValueError('context')
                remaining[0] -= 1
                cursor += 1
            if line[0] != '-':
                out.append(line[1:])
                remaining[1] -= 1
            if min(remaining) < 0:
                raise ValueError('length')
    if (remaining[0] == remaining[1] > 0 and any(l.startswith(('+','-')) for l in lines)
            and cursor+remaining[0]<=len(original) and
            all(not x.strip() for x in original[cursor:cursor+remaining[0]])):
        # Some batch diffs rstrip the last blank context line. Never synthesize code.
        if notes is not None:
            notes.append('blank_tail')
        remaining = [0, 0]
    if not active or any(remaining):
        raise ValueError('incomplete')
    return '\n'.join(out + original[cursor:])


def align_reference(base, lines):
    """Move only exact, unique old-side hunk matches. Keep a full offset trail."""
    base_lines = base.split('\n')
    new = list(lines)
    bounds = [i for i, s in enumerate(lines) if s.startswith('@@ ')] + [len(lines)]
    offsets = []
    for h, end in zip(bounds, bounds[1:]):
        m = HEADER.match(lines[h])
        if not m:
            raise ValueError('hunk_header')
        a, n, b, size = [int(x) if x is not None else 1 for x in m.groups()]
        old = [v[1:] for v in lines[h+1:end] if v.startswith((' ', '-'))]
        if len(old) != n:
            raise ValueError('length')
        if n == 0 or base_lines[a-1:a-1+n] == old:
            continue
        matches = [i+1 for i,s in enumerate(base_lines) if s == old[0] and base_lines[i:i+n] == old]
        if len(matches)!=1:
            raise ValueError('ambiguous')
        shift = matches[0]-a
        new[h] = f'@@ -{a+shift},{n} +{b+shift},{size} @@'+lines[h][m.end():]
        offsets.append((a,shift))
    apply_text(base, new)
    return new, offsets


def fingerprint(obj):
    return digest(repr(obj).encode('utf8'))[:24]


def tokens(patch):
    bag = Counter()
    for f, lines in sections(patch).items():
        started = False
        for line in lines:
            if line.startswith('@@ '):
                started = True
            elif started and line.startswith(('+', '-')):
                for word in re.findall(r'[A-Za-z_]\w*|\d+|==|!=|<=|>=|[^\s\w]', line[1:]):
                    bag[f, line[0], word] += 1
    return bag


def syntax(text):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        return ast.parse(text)


def atoms(tree):
    """Multiset of local operations with identifiers and literals, excluding line numbers."""
    counts = Counter()
    def visit(node, scope):
        tag = type(node).__name__
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            scope = scope + (node.name,)
        if isinstance(node, (ast.expr, ast.stmt, ast.excepthandler, ast.keyword, ast.arg, ast.alias)):
            fields = []
            for key, val in ast.iter_fields(node):
                if isinstance(val, list):
                    val = tuple(short(v) for v in val)
                else:
                    val = short(val)
                fields.append((key, val))
            counts[(scope, tag, tuple(fields))] += 1
        for child in ast.iter_child_nodes(node):
            visit(child, scope)
    visit(tree, ())
    return counts


def short(v):
    if isinstance(v, ast.Name):
        return ('Name', v.id)
    if isinstance(v, ast.Constant):
        return ('Constant', repr(v.value))
    if isinstance(v, ast.Attribute):
        return ('Attribute', v.attr)
    if isinstance(v, ast.AST):
        return type(v).__name__
    return repr(v)


def signed(before, after, file):
    return Counter({(file, sign, k): n for sign, delta in [('+', after-before), ('-', before-after)]
                    for k, n in delta.items()})


def pack(bag):
    return {fingerprint(k): n for k, n in bag.items()}


def shape(delta):
    """Ablate names and literal values. Cancel changes that only rename an operand."""
    counts = Counter()
    def hide(v):
        if isinstance(v, tuple):
            if len(v)==2 and v[0] in ('Name','Constant','Attribute'):
                return v[0]
            return tuple(map(hide, v))
        return v
    for (f, sign, (scope, kind, fields)), n in delta.items():
        info = tuple((k, '_' if k in ('id','arg','value','name','attr','asname') and
                      isinstance(val,str) and (kind in ('Name','Constant') or k!='value')
                      else hide(val)) for k,val in fields)
        counts[f,scope,kind,info] += n if sign=='+' else -n
    return {(k, n>0):abs(n) for k,n in counts.items() if n}


def positions_for(pos):
    return {fingerprint(k): 1 for k in pos}


def describe(patch, sources, reference=False):
    paths, new, loc = positions(patch)
    py = sorted(f for f in paths-new if f.endswith('.py'))
    existing = {(f, i) for f, i in loc if f not in new}
    parts = sections(patch)
    astbag, whole, failures = Counter(), {}, []
    notes, offsets = [], []
    for f in py:
        try:
            base, old, old_hash = sources[f]
            lines = parts[f]
            if reference:
                lines, shifts = align_reference(base, lines)
                offsets.extend((f, a, shift) for a, shift in shifts)
                parts[f] = lines
            text = apply_text(base, lines, notes)
            tree = syntax(text)
            new_hash = fingerprint(ast.dump(tree))
            if old_hash != new_hash:
                whole[f] = new_hash
            astbag.update(signed(old, atoms(tree), f))
        except (SyntaxError, RecursionError, ValueError, KeyError, UnicodeError) as e:
            failures.append(str(e) if type(e) == ValueError and str(e) in {
                'old_offset','new_offset','length','incomplete','hunk_header','marker','context'} else type(e).__name__)
    status = 'no_existing_py' if not py else failures[0] if failures else 'ok'
    return dict(status=status, py=len(py), omitted=len(paths)-len(py), failures=len(failures),
                whole=fingerprint(sorted(whole.items())) if status=='ok' else None,
                blank_tail=len(notes), offsets=offsets,
                position=positions_for(loc), existing=positions_for(existing),
                text=pack(tokens(patch)), structure=pack(astbag) if status=='ok' else {},
                shape=pack(shape(astbag)) if status=='ok' else {})


def task(data):
    t, files, patches = data
    sources = {}
    for f, key in files.items():
        try:
            base = (CACHE/key).read_text(encoding='utf-8-sig')
            tree = syntax(base)
            sources[f] = base, atoms(tree), fingerprint(ast.dump(tree))
        except (SyntaxError, RecursionError, ValueError, UnicodeError):
            continue
    return t, {m: describe(p, sources, m=='reference') for m, p in patches.items()}


def ready(work, pool, wait):
    # Only read atomically completed base files. Output order stays deterministic.
    end = time.monotonic()+1200
    pending = {t:(t,files,patches) for t,files,patches in work}
    finished = {}
    while pending:
        batch = [item for item in pending.values() if not wait or
                 all((CACHE/key).is_file() for key in item[1].values())]
        if not batch:
            if time.monotonic() > end:
                raise FileNotFoundError(list(pending)[:5])
            time.sleep(10)
            continue
        for t, result in pool.map(task, batch):
            del pending[t]
            finished[t] = result
            if len(finished)%50==0:
                print('Parsed',len(finished),flush=True)
    return sorted(finished.items())


def main(wait=False):
    ref, panels = gold(), panel()
    files = defaultdict(dict)
    for t, f, key, _ in file_index(ref, panels):
        files[t][f] = key
    for r in LEGACY:
        panels.setdefault(r['instance_id'], {})[r['agent']] = legacy_patch(r)
    work = [(t, files[t], dict(panels[t], reference=ref[t]['patch'])) for t in sorted(panels)]
    rows = []
    ART.parent.mkdir(parents=True, exist_ok=True)
    tmp = ART.with_suffix('.tmp')
    with tmp.open('w', encoding='utf8', newline='\n') as w, ProcessPoolExecutor(3) as pool:
        for t, features in ready(work,pool,wait):
            w.write(json.dumps([t, features], separators=(',',':'))+'\n')
            for m, d in features.items():
                rows.append(dict(instance_id=t, submission=m, status=d['status'], py=d['py'],
                                 omitted=d['omitted'], errors=d['failures'], blank_tail=d['blank_tail'],
                                 shifted=len(d['offsets']),
                                 **{k:sum(d[k].values()) for k in ('position','existing','text','structure','shape')}))
    tmp.replace(ART)
    save('coverage', rows)
    print(Counter(r['status'] for r in rows))


def load():
    with ART.open(encoding='utf8') as src:
        return dict(json.loads(line) for line in src)


if __name__ == '__main__':
    main('--wait-for-inputs' in sys.argv)
