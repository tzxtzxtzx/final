"""Container-only offline Django runner. Only fixed unittest labels, no archive commands."""
import hashlib,json,os,re,shutil,subprocess,sys,tarfile,time
from pathlib import Path

assert Path('/.dockerenv').exists() and os.getuid()!=0
os.chdir('/tmp')
os.environ.update(HOME='/tmp',PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',
                  PYTHONPATH='/tmp/project:/tmp/project/tests:/tmp/site')
wheels=[str(p) for p in sorted(Path('/wheels').glob('*.whl')) if
        p.name.split('-')[0] in ('asgiref','pytz','sqlparse','typing_extensions','backports.zoneinfo')]
subprocess.run(['pip','install','--no-index','--no-deps','--no-cache-dir','--no-compile','-q','-t','site']+wheels,check=True)


def run(case):
    d=Path('/inputs')/case
    plan=json.loads((d/'plan.json').read_bytes())
    work=Path('/tmp/project')
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    with tarfile.open(d/'base.tar.gz') as tar:
        for f in tar:
            rel=Path(*Path(f.name).parts[1:])
            if f.isfile() and rel.parts and rel.parts[0] in ('django','tests') and '..' not in rel.parts and not rel.is_absolute():
                (work/rel).parent.mkdir(exist_ok=True,parents=True)
                (work/rel).write_bytes(tar.extractfile(f).read())
    # Django's admin_scripts helpers reset PYTHONPATH in child processes.
    if case=='16145':
        for dep in ('asgiref','sqlparse','pytz'):
            (work/dep).symlink_to(Path('/tmp/site')/dep)
    for key in ('src','test'):
        assert '..' not in plan[key] and plan[key].startswith(('django/','tests/'))
    src,test=work/plan['src'],work/plan['test']
    def install(path,k):
        data=(d/(k+'.txt')).read_bytes()
        assert hashlib.sha256(data).hexdigest()==plan['hashes'][k]
        path.write_bytes(data)
    mutations=sorted(k for k in plan['hashes'] if k.startswith('m'))
    order=['base','agent','ref']+mutations+['ref']+mutations[:1]
    module=plan['test'][6:-3].replace('/','.')
    if os.getenv('BUDGET')=='1':
        if 'D' not in plan['names']:
            return
        rank=lambda k:hashlib.sha256(('budget2/2026/'+case+'/'+k).encode()).hexdigest()
        plan['names']={'H':sorted(sorted(plan['names']['B'],key=rank)[:len(plan['names']['A'])])}
    if os.getenv('PROBE')=='1':
        assert case=='15695'
        plan['names']={'B':['OperationTests.test_rename_index_unnamed_index'],
                       'C':['OperationTests.test_rename_index_unnamed_index']}
        order=['base','agent','ref']
    for v,labels in plan['names'].items():
        assert labels and all(re.fullmatch(r'[\w]+\.[\w]+',k) for k in labels)
        install(test,'B' if v in ('C','D','H') else v)
        if v=='C':
            code=test.read_text()
            i=code.index('def test_rename_index_unnamed_index(')
            old='with connection.schema_editor() as editor:\n            operation.database_backwards('
            j=code.index(old,i)
            assert j<code.index('def ',i+4)
            test.write_text(code[:j]+code[j:].replace(old,old.replace('editor:', 'editor, self.assertNumQueries(0):'),1))
        cmd=['python','tests/runtests.py']+[module+'.'+k for k in labels]+['-v','2','--parallel','1']
        for index,mode in enumerate(order):
            install(src,mode)
            start=time.monotonic()
            try:
                r=subprocess.run(cmd,cwd=work,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
                code,out=r.returncode,r.stdout
            except subprocess.TimeoutExpired:
                code,out=124,b'TIMEOUT'
            print('RUN',case,v,mode,int(index>=3+len(mutations)),code,round(time.monotonic()-start,3),flush=True)
            print(out.decode(errors='replace'),flush=True)


for case in sys.argv[1:]:
    run(case)
