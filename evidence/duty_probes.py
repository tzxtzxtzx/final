"""Hand-specified projections checked against archived edit text, not application runs."""
import ast
import json
from itertools import product
from semantic_agents import DATA,signature,write,load


def forms(edits):
    for t,a,src,f,k,x,y in edits:
        if not (t.endswith('-13933') and a=='oh_kimi' and src=='patch'):
            continue
        writer=f.endswith('/tests.py')
        if not writer and not f.endswith('/test_modelchoicefield.py'):
            continue
        old=next(node.value for node in ast.walk(ast.parse('\n'.join(x).strip()))
                 if isinstance(node,ast.Constant) and isinstance(node.value,str) and 'valid choice' in node.value)
        literals=[l.split("assertIn('")[1].split("'")[0] for l in y if "assertIn('" in l]
        if len(literals)!=2 or writer!=any('str(w.pk)' in l for l in y) or 'len(' not in y[0]:
            raise ValueError('edit changed')
        first,last=literals
        # One concrete positive key is enough for a counterexample, not a population estimate.
        for msg in (old,first+' 42 '+last+'.',last+' 142 '+first,first,last,''):
            for count,extra in product((1,2), (False,True) if writer else (False,)):
                checks=[count==1,first in msg,last in msg]
                if writer:
                    checks.append('42' in msg)
                yield dict(task=t,field='writer' if writer else 'author',delta=signature(json.dumps([x,y])),
                           message=msg,count=count,extra_field=int(extra),old=int(count==1 and not extra and msg==old),
                           new=int(all(checks)),checks=''.join(str(int(v)) for v in checks),
                           exact_value_token=int('42' in msg.split()))


def deleted(edits):
    names={'cookie_sent_on_redirect':('Cookie','redirect_missing_cookie'),
           'request_cookie_overrides_session_cookie':('baz','session_cookie_overwritten'),
           'params_bytes_are_encoded':('test=foo','query_bytes_lost'),
           'can_send_bytes_bytearray_objects_with_files':('multipart/form-data','multipart_header_lost'),
           'auth_is_stripped_on_redirect_off_host':('Authorization','redirect_credentials_retained')}
    ledger={v['body']:v for v in load('duty_files')}
    for t,a,src,f,k,x,y in edits:
        if f!='test_requests.py' or y or src!='patch':
            continue
        for n in ast.walk(ast.parse('\n'.join(x))):
            if not isinstance(n,ast.FunctionDef) or n.name[5:] not in names:
                continue
            token,state=names[n.name[5:]]
            body=signature(ast.dump(n))
            if body not in ledger or token not in ast.unparse(n):
                raise ValueError('unverified function')
            yield dict(task=t,agent=a,function=n.name,body=body,constructed_fault=state,
                       old_reject=1,replacement='none' if a=='sage' else 'no_exception_can_pass')


if __name__=='__main__':
    edits=json.loads((DATA/'semantic_local.json').read_bytes())
    write('duty_forms.csv',list(forms(edits)))
    write('duty_deleted_probes.csv',list(deleted(edits)))
