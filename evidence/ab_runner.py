"""Run only inside the isolated, offline container. Never execute archive shell commands."""
import hashlib
import re
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

assert Path('/.dockerenv').exists() and os.getuid()!=0
root = Path('/inputs')
tmp = Path('/tmp')
os.chdir(tmp)
os.environ.update(HOME='/tmp', PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0',
                  OPENBLAS_NUM_THREADS='1', PYTHONPATH='/tmp/site:/tmp/project:/tmp/project/tests')
specs = {
 '11149': ('django/contrib/admin/options.py','tests/admin_inlines/tests.py',
           'admin_inlines.tests.TestInlinePermissions.test_inline_change_m2m_view_only_perm'),
 '13925': ('django/db/models/base.py','tests/check_framework/models.py','final_test'),
 '13124': ('sklearn/model_selection/_split.py','sklearn/model_selection/tests/test_split.py',
           'test_repeated_stratified_kfold_determinstic_split'),
 '13328': ('sklearn/linear_model/huber.py','sklearn/linear_model/tests/test_huber.py',
           'test_huber_boolean_input')}


def blob(raw):
    return hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()


def patch(raw,diff,name):
    tag = 'diff --git a/'+name+' b/'+name+'\n'
    if tag not in diff:
        return raw
    block = diff.split(tag)[1].split('\ndiff --git ')[0]
    old,new = re.search(r'index (\w+)\.\.(\w+)',block).groups()
    assert blob(raw).startswith(old) or (not raw and not int(old,16)),(name,blob(raw),old)
    lines = raw.decode().splitlines(keepends=True)
    out = []
    i = 0
    for l in block.split('\n'):
        if l.startswith('@@ '):
            j = max(0,int(l.split('-')[1].split(',')[0].split()[0])-1)
            out.extend(lines[i:j])
            i = j
        elif l.startswith('-') and not l.startswith('--- '):
            assert lines[i].rstrip('\n')==l[1:]
            i+=1
        elif l.startswith('+') and not l.startswith('+++ '):
            out.append(l[1:]+'\n')
        elif l.startswith(' '):
            out.append(lines[i])
            i+=1
    result = ''.join(out+lines[i:]).encode()
    if 'No newline at end of file' in block:
        result=result.rstrip(b'\n')
    assert blob(result).startswith(new),(name,blob(result),new)
    return result


def run(case):
    d = root/case
    src,test,label = specs[case]
    work = tmp/'project'
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    django = src.startswith('django')
    if django:
        with tarfile.open(d/'base.tar.gz') as tar:
            for f in tar:
                rel = Path(*Path(f.name).parts[1:])
                if f.isfile() and rel.parts and rel.parts[0] in ('django','tests') and '..' not in rel.parts and not rel.is_absolute():
                    (work/rel).parent.mkdir(exist_ok=True,parents=True)
                    (work/rel).write_bytes(tar.extractfile(f).read())
        cmd = ['python','tests/runtests.py',label,'-v','2']
    else:
        shutil.copytree(tmp/'site/sklearn',work/'sklearn')
        for name in [src,test]:
            (work/name).write_bytes((d/name).read_bytes())
        cmd = ['python','-m','pytest',test+'::'+label,'-v']
    os.environ['PYTHONPATH']='/tmp/project:/tmp/project/tests:/tmp/site'
    diffs = [(d/(v+'.diff')).read_text() for v in 'AB']
    for name in [src,test]+(['final_test.py','tests/check_framework/test_model_checks.py'] if case=='13925' else []):
        f=work/name
        raw=f.read_bytes() if f.exists() else b''
        versions=[patch(raw,diff,name) for diff in diffs]
        print('BLOB',case,name,blob(raw),*[blob(x) for x in versions],flush=True)
        if name==src:
            base=raw
        if name==test:
            assert versions[0]!=versions[1]
            variants=dict(zip('AB',versions))
        else:
            assert versions[0]==versions[1]
            f.write_bytes(versions[0])
    fixed = (work/src).read_bytes()
    order='ABABBAAB'
    if case=='11149':
        old=b"self.assertNotContains(response, '<h2>Author-book relationships</h2>')"
        new=old.replace(b'NotContains',b'Contains')
        i=variants['A'].index(old,variants['A'].index(b'def test_inline_change_m2m_view_only_perm'))
        variants['C']=variants['A'][:i]+variants['A'][i:].replace(old,new,1)
        order+='C'
    if case=='13124':
        marker=b'    expected_splits = list(rskf.split(X, y))'
        assert variants['A'].count(marker)==1
        variants['C']=variants['A'].replace(marker,marker+b'\n    assert_array_equal(expected_splits[0][0], [1, 4])')
        order+='C'
    for n,v in enumerate(order):
        mode = 'patched' if n<4 else 'base' if n<6 else 'trace'
        if n==8:
            mode='probe'
            (work/'sitecustomize.py').unlink()
        (work/src).write_bytes(base if mode=='base' else fixed)
        if n==6:
            (work/'sitecustomize.py').write_text('''import sys, atexit
hits=set()
names={%r,%r}
def visit(frame,event,arg):
    if frame.f_code.co_filename not in names:
        return None
    if event=="line":
        hits.add((frame.f_code.co_filename,frame.f_lineno))
    return visit
def report():
    sys.settrace(None)
    for f in sorted(names):
        print("LINES",f,",".join(str(i) for name,i in sorted(hits) if name==f))
atexit.register(report)
sys.settrace(visit)
'''%(str(work/src),str(work/test)))
        (work/test).write_bytes(variants[v])
        assert (work/src).read_bytes()==(base if mode=="base" else fixed)
        res=subprocess.run(cmd,cwd=work,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=100)
        print('TRIAL',case,mode,v,res.returncode,flush=True)
        print(res.stdout.decode(errors='replace'),flush=True)


subprocess.run(['pip','install','--no-index','--no-deps','--no-cache-dir','--no-compile','-q','-t','site']+
               [str(p) for p in sorted((root/'wheels').glob('*.whl'))],check=True)
for case in sys.argv[1:]:
    try:
        run(case)
    except Exception:
        import traceback
        traceback.print_exc(file=sys.stdout)
        raise
