"""Offline matrix only. Use the locked Docker launcher."""
from ab_runner import root,tmp,specs,patch,blob
from pathlib import Path
import os,re,sys,tarfile,subprocess,shutil,json,traceback

# Each tuple is a single substitution near an anchor unique to the target method.
rules={
'11149':[("['view', 'change']", "['change']"),("return any(\n            request.user.has_perm", "return all(\n            request.user.has_perm"),("return self._has_any_perms_for_target_model(request, ['change'])","return True")],
'11749':[('if group.required','if not group.required'),('opt.required or opt in','opt.required and opt in'),('opt.dest in options and','opt.dest not in options and')],
'13124':[('rng = check_random_state(self.random_state)','rng = check_random_state(0)'),('cls_test_folds[test_split] = test_fold_indices','cls_test_folds[test_split] = 1 - test_fold_indices'),('test_split < len(cls_test_folds)','test_split < len(cls_test_folds) - 1')],
'13328':[('dtype=[np.float64, np.float32]','dtype=None'),('dtype=[np.float64, np.float32]','dtype=np.float32'),('self.coef_ = parameters[:X.shape[1]]','self.coef_ = -parameters[:X.shape[1]]')],
'13406':[('if value.values_select:', 'if not value.values_select:'),('if value.values_select:', 'if False:'),('self._iterable_class = ValuesIterable','self._iterable_class = ValuesListIterable')],
'13568':[('and not any(', 'and any('),('constraint.fields ==','constraint.fields !='),('and not any(', 'or not any(')],
'13925':[('not (\n                isinstance(cls._meta.pk','(\n                isinstance(cls._meta.pk'),('cls._meta.pk.remote_field.parent_link','False'),('cls._meta.pk.auto_created and','False and')],
'15851':[('args.extend(parameters)','args.extend([])'),('args.extend(parameters)','args.extend(parameters * 2)'),('args.extend(parameters)','args.extend(reversed(parameters))')],
'16429':[('tzinfo=d.tzinfo','tzinfo=None'),('d.second,','0,'),('d.minute,','0,')],
'16642':[('application/x-brotli','application/octet-stream'),('application/x-compress','application/octet-stream'),('application/gzip','application/octet-stream')]}
extra={'11749':'user_commands','13406':'queryset_pickle','13568':'auth_tests.test_checks',
       '15851':'dbshell.test_postgresql','16429':'utils_tests.test_timesince','16642':'responses.test_fileresponse'}


def reference(raw,diff):
    lines=raw.decode().splitlines(True)
    result=[]
    pos=0
    for line in diff.split('\n'):
        if line.startswith('@@ '):
            start=int(line.split('-')[1].split(',')[0])-1
            result.extend(lines[pos:start])
            pos=start
        elif line.startswith(('+++ ','--- ','diff --git ')):
            continue
        elif line.startswith('+'):
            result.append(line[1:]+'\n')
        elif line.startswith((' ','-')):
            assert lines[pos].rstrip('\n')==line[1:],(pos,line)
            if line[0]==' ':
                result.append(lines[pos])
            pos+=1
    return ''.join(result+lines[pos:]).encode()


def run(case):
    d=root/case
    work=tmp/'project'
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    gold=(d/'gold.diff').read_text()
    assert gold.count('diff --git ')==1
    src=gold.splitlines()[0].split(' b/')[1]
    assert src.startswith(('django/','sklearn/')) and '..' not in src
    if src.startswith('django'):
        with tarfile.open(d/'base.tar.gz') as tar:
            for f in tar:
                rel=Path(*Path(f.name).parts[1:])
                if f.isfile() and rel.parts and rel.parts[0] in ('django','tests') and '..' not in rel.parts and not rel.is_absolute():
                    (work/rel).parent.mkdir(exist_ok=True,parents=True)
                    (work/rel).write_bytes(tar.extractfile(f).read())
        if case=='11749':
            # AdminScriptTestCase resets PYTHONPATH for subprocesses to the Django root.
            for dep in ('asgiref','pytz','sqlparse','typing_extensions.py'):
                (work/dep).symlink_to(tmp/'site'/dep)
        label=extra[case] if case in extra else specs[case][2]
        cmd=['python','tests/runtests.py',label,'-v','2','--parallel','1']
    else:
        shutil.copytree(tmp/'site/sklearn',work/'sklearn')
        for name in [src,specs[case][1]]:
            (work/name).write_bytes((d/name).read_bytes())
        cmd=['python','-m','pytest',specs[case][1]+'::'+specs[case][2],'-v']
    os.environ['PYTHONPATH']='/tmp/project:/tmp/project/tests:/tmp/site'
    raw=(work/src).read_bytes()
    ref=reference(raw,gold)
    models={'base':raw,'ref':ref}
    anchor=int(re.search(r'@@ -(\d+)',gold)[1])-2
    prefix=''.join(ref.decode().splitlines(True)[:anchor])
    tail=ref.decode()[len(prefix):]
    for n,(old,new) in enumerate(rules[case],1):
        assert old in tail,(case,old)
        value=(prefix+tail.replace(old,new,1)).encode()
        compile(value,src,'exec')
        models['m'+str(n)]=value
    assert len(set(models.values()))==5
    if os.getenv('OFFICIAL')=='1':
        label={'13925':'check_framework.test_model_checks.ModelDefaultAutoFieldTests',
               '11149':'admin_inlines.tests.TestInlinePermissions',
               '13124':'test_shuffle_stratifiedkfold','13328':'test_huber_bool'}.get(case)
        if label:
            if src.startswith('django'):
                cmd[2]=label
            else:
                cmd[3]=specs[case][1]+'::'+label
        for block in (d/'official.diff').read_text().split('diff --git ')[1:]:
            name=block.splitlines()[0].split(' b/')[1]
            assert '..' not in name and name.startswith(('tests/','sklearn/')) and name!=src
            path=work/name
            original=path.read_bytes() if path.exists() else b''
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(reference(original,'diff --git '+block))
    steps=sorted(int(f.stem) for f in d.glob('[0-9]*.diff'))
    diffs={k:(d/(str(k)+'.diff')).read_text() for k in steps}
    paths=sorted({f for s in diffs.values() for f in re.findall(r'^diff --git .*? b/(.*)$',s,re.M)
                  if f.startswith(('tests/','sklearn/')) and f!=src or f=='final_test.py'})
    assert all('..' not in p and not p.startswith('/') for p in paths)
    original={p:(work/p).read_bytes() if (work/p).exists() else None for p in paths}
    if os.getenv('OFFICIAL')=='1':
        original={}
    for a,b in zip(steps[::2],steps[1::2]):
        models['agent']=patch(raw,diffs[a],src)
        assert models['agent']==patch(raw,diffs[b],src)
        official=os.getenv('OFFICIAL')=='1'
        for k in ([0] if official else (a,b)):
            for p,initial in original.items():
                f=work/p
                if initial is None and ' b/'+p+'\n' not in diffs[k]:
                    if f.exists():
                        f.unlink()
                    continue
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_bytes(patch(initial or b'',diffs[k],p))
            for mode in ('base','agent','ref','m1','m2','m3'):
                if official and a!=steps[0] and mode!='agent':
                    continue
                (work/src).write_bytes(models[mode])
                r=subprocess.run(cmd,cwd=work,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
                print('ROW',case,a,k,mode,blob(models[mode]),r.returncode,flush=True)
                print(r.stdout.decode(errors='replace'),flush=True)


folder='new' if sys.version_info.minor==11 else 'wheels'
subprocess.run(['pip','install','--no-index','--no-deps','--no-cache-dir','--no-compile','-q','-t','site']+
               [str(p) for p in sorted((root/folder).glob('*.whl'))],check=True)
failed=False
for case in sys.argv[1:]:
    try:
        run(case)
    except Exception:
        failed=True
        traceback.print_exc(file=sys.stdout)
sys.exit(int(failed))
