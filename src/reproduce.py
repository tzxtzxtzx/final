"""Run from repository root. Never overwrite published results or review forms."""
import argparse
import csv
import datetime as dt
import hashlib
from importlib.metadata import version
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from settings import N, CONFIG

ROOT = Path(__file__).resolve().parents[1]
REVIEW_INPUTS = [Path('review/evidence_flags.csv'),Path('review/simulated_labels.csv')]
REVIEW_TABLES = [Path('review')/f'{name}.csv' for name in
                 ('by_repository','by_definition','joint_holm','run_checks','corrections')]


def digest(path):
    data = path.read_bytes()
    if path.suffix in {'.csv','.md','.py','.toml','.txt','.html'}:
        data = data.replace(b'\r\n',b'\n')
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--download',action='store_true',help='fetch missing inputs before verification')
    args = parser.parse_args()
    os.chdir(ROOT)
    now = dt.datetime.now(dt.timezone.utc)
    run = ROOT/'runs'/now.strftime('%Y%m%dT%H%M%S%fZ')
    run.mkdir(parents=True)
    print('Log:',run/'run.log',flush=True)
    env = dict(os.environ, PYTHONUTF8='1', MPLCONFIGDIR=str(ROOT/'.mpl'),
               PYTHONPATH=os.pathsep.join([str(ROOT/'src'),os.environ.get('PYTHONPATH','')]),
               STUDY_OFFLINE='0' if args.download else '1')
    with (run/'run.log').open('w',encoding='utf8',newline='\n') as log:
        def record(*message):
            print(*message,file=log,flush=True)

        def invoke(cwd,*params):
            record('>', 'python', *params)
            actual = list(params)
            if actual[0].startswith(('src/','review/')):
                actual[0] = str(ROOT/actual[0])
            result = subprocess.run([sys.executable,*actual],cwd=cwd,env=env,
                                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            record(result.stdout.decode('utf8','replace').replace('\r\n','\n').rstrip())
            record('exit',result.returncode)
            print(params[0],result.returncode,flush=True)
            if result.returncode:
                raise SystemExit('Stage failed. See local run.log')

        record(now.isoformat(), 'download' if args.download else 'cached', 'Python',sys.version.split()[0])
        record(CONFIG)
        for line in Path('requirements.txt').read_text().splitlines():
            name,expected = line.split('==')
            actual = version(name)
            record(name,actual,'ok' if actual==expected else 'version differs')
        for path in sorted([*Path('src').glob('*.py'),*Path('src').glob('*.html'),
                            *Path('tests').glob('test*.py'),Path('experiment.toml'),
                            Path('review/check.py'),*REVIEW_INPUTS,
                            Path('requirements.txt'),Path('audit/review_labels.csv'),Path('audit/selection.csv')]):
            record('source',path.as_posix(),digest(path))
        invoke(ROOT,'-m','unittest','discover','-s','tests','-v')
        n = str(N)
        if args.download:
            for job in [('collect.py','--n',n,'--separate-swe'),('batch.py',),('gold.py','--n',n)]:
                invoke(ROOT,'src/'+job[0],*job[1:])
        env['STUDY_OFFLINE']='1'
        # Only audited input files are copied. No local opinions or machine paths in results.
        with tempfile.TemporaryDirectory(dir=run) as tmp:
            work = Path(tmp)
            for path in [*REVIEW_INPUTS,Path('data/tasks.xml'),Path('audit/review_labels.csv'),Path('audit/selection.csv'),
                         *(Path('data/oracle')/a/'results.json' for a in CONFIG['submissions'])]:
                if path.exists():
                    (work/path).parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(path,work/path)
            with Path('results/paired_60/features.csv').open(encoding='utf8') as f:
                for row in csv.DictReader(f):
                    a,t = row['agent'],row['instance_id']
                    for path in [Path('data/raw')/a/(t+'.json'),Path('data/oracle/references')/(t+'.json'),
                                 *(Path('data/oracle')/a/t/k for k in ('patch.diff','report.json'))]:
                        if path.is_file() and not (work/path).exists():
                            (work/path).parent.mkdir(parents=True,exist_ok=True)
                            shutil.copyfile(path,work/path)
            try:
                for job in [('inventory.py',),('analyze.py','--n',n),('align.py','--n',n),
                            ('verify.py',),('audit.py',),('study.py',),('sensitivity.py',),('figures.py',)]:
                    invoke(work,'src/'+job[0],*job[1:])
                invoke(work,'review/check.py','--local')
            finally:
                for folder in ['results','audit','review']:
                    if (work/folder).exists():
                        shutil.copytree(work/folder,run/folder)
        # Missing outputs must also fail validation, even if a stage returned zero.
        expected = set(Path('results/paired_60').glob('*.csv')) - {Path('results/paired_60/exclusions.csv')}
        expected.update(p for p in Path('results/statistics').rglob('*') if p.suffix in ('.png','.pdf','.csv'))
        expected.update(Path('audit').glob('*.csv'))
        expected.update(REVIEW_TABLES)
        missing = [p for p in sorted(expected) if not (run/p).is_file()]
        for path in missing:
            record('missing',path.as_posix())
        mismatches = []
        for folder in ('results','audit','review'):
            for path in sorted((run/folder).rglob('*')):
                ref = path.relative_to(run)
                if not path.is_file() or ref in REVIEW_INPUTS or path.name in ('selection.csv','review_labels.csv'):
                    continue
                if path.suffix=='.pdf':
                    record('generated',ref.as_posix())
                    continue
                same = ref.exists() and digest(ref)==digest(path)
                record('match' if same else 'different',ref.as_posix(),digest(path))
                if not same and path.suffix!='.png':
                    mismatches.append(ref)
        record('CSV differences',len(mismatches))
        if mismatches or missing:
            raise SystemExit('Review differences in run.log. Published results were preserved.')
        record('complete',dt.datetime.now(dt.timezone.utc).isoformat())


if __name__ == '__main__':
    main()
