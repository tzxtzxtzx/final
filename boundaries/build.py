"""Verify archived inputs and rebuild this extension offline from the repo root."""
import subprocess
import sys
from sources import HERE, jobs, verify
from acquire import freeze, urls
import audit
import figure
import locality
import placebo
import rerank
import selection
import transfer


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable input checks.')
    freeze(list(urls()), 'inputs')
    verify(list(jobs()))
    for module in (audit, locality, selection, rerank, placebo, transfer, figure):
        print(module.__name__, flush=True)
        module.main()
    subprocess.run([sys.executable, str(HERE/'test_boundaries.py')], check=True)
