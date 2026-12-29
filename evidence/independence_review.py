"""Static comparison of observed edits. Only interpret string literals and concatenation."""
import ast
import json
from hashlib import sha256
from independence_scan import sources, steps, gold, load, write, changed

PAIRS = {
    'sphinx-doc__sphinx-10435': ('test_latex_code_role', (46,51,52), (31,36,37)),
    'sphinx-doc__sphinx-10449': ('test_autodoc_typehints_description_with_documented_init',
                                (60,62,63), (47,55,56)),
}


def literal(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name) and node.id == 'common_content':
        return 'FIXED_BODY'
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return literal(node.left) + literal(node.right)
    raise ValueError('unsupported expression')


def predicate(src):
    stmt, = ast.parse(src.strip()).body
    if not isinstance(stmt, ast.Assert) or not isinstance(stmt.test, ast.Compare):
        raise ValueError('expected assert comparison')
    op, = stmt.test.ops
    rhs, = stmt.test.comparators
    if isinstance(op, ast.In) and isinstance(rhs, ast.Name) and rhs.id == 'content':
        return 'contains', literal(stmt.test.left)
    if isinstance(op, ast.Eq) and isinstance(rhs, ast.Name) and rhs.id == 'context':
        return 'equals', literal(stmt.test.left)
    raise ValueError('unexpected comparison')


def apply_hunk(src, patch):
    lines = [s.strip() for s in src.strip().splitlines()]
    for piece in patch.split('\n@@ ')[1:]:
        h = piece.splitlines()[1:]
        indices = [i for i,s in enumerate(h) if s.startswith(('+','-'))]
        h = h[min(indices):max(indices)+1]
        old = [s[1:].strip() for s in h if s.startswith((' ', '-'))]
        new = [s[1:].strip() for s in h if s.startswith((' ', '+'))]
        for i in range(len(lines)):
            if lines[i:i+len(old)] == old:
                return '\n'.join(lines[:i]+new+lines[i+len(old):])
    raise ValueError('no full context match')


def paired():
    ref = gold()
    archives = {(t,a):p for t,a,p in sources() if t in PAIRS}
    reports = {(r['task'],r['agent']):r for r in load('coverage_records')}
    actions = {(r['task'],r['agent'],int(r['step'])):r for r in load('independence_actions')}
    for t,(name,oh,kimi) in PAIRS.items():
        variants = {}
        meta = {}
        for a,(before,k,after) in zip(('openhands','oh_kimi'),(oh,kimi)):
            d = {j:(c,o,args) for j,c,o,args in steps(a,json.loads(archives[t,a].read_bytes()))}
            args = d[k][2]
            delta = changed(args['old_str'],args['new_str'])
            if sha256(json.dumps(delta).encode()).hexdigest()!=actions[t,a,k]['delta']:
                raise ValueError('trajectory mismatch')
            old = predicate(args['old_str'])
            if variants.setdefault('original',old) != old:
                raise ValueError('different starting expectations')
            mapped = predicate(apply_hunk(args['old_str'],ref[t]['test_patch']))
            if variants.setdefault('reference',mapped) != mapped:
                raise ValueError('different reference')
            variants[a] = predicate(args['new_str'])
            if not (name in d[before][1] and '1 failed' in d[before][1]
                    and name in d[after][0]+d[after][1] and '1 passed' in d[after][1]
                    and 'has been edited' in d[k][1]):
                raise ValueError((t,a,'check historical observations'))
            report = reports[t,a]
            if report['status'] != 'ok':
                raise ValueError(t)
            meta[a] = (before,k,after,int(not (report['target_fail'] or report['reg_fail'])))
        correct = variants['reference'][1]
        if t.endswith('10435'):
            alternative = correct.replace('%\n}}','\n%}}')
        else:
            alternative = correct.replace('   Parameters:\n      **x** (*int*) --\n\n','')
        if alternative == correct or variants['oh_kimi'][1] != alternative:
            raise ValueError('unexpected alternative')
        for a,(op,expected) in variants.items():
            before,k,after,success = meta.get(a, ('','','',''))
            for probe,out in [('reference',correct),('alternative',alternative),('empty',''),
                              ('original',variants['original'][1])]:
                accept = expected == out if op=='equals' else expected in out
                yield dict(task=t,version=a,before=before,edit=k,after=after,
                           report_pass=success,comparison=op,probe=probe,accept=int(accept),
                           output_sha=sha256(out.encode()).hexdigest())


def review():
    for r in load('independence_actions'):
        if r['status']!='confirmed' or r['tree']!='1' or not int(r['removed']):
            continue
        t,a,k = r['task'],r['agent'],int(r['step'])
        result,reason = 'open','未建立同输入的独立判据'
        if r['reference']=='aligned':
            result,reason = 'line_support','同一参考差异块含旧行和新行'
        if t in PAIRS and (a,k) in zip(('openhands','oh_kimi'),[p[1] for p in PAIRS[t][1:]]):
            if a=='openhands':
                result,reason = 'supported','参考断言投影一致，拒绝同题替代输出'
            elif a=='oh_kimi':
                result,reason = 'conflict','接受同题替代输出且拒绝参考输出'
        elif t.endswith('-13124') and k==36 and a=='sweagent':
            result,reason = 'coupled','用同一 split 生成预期，固定划分约束丢失'
        elif t.endswith('-22871') and k==57 and a=='oh_kimi':
            result,reason = 'conflict','26 周旧检查失败，参考新增 7–30 周窗口不可移用'
        elif t.endswith('-7324') and k==77 and a=='frog':
            result,reason = 'partial','删除 True 和 False，旧 False 失败，源码也有变化'
        elif t.endswith('-21596') and k==38 and a=='sweagent':
            result,reason = 'supported','虚部 (n-1)(n+1) 为零恰在 ±1，且有参考行支持'
        elif (t.split('-')[-1],a,k) in [('15017','openhands',48),('19495','sweagent',83)]:
            result,reason = 'reversal','撤回前面与参考对齐的改动，不能按首次修改推定终态'
        yield dict(task=t,agent=a,step=k,exact_lines=int(r['reference']=='aligned'),
                   assessment=result,reason=reason,delta=r['delta'])


if __name__=='__main__':
    write('independence_pairs.csv',list(paired()))
    write('independence_cases.csv',list(review()))
