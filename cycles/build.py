"""One offline pipeline, no network or execution of archived actions."""
import argparse
import subprocess
import sys
from archive import HERE
import grounding
import episodes
import retries
import paths
import pressure
import recall
import evidence
import robustness
import lab
import periods


def main():
    if not __debug__:
        raise SystemExit('Enable assertions.')
    parser=argparse.ArgumentParser()
    parser.add_argument('--init',action='store_true',help='create a missing input inventory')
    parser.add_argument('--preview',action='store_true',help='allow incomplete downloads, development only')
    args=parser.parse_args()
    grounding.collect(args.init,args.preview)
    for revised in (False,True):
        episodes.analyze(episodes.events(revised),'revised_' if revised else '')
    for stage in (retries,paths,pressure,recall,evidence,robustness,periods,lab):
        print(stage.__name__,flush=True)
        stage.main()
    if not args.preview:
        subprocess.run([sys.executable,str(HERE/'test_cycles.py')],check=True)


if __name__=='__main__':
    main()
