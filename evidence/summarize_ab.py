"""Fail closed on missing runs, unexpected failures, collection errors or absent traces."""
import re
from hashlib import sha256
from pathlib import Path
from contrast import write

log = Path('data/ab-log.txt').read_text(encoding='utf-8-sig')
errors = {
    'heading':"Response should not contain '<h2>Author-book relationships</h2>'",
    'form':'Response should not contain \'id="id_Author_books-TOTAL_FORMS"\'',
    'app_label':"SimpleModel doesn't declare an explicit app_label",
    'warning':'User (concrete inheritance) should NOT have W042 warning',
    'indices':'array([1, 3])',
    'constructor':"unexpected keyword argument 'random_state'",
    'boolean':'numpy boolean negative',
}
files,results,hits=[],[],[]
for line in log.splitlines():
    if line.startswith('BLOB '):
        _,case,name,old,a,b=line.split()
        files.append(dict(case=case,file=name,base=old,A=a,B=b))
assert len(files)==10
for block in re.split('^TRIAL ',log,flags=re.M)[1:]:
    meta,_,text=block.partition('\n')
    case,mode,v,code=meta.split()
    assert code in ('0','1')
    if case.startswith('11') or case=='13925':
        assert 'Ran 1 test' in text
        assert ('\nOK\n' if code=='0' else 'FAILED (') in text
    else:
        assert ('1 passed' if code=='0' else '1 failed') in text
    why='pass'
    if code=='1':
        why,=[key for key,term in errors.items() if term in text]
        if why=='indices':
            assert 'array([1, 4])' in text
    results.append(dict(case=case,mode=mode,variant=v,exit_code=code,outcome=why))
    if mode=='trace':
        lines=re.findall(r'^LINES /tmp/project/(\S+) ([\d,]+)$',text,re.M)
        assert len(lines)==2
        for name,nums in lines:
            hits.append(dict(case=case,variant=v,file=name,lines=nums))
assert len(results)==34 and len(hits)==16
for case in {r['case'] for r in files}:
    seq=[r for r in results if r['case']==case]
    assert ''.join(r['variant'] for r in seq)=='ABABBAAB'+('C' if case in ('11149','13124') else '')
    assert [r['outcome'] for r in seq[:2]]==[r['outcome'] for r in seq[2:4]]==[r['outcome'] for r in seq[6:8]]
    assert seq[0]['exit_code']!=seq[1]['exit_code']
    assert sum(r['A']!=r['B'] for r in files if r['case']==case)==1
write('ab_files.csv',files)
write('ab_trials.csv',results)
write('ab_lines.csv',hits)
wheels=[]
for p in sorted(Path('data/ab/wheels').glob('*.whl')):
    name,version,*_=p.name.split('-')
    wheels.append(name+'=='+version+' --hash=sha256:'+sha256(p.read_bytes()).hexdigest())
assert Path('evidence/ab_requirements.txt').read_text(encoding='utf8').splitlines()==wheels
