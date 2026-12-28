"""Cross-check coded cases and export step and test-file evidence, never run raw commands."""
import csv
import json
from pathlib import Path
import re
from check import OUT, ORACLE, check, read, save, positions

TREE = re.compile(r'(^|/)(tests?|testing)/')
NOTES = {
    '02':'新增权限测试，修改并删除其中一个自建方法，保留另一个',
    '05':'新增唯一约束测试文件，修改设置与模型',
    '06':'删除失败自建用例，最终既有测试文件只增空行',
    '08':'在已有文件临时试验并新增文件，注释四个自建输入并改正则预期',
    '10':'修改仓库已有的日期格式期望，保留到提交',
    '15':'反转既有断言，后恢复原文件',
    '20':'增加调试打印，后恢复原断言形式',
}


def run():
    with (OUT/'causes.tsv').open(encoding='utf8') as f:
        codes=list(csv.DictReader(f, delimiter='\t'))
    cases=[r for r in read(OUT/'reliability_behavior.csv') if r['kind']=='individual'
           and float(r['coverage'])==1 and int(r['overlap'])]
    check(len(cases)==len(codes)==26, 'sample')
    evidence=read(OUT/'reliability_items.csv')
    result=[]
    for c,r in zip(codes,cases):
        a,t,i=c['agent'],c['task'],c['id']
        check((a,t)==(r['agent'],r['task']),i)
        raw=json.loads(Path('data/raw',a,t+'.json').read_bytes())
        v=[e for e in map(json.loads,Path('data/visible',a,t+'.jsonl').read_text('utf8').splitlines())
           if e['event']!='error']
        if a=='openhands':
            calls=[json.loads(k['function']['arguments']) for m in raw if m['role']=='assistant'
                   for k in m.get('tool_calls') or []]
            replies={m['tool_call_id']:str(m['content']) for m in raw if m['role']=='tool'}
            check(len(v)==len(calls),i)
            obs={e['step']:replies[e['call_id']] for e in v}
        else:
            check(len(v)==len(raw['trajectory']),i)
            obs={e['step']:raw['trajectory'][e['source_index']]['observation'] for e in v}
        edits=[e for e in v if e['event']=='edit' and not e['has_error'] and
               any(TREE.search(p) for p in e['files'])]
        check(bool(edits)==(i in NOTES),i)
        patch=(ORACLE/a/t/'patch.diff').read_text('utf8')
        gold=json.loads((ORACLE/'references'/(t+'.json')).read_bytes())['rows'][0]['row']
        files,added,lines=positions(patch)
        refs,_,target=positions(gold['patch'])
        check(refs<=files,i)
        trees={p for p in files if TREE.search(p)}
        if i=='08':
            check(calls[131]['new_str'].count("# ('")==4 and 'expected_pattern' in calls[132]['new_str'],i)
            check('FAILED (failures=5)' in obs[131] and 'Ran 3 tests' in obs[134] and 'OK' in obs[134],i)
        if i=='06':
            check('FAIL: test_fk_assignment_before_pk_set' in obs[64] and not calls[65]['new_str'].strip(),i)
        if i=='02':
            check('test_inline_change_m2m_add_perm_only' in obs[130] and not calls[131]['new_str'].strip(),i)
        if i=='20':
            check('DEBUG' in raw['trajectory'][89]['action'] and not trees,i)
        if i=='15':
            check('... ok' in obs[42] and 'FAIL: test_load_empty_dir' in obs[68] and not trees,i)
        def paths(items):
            return '|'.join(sorted(items))
        tests=[e for e in evidence if (e['agent'],e['task'])==(a,t) and e['evidence'] in ('direct','description')]
        result.append(dict(id=i,agent=a,task=t,status=r['status'],category=c['category'],
                  reference_files=paths(refs),strict_hit=int(bool(lines&target)),test_example=tests[0]['name'],
                  log_line=tests[0]['line'],edit_steps='|'.join(str(e['step']) for e in edits),
                  touched=paths({p for e in edits for p in e['files'] if TREE.search(p)}),
                  submitted_existing=paths(trees-added),submitted_new=paths(trees&added),
                  added_root_scripts=paths({p for p in added if '/' not in p and p.endswith('.py')}),
                  later_name_steps=r['mention_steps'],note=NOTES.get(i,'未识别测试目录内成功编辑')))
    save(OUT/'trace26.csv',result)
    print('tasks',len({r['task'] for r in result}),'strict',sum(r['strict_hit'] for r in result),
          'root scripts',sum(bool(r['added_root_scripts']) for r in result))


if __name__=='__main__':
    run()
