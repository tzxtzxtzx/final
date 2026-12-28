"""Download only the fixed public SWE-agent archive entries, never execute artifacts."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cycles'))
from archive import IDS, artifacts, trace

GROUPS = {'fresh': IDS[200:250], 'prior': IDS[:40]}


def files(t):
    return trace('sweagent',t),next(artifacts('sweagent',t))
