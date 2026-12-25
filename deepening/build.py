"""Rebuild all derived files offline. Keep the view template in the checkout."""
from corpus import DATA, HOME, LEGACY, ROOT, digest, jobs, legacy_patch, read, verify
from acquire import freeze, urls
import subprocess
import sys


def check_inputs(init=False):
    freeze(list(urls()),'inputs')
    verify(list(jobs()),init)
    old = {(r['instance_id'],r['agent']):r['sha256'] for r in read(ROOT/'results/paired_60/inputs.csv')
           if r['artifact']=='patch.diff'}
    old.update({(r['instance_id'],r['source']):r['sha256'] for r in read(ROOT/'explore/manifest.csv')
                if r['artifact']=='patch.diff'})
    for r in LEGACY:
        a,t = r['agent'],r['instance_id']
        folder = DATA/'extension'/t/a if r['sample']=='extension' else DATA/'oracle'/a/t
        assert digest((folder/'patch.diff').read_bytes())==old[t,a]
    print('Verified inputs',flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Keep Python assertions enabled')
    check_inputs()
    for script in ('offsets','structural','choices','models','controls','replay','summarize','view','test_deepening'):
        subprocess.run([sys.executable,str(HOME/(script+'.py'))],check=True)
