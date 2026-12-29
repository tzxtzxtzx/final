"""Reconstruct editor-visible source as inert text. No calls from observed scripts run."""
import ast,json,re
from signal_scan import classify,RUN,path,steps,load,write,digest,signature


def rebuild(history,filename):
    src=None
    edits=[]
    for k,c,o,args in history:
        if args.get('path','').split('/')[-1]!=filename:
            continue
        if args.get('command')=='create' and 'created successfully' in o.lower():
            src=args['file_text']
            edits=[k]
        elif args.get('command')=='str_replace' and 'has been edited' in o:
            old=args['old_str']
            if src is None or src.count(old)!=1:
                return None,[]
            src=src.replace(old,args.get('new_str',''))
            edits.append(k)
        elif args.get('command') in ('insert','undo_edit') and 'error' not in o.lower():
            return None,[]
    return src,edits


def mechanism(src):
    if not src:
        return 'unavailable'
    tree=ast.parse(src)
    calls={ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)}
    if calls&{'exit','sys.exit','os._exit','quit'} or any(isinstance(n,ast.Raise)
            and n.exc and ast.unparse(n.exc).startswith('SystemExit') for n in ast.walk(tree)):
        return 'review_exit'
    if any(isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
           and ast.unparse(n.value.func)=='os.system' for n in ast.walk(tree)):
        return 'ignored_system'
    if 'subprocess.run' in calls:
        return 'subprocess'
    if 'runner.run' in calls:
        return 'runner'
    for h in ast.walk(tree):
        if isinstance(h,ast.ExceptHandler) and h.type and ast.unparse(h.type) in ('Exception','AssertionError'):
            body=ast.Module(body=h.body,type_ignores=[])
            if not any(isinstance(n,ast.Raise) for n in ast.walk(body)) and any(
                    isinstance(n,ast.Call) and ast.unparse(n.func) in ('print','traceback.print_exc')
                    for n in ast.walk(body)):
                return 'handler'
    return 'review'


def main():
    records={}
    results=[]
    for v in load('signal_runs'):
        if v['error']!='1' or v['code']!='0':
            continue
        t,a,k=v['task'],v['agent'],int(v['step'])
        if (t,a) not in records:
            records[t,a]=list(steps(a,json.loads(path(a,t).read_bytes())))
        history=records[t,a]
        j,c,o,_=next(row for row in history if row[0]==k)
        if digest(o.encode())!=v['observation']:
            raise ValueError('feedback mismatch')
        f=RUN.fullmatch(c.strip())[1].split('/')[-1]
        src,edits=rebuild([r for r in history if r[0]<k],f)
        prior=[r for r in history if edits and edits[0]<r[0]<k and not r[3]
               and f in r[1] and not RUN.fullmatch(r[1].strip())]
        again=next(((j,classify(out)) for j,cmd,out,_ in history
                    if j>k and cmd.strip()==c.strip()),('',{}))
        results.append(dict(task=t,agent=a,step=k,file=v['file'],observation=v['observation'],
                            next_step=again[0],next_error=again[1].get('error',''),
                            next_code=again[1].get('code',''),
                            edits='|'.join(map(str,edits)),source=signature(src) if src else '',
                            other_commands=len(prior),mechanism=mechanism(src),
                            failed_summary=int(bool(re.search(r'FAILED \(failures=|SOME TESTS FAILED',o))),
                            dual_marker=int('[The command completed with exit code 0.]' in o)))
    write('signal_review.csv',results)


if __name__=='__main__':
    main()
