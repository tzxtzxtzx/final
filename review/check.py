"""Independent checks and exploratory analyses. Never execute archived commands."""
import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from math import isclose
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path.cwd()
OUT = ROOT / 'review'
TABLE = ROOT / 'results/paired_60'
STATS = ROOT / 'results/statistics'
ORACLE = ROOT / 'data/oracle'
METRICS = ('n_steps', 'first_edit', 'test_rate', 'repeat_rate', 'file_jaccard', 'hunk_overlap')


def read(path):
    with path.open(encoding='utf8', newline='') as f:
        return list(csv.DictReader(f))


def save(path, rows):
    with path.open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def equal(actual, expected, name):
    check(isclose(float(actual), float(expected), abs_tol=1e-10), name)


def key(r):
    return r['agent'], r['instance_id']


def dataset():
    actions = defaultdict(list)
    for r in read(TABLE/'actions.csv'):
        actions[key(r)].append(r)
    files = {key(r): r for r in read(TABLE/'alignment.csv')}
    runs = read(TABLE/'features.csv')
    check(set(actions) == set(files) == set(map(key, runs)) and
          len(actions) == len(runs) == 120, 'incomplete sample')
    data = []
    for r in runs:
        agent, task = k = key(r)
        sequence = actions[k]
        seen = set()
        edits = []
        repeated = 0
        for i, a in enumerate(sequence, 1):
            check(int(a['step']) == i, (k, i))
            if a['event'] == 'edit':
                targets = set(a['local_file_ids'].split('|'))
                check('' not in targets, (k, i, 'edit without path'))
                edits.append(i)
                repeated += int(bool(seen & targets))
                seen |= targets
        n = len(sequence)
        calc = dict(n_steps=n, first_edit=edits[0]/n,
                    test_rate=sum(a['event'] == 'test' for a in sequence)/n,
                    repeat_rate=repeated/len(edits))
        for m, v in calc.items():
            equal(v, r[m], (k, m))
        equal(sum(int(a['has_error']) for a in sequence), r['errors'], k)
        calc.update({m:float(files[k][m]) for m in ('file_jaccard','hunk_overlap','file_coverage')})
        data.append(dict(**calc, agent=agent, task=task, repo=task.rsplit('-',1)[0],
                         success=r['resolved']=='True', base=files[k]['base_commit']))
    return data


def adjust(ps):
    # Holm step-down in increasing raw p order, with monotonicity.
    out = [0.0]*len(ps)
    last = 0.0
    for rank, i in enumerate(sorted(range(len(ps)), key=ps.__getitem__)):
        last = max(last, min(1.0, (len(ps)-rank)*ps[i]))
        out[i] = last
    return out


def family(group, scenario):
    rows = []
    for metric in METRICS:
        name = {('strict','hunk_overlap'):'strict',
                ('existing','file_jaccard'):'existing'}.get((scenario,metric),metric)
        x, y = [[r[name] for r in group if r['success']==s] for s in (True, False)]
        if metric == 'hunk_overlap':
            cells = [[int(sum(v)), len(v)-int(sum(v))] for v in (x,y)]
            p = stats.fisher_exact(cells, alternative='two-sided').pvalue
        else:
            p = stats.mannwhitneyu(x, y, method='asymptotic', alternative='two-sided',
                                   use_continuity=True).pvalue
        delta = sum((a>b)-(a<b) for a in x for b in y)/(len(x)*len(y))
        rows.append(dict(agent=group[0]['agent'], scenario=scenario, metric=metric,
                         n_success=len(x), n_failure=len(y), mean_success=np.mean(x),
                         mean_failure=np.mean(y), median_success=np.median(x),
                         median_failure=np.median(y), delta=delta, p=p))
    for r, adj in zip(rows, adjust([r['p'] for r in rows])):
        r['p_holm'] = adj
    return rows


def validate(data, base):
    for r in read(STATS/'descriptive.csv'):
        v = [a[r['metric']] for a in data if a['agent']==r['agent']
             and a['success']==(r['resolved']=='True')]
        lo, med, hi = np.percentile(v, [25,50,75])
        for m, val in dict(n=len(v), mean=np.mean(v), sd=np.std(v,ddof=1),
                           q1=lo, median=med, q3=hi, iqr=hi-lo).items():
            equal(val, r[m], (r['metric'],m))
    expected = {(r['agent'],r['metric']):r for r in read(STATS/'tests.csv') if r['scenario']=='main'}
    check(len(expected)==len(base)==12, 'family size')
    for r in base:
        for field in ['delta','p','p_holm']:
            equal(r[field], expected[r['agent'],r['metric']][field], field)
    by_task = defaultdict(dict)
    for r in data:
        by_task[r['task']][r['success']] = r
    pairs = [v for v in by_task.values() if len(v)==2]
    check(len(pairs)==30, 'discordant pairs')
    table = read(STATS/'paired.csv')
    raw = []
    for r in table:
        m = r['metric']
        v = [a[True][m]-a[False][m] for a in pairs]
        pos, neg = sum(x>0 for x in v), sum(x<0 for x in v)
        for field, val in dict(positive=pos,negative=neg,ties=len(v)-pos-neg,
                               median_difference=np.median(v),mean_difference=np.mean(v)).items():
            equal(val, r[field], (m,field))
        raw.append(stats.binomtest(pos,pos+neg).pvalue if pos+neg else 1.)
    for r, p, adj in zip(table,raw,adjust(raw)):
        equal(p,r['p'],r['metric'])
        equal(adj,r['p_holm'],r['metric'])


def positions(diff):
    # Old-side line numbers for deletions/replacements. A pure insertion
    # occupies one gap after the preceding base line. Context is excluded.
    paths, added, changed = set(), set(), set()
    for part in re.split(r'^diff --git ', diff, flags=re.M)[1:]:
        header, *lines = part.splitlines()
        left, right = header.split(' b/',1)
        check(left=='a/'+right, 'unexpected rename or quoted path')
        paths.add(right)
        if '--- /dev/null' in lines or any(l.startswith('new file mode ') for l in lines):
            added.add(right)
        cursor = None
        for line in lines:
            if line.startswith('@@ '):
                match = re.match(r'@@ -(\d+)(?:,(\d+))? \+',line)
                check(match, 'invalid hunk')
                cursor = int(match[1]) + int(match[2]=='0')
                prev = ' '
                continue
            if cursor is None or line.startswith('\\'):
                continue
            if line.startswith('-'):
                changed.add((right,2*cursor))
            elif line.startswith('+') and prev==' ':
                changed.add((right,2*cursor-1))
            if line.startswith((' ','-')):
                cursor += 1
            prev = line[:1]
    return paths, added, changed


def check_trajectory(r, corrections, evidence):
    # Read raw evidence separately from the evaluation reports. Neither the
    # official patch nor the outcome is needed to identify a first edit.
    a, t = r['agent'], r['task']
    data = ROOT/'data'
    raw = json.loads((data/'raw'/a/(t+'.json')).read_bytes())
    visible = (data/'visible'/a/(t+'.jsonl')).read_text(encoding='utf8')
    rows = [x for x in map(json.loads, visible.splitlines()) if x['event'] != 'error']
    if a == 'sweagent':
        cmds = [(i, None, step['action'], step.get('observation') or '')
                for i, step in enumerate(raw['trajectory'])]
    else:
        calls = [(i, c) for i, msg in enumerate(raw) if msg['role']=='assistant'
                 for c in msg.get('tool_calls') or []]
        replies = [(j, m) for j, m in enumerate(raw) if m['role']=='tool']
        check(len(calls)==len(replies)==len({c['id'] for i, c in calls}), t)
        cmds = []
        for i, call in calls:
            (j, msg), = [(n, v) for n, v in replies if v['tool_call_id']==call['id']]
            check(i < j, (t,i))
            f = call['function']
            args = json.loads(f['arguments'])
            cmd = f['name']
            if cmd=='execute_bash':
                cmd = args['command']
            elif cmd=='str_replace_editor':
                cmd += ' ' + args['command'] + ' ' + args['path']
            content = msg['content']
            obs = content if isinstance(content,str) else '\n'.join(v.get('text','') for v in content)
            cmds.append((i,call['id'],cmd,obs))
    check(len(cmds)==len(rows)==r['n_steps'], t)
    for fragment in evidence:
        i, _, _, obs = cmds[int(fragment['step'])-1]
        check(int(fragment['source_index'])==i and fragment['observation_excerpt'] in obs
              and hashlib.sha256(obs.encode()).hexdigest()==fragment['observation_sha256'],
              fragment['case_id'])
    first = True
    for n, ((i, call, cmd, obs), x) in enumerate(zip(cmds,rows),1):
        check((x['step'],x['source_index'],x['call_id'],x['command'])==
              (n,i,call,cmd[:500]), (a,t,n))
        if x['event']=='edit' and first:
            first = False
            r['first_kind'] = x['subtype']
            check(len(x['files'])==1 and x['files'][0].endswith('.py'), (a,t,n))
        reason = None
        if x['event']=='edit':
            if obs.startswith('No replacement was performed'):
                reason = 'replacement_not_performed'
            if re.match(r'^The parent directory .+ does not exist\.',obs):
                reason = 'parent_directory_missing'
        status = re.search(r'\[Command finished with exit code (-?\d+)\]\s*$',obs)
        if status:
            check(int(status[1]) == x['exit_code'], ('wrong tool status',a,t,n))
        if x['internal_check_failed']:
            check(x['event']=='test' and '✗' in obs and status, (a,t,n))
            reason = 'internal_check_failure'
        if reason:
            check(x['has_error'], ('unmarked failure',a,t,n))
            corrections.append(dict(agent=a,instance_id=t,step=n,source_index=i,
                                    reason=reason,has_error=int(x['has_error']),
                                    exit_code=x['exit_code']))


def simulated():
    totals = Counter()
    for step, ai in zip(read(ROOT/'audit/steps.csv'),read(OUT/'simulated_labels.csv'),strict=True):
        check(all(ai[k]==step[k] for k in ('audit_id','step')), 'unmatched audit step')
        totals['steps'] += 1
        totals['actions'] += ai['ai_action']==step['parsed']
        totals['original'] += ai['ai_error']==ai['program_error_5dcc25b']
        totals['revised'] += int(ai['ai_error'])==(step['error_flag']=='True')
    print('AI comparison:',dict(totals))
    check(totals==dict(steps=648,actions=612,original=618,revised=625),'AI comparison')


def local_checks(data):
    audit = ROOT/'audit'
    items = read(audit/'outcomes.csv')
    evidence = read(audit/'evidence.csv')
    check(len(items)==20 and len(evidence)==40, 'case coverage')
    lookup = {(r['agent'], r['task']):r for r in data}
    for item in items:
        r = lookup[key(item)]
        r['case_id'] = item['case_id']
        check(item['resolved']==str(r['success']), item['case_id'])
        equal(item['steps'],r['n_steps'],item['case_id'])
        equal(item['file_jaccard'],r['file_jaccard'],item['case_id'])
        equal(item['hunk'],r['hunk_overlap'],item['case_id'])
        r['evidence'] = [x for x in evidence if x['case_id']==item['case_id']]
        check([x['event'] for x in r['evidence']]==['edit','test'],item['case_id'])
    corrections = []
    for r in data:
        check_trajectory(r, corrections, r.get('evidence', []))
    counts = Counter()
    detail = []
    for r in data:
        a, t = r['agent'], r['task']
        folder = ORACLE/a/t
        report = json.loads((folder/'report.json').read_bytes())[t]
        st = report['tests_status']
        if 'case_id' in r:
            item, = [x for x in items if x['case_id']==r['case_id']]
            for kind in ('FAIL_TO_PASS','PASS_TO_PASS'):
                for flag in ('success','failure'):
                    equal(len(st[kind][flag]),item[kind+'_'+flag],r['case_id'])
        target = bool(st['FAIL_TO_PASS']['failure'])
        regression = bool(st['PASS_TO_PASS']['failure'])
        check(st['FAIL_TO_PASS']['success'] or target, 'empty target set')
        check(report['resolved']==r['success']==(not target and not regression), t)
        counts[a, target, regression] += 1
        gold = json.loads((ORACLE/'references'/(t+'.json')).read_bytes())['rows'][0]['row']
        check(gold['instance_id']==t and gold['base_commit']==r['base'], t)
        files, added, changed = positions((folder/'patch.diff').read_text(encoding='utf8'))
        ref, _, expected = positions(gold['patch'])
        equal(len(files&ref)/len(files|ref), r['file_jaccard'], t)
        equal(len(files&ref)/len(ref), r['file_coverage'], t)
        r['strict'] = int(bool(changed & expected))
        existing = files-added
        r['existing'] = len(existing&ref)/len(existing|ref)
        detail.append(dict(agent=a,instance_id=t,case_id=r.get('case_id',''),resolved=r['success'],
                           first_edit_type=r['first_kind'],target_failure=target,
                           regression_failure=regression,added_files=len(added),
                           new_ref_files=len(ref & added),strict=r['strict'],
                           existing=r['existing']))
    fixed = {(key(r), str(r['step'])):r for r in corrections}
    original = read(OUT/'evidence_flags.csv')
    for before in original:
        after = fixed[key(before),before['step']]
        check(str(after['source_index'])==before['source_index'] and
              (before['outer_code']==str(after['exit_code']) if before['outer_code']
               else before['reason']==after['reason']), before)
    print('Verified archived findings:',len(original),'Current diagnostics:',len(corrections))
    save(OUT/'corrections.csv',corrections)
    save(OUT/'run_checks.csv',detail)
    print('agent, any target failure, any regression failure:', sorted(counts.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--local', action='store_true', help='also read cached reports and diffs')
    args = parser.parse_args()
    data = dataset()
    agents = sorted({r['agent'] for r in data})
    groups = [[r for r in data if r['agent']==a] for a in agents]
    base = [row for g in groups for row in family(g,'main')]
    validate(data,base)
    simulated()
    save(OUT/'joint_holm.csv',[dict(agent=r['agent'],metric=r['metric'],p=r['p'],
                                     p_holm_12=p) for r,p in zip(base,adjust([r['p'] for r in base]))])
    print('Matched process metrics, descriptive statistics, main tests and paired tests.')
    rows = list(base)
    for group in groups:
        for repo in sorted({r['repo'] for r in group}):
            rows.extend(family([r for r in group if r['repo']!=repo], 'omit:'+repo))
    save(OUT/'by_repository.csv',rows)
    if args.local:
        local_checks(data)
        rows = [r for g in groups for s in ['strict','existing'] for r in family(g,s)]
        save(OUT/'by_definition.csv',rows)


if __name__ == '__main__':
    main()
