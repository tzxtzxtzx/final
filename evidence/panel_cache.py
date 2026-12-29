"""Read cached metadata only. Group exact report labels by their outcome vectors."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from real_inputs import CACHE, BASE, ROOT, AGENTS
from contrast import write


def main():
    records, patterns = [], []
    groups = defaultdict(dict)
    for agent in AGENTS:
        seen = set()
        for root in (CACHE, BASE, ROOT/'logs'):
            for file in sorted((root/agent).glob('*/report.json')):
                task = file.parent.name
                patch = file.with_name('patch.diff')
                if task.startswith('django__') or task in seen or not patch.exists():
                    continue
                seen.add(task)
                raw = file.read_bytes()
                report = json.loads(raw)[task]
                data = patch.read_bytes()
                if not data.strip() or not report.get('patch_successfully_applied'):
                    continue
                digest = sha256(data).hexdigest()
                tests = {}
                for role in ('FAIL_TO_PASS','PASS_TO_PASS'):
                    for outcome, value in [('failure','F'),('success','P')]:
                        for label in report.get('tests_status',{}).get(role,{}).get(outcome,[]):
                            if tests.setdefault((role,label),value)!=value:
                                tests[role,label]='?'
                status = 'success' if report['resolved'] else 'failure' if 'F' in tests.values() else 'unknown'
                if status=='unknown':
                    continue
                records.append(dict(task=task,agent=agent,patch=digest,report=sha256(raw).hexdigest(),status=status))
                group=groups[task]
                if group.setdefault(digest,(status,tests))!=(status,tests):
                    group[digest]=None
    for task,group in sorted(groups.items()):
        keys=sorted(k for k,v in group.items() if v and v[0]=='failure')
        for r in records:
            if r['task']==task and group[r['patch']] is None:
                r['status']='conflict'
        if not keys:
            continue
        if task=='scikit-learn__scikit-learn-13124':
            from real_inputs import local
            raw=local('sweagent',task,'patch.diff').read_bytes()
            assert sha256(raw).hexdigest() in keys
            assert raw.count(b'diff --git ')==1 and b'..8783444f1 100644' in raw
        methods=set().union(*(group[k][1] for k in keys))
        counts=Counter((m[0],''.join(group[k][1].get(m,'?') for k in keys)) for m in methods)
        for (role,vector),count in sorted(counts.items()):
            patterns.append(dict(task=task,role=role,vector=vector,count=count))
    write('panel_records.csv',records)
    write('panel_vectors.csv',patterns)
    print(len(records),len(patterns))


if __name__=='__main__':
    main()
