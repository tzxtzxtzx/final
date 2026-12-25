"""Optional resumable SWE-agent acquisition via the existing segmented reader."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from corpus import CACHE, DATA, LEGACY, extra_trace
from batch import download


def run(t):
    key = CACHE/extra_trace(t, 'sweagent')
    if not key.is_file():
        download(t)
        key.parent.mkdir(exist_ok=True, parents=True)
        if not key.is_file():
            key.write_bytes((DATA/'raw'/'sweagent'/(t+'.json')).read_bytes())


if __name__ == '__main__':
    with ThreadPoolExecutor(5) as pool:
        work = {pool.submit(run, r['instance_id']): r['instance_id'] for r in LEGACY
                if r['sample']=='extension' and r['agent']=='sweagent'}
        for job in as_completed(work):
            print(work[job], job.exception() or 'ok', flush=True)
