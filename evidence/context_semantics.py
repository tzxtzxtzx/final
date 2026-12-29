"""Use external requirements for each side. Do not infer harm from a changed predicate alone."""
import json
from context_inputs import LOCAL
from context_ast import align
from constraint_run import load,write,gold,identity
from context_run import reference,match
from constraint_controls import arithmetic


def verdict(old,new):
    """Map comparable named error/valid scenarios to their expected and observed verdicts."""
    if not old or old.keys()!=new.keys() or any(
        old[k][0]!=new[k][0] or None in old[k]+new[k] for k in old):
        return 'insufficient'
    def errors(side):
        return {k for k,(want,got) in side.items() if want!=got}
    before,after=errors(old),errors(new)
    if after-before and before-after:
        return 'mixed'
    if after-before:
        return 'new_error'
    if before-after:
        return 'partial_repair' if after else 'repair'
    return 'persistent' if after else 'consistent'


def assess(unit,task,attribute,basis,old,new):
    return dict(unit=unit,task=task,attribute=attribute,basis=basis,decision=verdict(old,new),
                old=json.dumps(old,sort_keys=True),new=json.dumps(new,sort_keys=True))


def exact(check,good,bad):
    return {'valid':(True,check.accept(good)),'fault':(False,check.accept(bad))}


def message_checks(side):
    """Join a length check with checks on item 0 of the same list."""
    name="form.errors['author']"
    base,=[v for (scope,t),v in side.items() if t==name]
    primary,=base
    children=side.get((primary.scope,name+'[0]'),[])
    if primary.check is None or any(not c.check or c.check.op!='contains' for c in children):
        raise ValueError('unsupported group')
    def accept(y):
        return primary.check.accept(y) and (not children or bool(y) and all(c.check.accept(y[0]) for c in children))
    return accept,len(children)


def main():
    data=json.loads(LOCAL.read_bytes())
    refs=gold()
    grouped={}
    rows=[]
    witnesses=[]
    for j,(u,x,y) in enumerate(data,1):
        if not int(u['removed']):
            continue
        task=u['task']
        if task not in grouped:
            grouped[task]=list(reference(task,refs))
        a,b,m=align(x,y)
        for l,h,dep,d in m:
            status=match(u['file'],l,h,dep,grouped[task])
            if status not in ('aligned','reverse') or d!='both':
                continue
            # Restrict to projections with explicit reference values for both sides.
            if l.check.op not in ('is','eq') or h.check.op not in ('is','eq'):
                continue
            candidates=[(p.check,q.check) for f,p,q in grouped[task]
                        if f==u['file'] and p.target==l.target and
                        identity(p.check)==identity(l.check if status=='aligned' else h.check)
                        and identity(q.check)==identity(h.check if status=='aligned' else l.check)]
            if len(candidates)!=1:
                continue
            p,q=candidates[0]
            if q.accept(p.value) is not False or q.accept(q.value) is not True:
                continue
            rows.append(assess(j,task,'reference output','reference_patch',
                               exact(l.check,q.value,p.value),exact(h.check,q.value,p.value)))
        if task.endswith('-13933') and any(d=='gain' for _,_,_,d in m):
            left,n=message_checks(a)
            right,k=message_checks(b)
            if (n,k)!=(0,2):
                raise ValueError('changed group')
            expected=next(l.check.value for l,h,s,d in m if d=='gain')
            for name,y0 in [('old',expected),('irrelevant',['other']),
                            ('extra_suffix',[expected[0]+'!']),('empty',[])]:
                witnesses.append(dict(unit=j,probe=name,old=int(left(y0)),length_only=int(len(y0)==1),
                                      combined=int(right(y0))))
            rows.append(assess(j,task,'message','missing_default_text_contract',{},{}))
        if task.endswith('-17084') and u['step']=='72' and u['source']=='trace':
            for l,h,dep,d in m:
                if l.target!="aggregate['cumul_total']":
                    continue
                # Same fault model on each input: replace the sum of running totals by the ordinary sum.
                by={(r['rows'],r['target']):r['calculated'] for r in arithmetic()}
                def side(check,n):
                    return exact(check,by[n,'cumul_total'],by[n,'total_salary'])
                rows.append(assess(j,task,'cumul_total','two_input_arithmetic',side(l.check,3),side(h.check,2)))
    write('context_semantics.csv',rows)
    write('context_group.csv',witnesses)


if __name__=='__main__':
    main()
