"""Scan all git sections, including removals and renames. Count syntactic checks only."""
import ast
import re
from collections import Counter
from semantic_agents import patches,signature,write,scope


def sections(p):
    for part in re.split(r'^diff --git ',p,flags=re.M)[1:]:
        header=part.splitlines()[0]
        old,sep,new=header.partition(' b/')
        if sep:
            yield old.removeprefix('a/'),new,part


def duties(lines):
    tree=ast.parse('\n'.join(lines))
    for n in ast.walk(tree):
        if not isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) or not n.name.startswith('test'):
            continue
        checks=[q for q in ast.walk(n) if isinstance(q,ast.Assert) or
                (isinstance(q,ast.Call) and ast.unparse(q.func).split('.')[-1].startswith('assert'))]
        yield n.name,signature(ast.dump(n)),[signature(ast.dump(q)) for q in checks]


def extract(t,a,p):
    files=list(sections(p))
    additions='\n'.join(line[1:] for _,_,part in files for line in part.splitlines()
                        if line.startswith('+') and not line.startswith('+++ '))
    counts=Counter()
    rows=[]
    if not any(old.endswith('.py') and ('deleted file mode ' in part.split('@@')[0]
               or '+++ /dev/null' in part.split('@@')[0]) for old,_,part in files):
        counts['renamed_python']=sum(old.endswith('.py') and 'rename from ' in part.split('@@')[0]
                                     for old,_,part in files)
        return counts,rows
    copies=set()
    for _,new,part in files:
        if new.endswith('.py') and 'new file mode ' in part.split('@@')[0]:
            try:
                copies.update(h for _,h,_ in duties([s[1:] for s in part.splitlines()
                                                      if s.startswith('+') and not s.startswith('+++ ')]))
            except (SyntaxError,ValueError,RecursionError):
                counts['unparsed_additions']+=1
    for old,new,part in files:
        head=part.split('@@')[0]
        if not old.endswith('.py'):
            continue
        if '\nrename from ' in head:
            counts['renamed_python']+=1
        if '\ndeleted file mode ' not in head and '\n+++ /dev/null' not in head:
            continue
        counts['deleted_python']+=1
        lines=[s[1:] for s in part.splitlines() if s.startswith('-') and not s.startswith('--- ')]
        try:
            found=list(duties(lines))
        except (SyntaxError,ValueError,RecursionError):
            counts['unparsed_deletions']+=1
            continue
        for name,h,checks in found:
            rows.append(dict(task=t,agent=a,patch=signature(p),file=signature(old),scope=scope(old),
                             function=signature(name),body=h,checks=len(checks),
                             check_digest=signature('|'.join(checks)),same_ast=int(h in copies),
                             name_added=int(bool(re.search(r'\bdef\s+'+re.escape(name)+r'\s*\(',additions)))))
    return counts,rows


def main():
    seen=set()
    totals=Counter()
    rows=[]
    for t,a,p in patches():
        sig=signature(p)
        if sig in seen:
            continue
        seen.add(sig)
        c,v=extract(t,a,p)
        totals.update(c)
        rows.extend(v)
    for k in ('unparsed_additions','unparsed_deletions'):
        totals.setdefault(k,0)
    print(len(seen),totals,Counter(v['task'] for v in rows).most_common(12))
    write('duty_files.csv',rows)
    write('duty_scan.csv',[dict(patches=len(seen),**totals)])


if __name__=='__main__':
    main()
