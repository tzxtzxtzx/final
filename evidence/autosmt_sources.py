"""Select a common panel before reading predictions. Only download inert patch text."""
from pathlib import Path
import hashlib,json
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
from urllib.error import HTTPError
from benchmark import load,write,OUT
DATA=OUT.parent/'data'
DIR=DATA/'auto_panel'
AGENTS={"sonar":"20251219_sonar-foundation-agent_claude-opus-4-5","sage":"20251027_salesforce_SAGE","swe":"20250227_sweagent-claude-3-7-20250219","oh":"20241103_OpenHands-CodeAct-2.1-sonnet-20241022"}
ROOT='https://swe-bench-submissions.s3.amazonaws.com/test/'
FULL='https://huggingface.co/datasets/SWE-bench/SWE-bench/resolve/c6fe717fd7a4c3ac1daa4055a4fd082c6a1d28a2/data/test-00000-of-00001.parquet'
SHA='d4f5a245c75319fa8240c540674958c4d491e82edf274b144d43836bdcbc4567'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def population():
    import duckdb
    p=DATA/'full_test.parquet'
    if digest(p.read_bytes())!=SHA:
        raise ValueError('check full test revision')
    excluded={r['task'] for name in ('probe_pool','coverage_records') for r in load(name)}
    rows=duckdb.connect().execute("select instance_id,test_patch from read_parquet(?)",[str(p)]).fetchall()
    if len(excluded)!=500 or not excluded.issubset(dict(rows)):
        raise ValueError('unexpected exclusion ids')
    return {t:p for t,p in rows if t not in excluded}


def sample(pool):
    return sorted(pool,key=lambda t:digest(('joint-v1/'+t).encode()))[:64]


def fetch(pair):
    t,a=pair
    p=DIR/a/(t+'.diff')
    url=ROOT+AGENTS[a]+'/logs/'+t+'/patch.diff'
    if not p.exists():
        try:
            with urlopen(url,timeout=18) as response:
                data=response.read(5000001)
            if len(data)>5000000:
                return 'oversize'
            p.write_bytes(data)
        except HTTPError as ex:
            return str(ex.code)
        except OSError:
            return 'network'
    return 'ok'


if __name__=='__main__':
    from collections import Counter
    for a in AGENTS:
        (DIR/a).mkdir(parents=True,exist_ok=True)
    jobs=[(t,a) for t in sample(population()) for a in AGENTS]
    with ThreadPoolExecutor(8) as pool:
        status=list(pool.map(fetch,jobs))
    print(Counter(status))
