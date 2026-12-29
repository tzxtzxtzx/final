"""Directed requirement probes and counterfactual deletion of a single critical property."""
from fractions import Fraction as F
from itertools import product
import json
from whole_inputs import load,write,LOCAL
from semantic_cases import case_inputs
from transfer_inputs import fragments
from autosmt_sources import digest


def pressure(n,k):
    if n<2 or k<1:
        raise ValueError('invalid stress configuration')
    return F(n-1,n-1+k)


def stress():
    rows=[]
    for i,v in enumerate(load('whole_groups'),1):
        if not (v['source']=='reference' and v['mode']=='root' and v['status']=='ok'
                and v['view']=='changed' and int(v['atoms'])>=2):
            continue
        n=int(v['atoms'])
        for k in (1,2,4,8,16):
            rows.append(dict(row=i,task=v['task'],unit=v['unit'],n=n,k=k,
                             hypothetical_score=str(pressure(n,k)),critical_retained=0))
    write('signal_pressure.csv',rows)


def audit():
    pool=case_inputs()
    units=load('autosmt_units')
    cases=[]
    for v in load('whole_groups'):
        if (v['source']!='reference' or v['mode']!='root' or v['status']!='ok'
                or v['view']!='changed' or not F(9,10)<=F(v['fine'])<1):
            continue
        j=int(v['unit'])
        unit=units[j-1]
        issue,patch=pool[v['task']]
        _,_,x,y=next(w for w in fragments(patch)
                     if digest(w[0].encode())==unit['file'] and str(w[1])==unit['hunk'])
        if j==4556 and '#term-python' in x and '#term-Python' in y and 'underscore' in issue:
            kind='different_target'
        elif j in (4603,4604) and "'<generated>', 0" in x and "'dummy.rst', 2" in y and 'generated' in issue:
            kind='source_reference_repaired'
        elif j==4611 and '£100' in y and '£100' not in x and 'Symbols' in issue:
            kind='input_changed'
        else:
            raise ValueError('review changed high-score cohort')
        cases.append(dict(task=v['task'],unit=j,fine=v['fine'],coarse=v['coarse'],
                          issue=digest(issue.encode()),kind=kind))
    write('signal_priority.csv',cases)


def probes():
    # Project requirement and compatibility separately. These states are constructed.
    edits=json.loads(LOCAL.read_bytes())
    _,_,y=next(e for e in edits if e[0]['task'].endswith('-16938') and e[0]['step']==50)
    if not all('assertIn("'+word+'",' in y for word in ('tags','1','2','test')):
        raise ValueError('check serialization assertions')
    rows=[]
    def add(task,prop,state,accepted,required):
        rows.append(dict(task=task,property=prop,state=state,accepted=int(accepted),
                         meets_property=int(required),escape=int(accepted and not required)))
    for pk,tags in product((3,12),([], [12], [1,2], [2,1], [1], [2])):
        msg=json.dumps(dict(model='demo.test',pk=pk,fields={'tags':tags}))
        add('django-16938','fixture_membership',msg,
            all(w in msg for w in ('test','tags','1','2')),sorted(tags)==[1,2])
    for v in load('duty_forms'):
        if v['field']=='writer':
            add('django-13933','standalone_value_token',
                json.dumps([v['message'],int(v['count']),int(v['extra_field'])]),
                int(v['new']),int(v['exact_value_token']))
    for n,correct in product((2,3), (False,True)):
        add('django-16256','relation_identity',str((n,correct)),n==3,correct)
    write('signal_probes.csv',rows)


if __name__=='__main__':
    stress()
    audit()
    probes()
