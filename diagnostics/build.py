"""Run the offline diagnostics with frozen upstream inputs."""
import runpy
import subprocess
import sys
import signals
import early
import reconstruct
import ground
import relevance
import followup
import dashboard


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Keep Python assertions enabled')
    upstream = signals.ROOT / 'deepening' / 'build.py'
    runpy.run_path(str(upstream))['check_inputs']()
    for work in (signals.read_traces, early.main, reconstruct.main, ground.main,
                 relevance.main, followup.main, dashboard.archived):
        print(work.__module__, flush=True)
        work()
    subprocess.run([sys.executable, str(signals.HERE / 'test_diagnostics.py')], check=True)
