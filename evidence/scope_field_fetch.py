"""Acquire public archive text for the selector and test-edit audits."""
from concurrent.futures import ThreadPoolExecutor
import subprocess
from real_inputs import local, AGENTS, S3, SUB, DATA

ROOT=DATA/'scope_field'
TARGETS={
    'matplotlib__matplotlib-22871':('lib/matplotlib/tests/test_dates.py','test_concise_formatter','concise'),
    'matplotlib__matplotlib-25332':('lib/matplotlib/tests/test_pickle.py','test_simple',''),
    'astropy__astropy-14096':('astropy/coordinates/tests/test_sky_coord.py','test_attr_inheritance',''),
    'sphinx-doc__sphinx-8595':('tests/test_ext_autodoc.py','test_autodoc_module_member_order',''),
    'scikit-learn__scikit-learn-14053':('sklearn/tree/tests/test_export.py','test_export_text',''),
}


def locate(a,t,f):
    for p in (local(a,t,f),DATA/'extension'/t/a/f,DATA/'expansion'/t/a/f,DATA/'oracle'/a/t/f):
        if p.exists():
            return p
    return ROOT/a/t/f


def get(job, timeout=18):
    a,t,f=job
    p=ROOT/('kimi22871.json' if t.endswith('22871') else t+'.json') if f=='trajectory' else locate(a,t,f)
    if f=='console':
        p=ROOT/(t+'.txt')
    if p.exists():
        return True
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_name(p.name+'.download')
    url=S3+SUB[a]+'/logs/'+t+'/'+f
    if f=='trajectory':
        url=S3+SUB[a]+'/trajs/'+t+'.json'
    if f=='console':
        url=S3+SUB[a]+'/logs/'+t+'/test_output.txt'
    import os
    code=subprocess.run(['curl.exe' if os.name=='nt' else 'curl','--fail','--silent','--proto','=https','--connect-timeout','6',
                         '--max-time',str(timeout),'-o',str(tmp),url]).returncode
    if not code:
        tmp.replace(p)
    return not code


if __name__=='__main__':
    import sys
    with ThreadPoolExecutor(8) as pool:
        jobs=[(a,t,f) for t in TARGETS for a in AGENTS for f in ('report.json','patch.diff')]
        if '--logs' in sys.argv:
            from benchmark import load
            jobs=[(r['agent'],r['task'],'test_output.txt') for r in load('scope_field') if r['status']=='lost' or r['task'].endswith('22871')]
            jobs.append(('oh_kimi','matplotlib__matplotlib-22871','trajectory'))
        if '--cases' in sys.argv:
            jobs=[]
            for t in ('sphinx-doc__sphinx-10435','pytest-dev__pytest-7324','psf__requests-2931'):
                editor='oh_kimi' if t.startswith('sphinx') else 'frog'
                jobs.extend((editor,t,f) for f in ('trajectory','console'))
                if not t.startswith('psf'):
                    jobs.extend((a,t,f) for a in AGENTS for f in ('patch.diff','report.json'))
        if '--others' in sys.argv:
            jobs=[(a,t,'console') for a,t in [('swe_35','astropy__astropy-8872'),
                  ('openhands','matplotlib__matplotlib-21568'),('sweagent','sympy__sympy-23950')]]
        if '--conflict' in sys.argv:
            jobs=[(a,'psf__requests-1724','test_output.txt') for a in ('live_gemini','oh_opus','live_opus')]
        if '--sole' in sys.argv:
            from benchmark import load
            jobs=[(r['agent'],r['task'],'test_output.txt') for r in load('scope_distribution') if r['sole']]
        print(sum(pool.map(get,jobs)),len(jobs))
