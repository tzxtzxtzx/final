"""Offline manuscript checks. Run from the repository root, without private caches."""
import csv
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from statistics import median
from zipfile import ZipFile

AGENTS = ['sweagent', 'openhands']
LABELS = ['SWE-agent', 'OpenHands']
GROUPS = [(a, y) for a in AGENTS for y in ('True', 'False')]
METRICS = dict(zip('n_steps first_edit test_rate repeat_rate file_jaccard hunk_overlap'.split(),
                   '轨迹长度 首次编辑位置 测试调用频率 重复编辑率 文件对齐度 代码块重叠率'.split()))
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def check(actual, expected, label):
    if actual != expected:
        raise ValueError(f'{label}: found {actual!r}, expected {expected!r}')


def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def table(text, tag):
    blocks = re.findall(r'^表 ' + re.escape(tag) + r'　[^\n]+\n\n((?:\|[^\n]*\n)+)', text, re.M)
    check(len(blocks), 1, tag)
    return [[c.strip().replace('**', '').replace('−', '-') for c in line.strip('|').split('|')]
            for line in blocks[0].splitlines()[2:]]


def compare(text, tag, rows):
    actual = table(text, tag)
    check(len(actual), len(rows), tag)
    for i, (found, expected) in enumerate(zip(actual, rows), 1):
        check(found, expected, f'{tag} row {i}')
    print(f'{tag}: {len(rows)} rows OK')


def manuscript(name):
    path = Path('thesis') / name
    text = path.with_suffix('.md').read_text(encoding='utf8')
    blocks = re.findall(r'^(?:\|[^\n]*\n)+', text+'\n', re.M)
    md = [[[c.strip().replace('**','') for c in line.strip('|').split('|')]
           for line in block.splitlines() if not line.startswith('|---')] for block in blocks]
    refs = re.findall(r'^\[(\d+)\] (.+?) (https://\S+)$', text, re.M)
    check([int(i) for i, _, _ in refs], list(range(1, len(refs)+1)), name+' references')
    check({int(i) for group in re.findall(r'\[([\d,]+)\]', text.split('\n[1] ')[0])
           for i in group.split(',')}, set(range(1, len(refs)+1)), name+' citations')
    with ZipFile(path.with_suffix('.docx')) as z:
        root = ET.fromstring(z.read('word/document.xml'))
        rel = {r.get('Id'):r.get('Target') for r in ET.fromstring(z.read('word/_rels/document.xml.rels'))}
        def content(el):
            return ''.join(t.text or '' for t in el.iter(W+'t'))
        word = [[[content(c) for c in r.findall(W+'tc')] for r in t.findall(W+'tr')]
                for t in root.iter(W+'tbl')]
        check(len(word), len(md), name+' tables')
        for i, (a,b) in enumerate(zip(word, md), 1):
            check(a,b,f'{name} table {i}')
        paras = list(root.find(W+'body').findall(W+'p'))
        lines = {content(p):p for p in paras}
        for line in text.splitlines():
            if line and not line.startswith(('#','|','!','[')):
                check(line.replace('**','') in lines, True, name+' '+line[:40])
        for i, title, url in refs:
            para = lines[f'[{i}] {title} {url}']
            link = next(para.iter(W+'hyperlink'))
            check(rel[link.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']], url, name+' reference '+i)
        images = re.findall(r'^!\[.*?\]\((.+?)\)', text, re.M)
        embeds = [v for e in root.iter() for k,v in e.attrib.items() if k.endswith('}embed')]
        check(len(embeds), len(images), name+' figures')
        for rid, png in zip(embeds, images):
            check(z.read('word/'+rel[rid]) == (path.parent/png).read_bytes(), True, png)
        print(f'{name}: {len(md)} tables, {len(refs)} links, {len(images)} figures OK')
    return text


def main():
    draft, proposal = map(manuscript, ['draft', 'proposal'])
    counts = Counter((r['agent'],r['event']) for r in read('results/paired_60/actions.csv'))
    rows = []
    for event, label in zip('read search edit test submit aux other'.split(),
                            '阅读 检索 编辑 测试 显式提交 辅助 未分类'.split()):
        x,y = [counts[a,event] for a in AGENTS]
        rows.append([label, f'{x:,}', f'{y:,}', f'{x+y:,}'])
    totals = [sum(v for (a,_),v in counts.items() if a==agent) for agent in AGENTS]
    compare(draft,'5-1',rows+[['总步数',*[f'{n:,}' for n in totals+[sum(totals)]]]])
    stats = {(r['agent'],r['resolved'],r['metric']):r for r in read('results/statistics/descriptive.csv')}
    rows = []
    for m in list(METRICS)[:4]:
        values = []
        for a,y in GROUPS:
            r = stats[a,y,m]
            nums = [float(r[k]) for k in ('median','q1','q3')]
            v,l,h = [f'{x:g}' if m=='n_steps' else f'{100*x:.1f}' for x in nums]
            values.append(f'{v} [{l}, {h}]')
        rows.append([METRICS[m],*values])
    compare(draft,'5-2',rows)
    tests = {(r['agent'],r['metric']):r for r in read('results/statistics/tests.csv') if r['scenario']=='main'}
    rows = []
    for label,a in zip(LABELS,AGENTS):
        for m,title in METRICS.items():
            r = tests[a,m]
            stat = f"OR {float(r['odds_ratio']):.2f}" if r['odds_ratio'] else f"{float(r['U']):g}"
            d,l,h,p,q = [float(r[k]) for k in ('delta','ci_low','ci_high','p','p_holm')]
            rows.append([label,title,stat,f'{d:.3f} [{l:.3f}, {h:.3f}]',f'{p:.4f}',f'{q:.4f}'])
    compare(draft,'5-3',rows)
    labels = {(r['agent'],r['instance_id']):r['resolved'] for r in read('results/paired_60/features.csv')}
    rates = read('results/paired_60/test_rates.csv')
    rows = []
    for a,y in GROUPS:
        group = [r for r in rates if r['agent']==a and labels[a,r['instance_id']]==y]
        check(len(group),30,a+y)
        rows.append([LABELS[AGENTS.index(a)],'成功' if y=='True' else '失败',
                     str(sum(int(r['queries']) for r in group)),
                     *[f"{100*median(float(r[k]) for r in group):.1f}" for k in ('test_rate','narrow')]])
    compare(draft,'5-4',rows)
    scenarios = {(r['scenario'],r['metric']):r for f in ('by_repository','by_definition')
                 for r in read('review/'+f+'.csv') if r['agent']=='sweagent'}
    ordered = sorted(tests, key=lambda k:float(tests[k]['p']))
    holm, hi = {}, 0
    for i,k in enumerate(ordered):
        hi = max(hi,min(1,(len(ordered)-i)*float(tests[k]['p'])))
        holm[k] = hi
    rows = []
    for title,scenario in zip(['主分析','排除 Django','仅计改动位置','排除新增文件','十二项合并校正'],
                              ['main','omit:django__django','strict','existing','joint']):
        vals = []
        for m in ('file_jaccard','hunk_overlap'):
            r = scenarios['main' if scenario=='joint' else scenario,m]
            p = holm['sweagent',m] if scenario=='joint' else float(r['p_holm'])
            vals.extend([f"{float(r['delta']):.3f}",f'{p:.4f}'])
        rows.append([title,r['n_success']+'/'+r['n_failure'],*vals])
    compare(draft,'5-5',rows)
    matches = {r['sample']:r for r in read('review/robust_match.csv') if r['metric']=='recall'}
    def match_row(title,key):
        r = matches[key]
        return [title,r['tasks'],f"{100*float(r['mean']):+.2f}",
                f"{100*float(r['lo']):.2f}～{100*float(r['hi']):.2f}"]
    keys = ['all','same_loc','same_budget','same_budget_loc']
    compare(draft,'5-6',[match_row(t,k) for t,k in zip(
        '不限规模 总增删行数相同 逐文件位置数相同 同时满足两项'.split(),keys)])
    compare(proposal,'1-1',[match_row(t,keys[i]) for t,i in zip(
        '同题 逐文件位置数相同 再限总增删行相同'.split(),[0,2,3])])
    runs = [r for r in read('review/final_runs.csv') if r['sample']=='original']
    groups = [[r for r in runs if r['status']=='success'],[r for r in runs if r['status']!='success'],
              [r for r in runs if r['status']=='regression_only']]
    check(list(map(len,groups)),[60,60,9],'run groups')
    compare(draft,'5-7',[[title,*[str(sum(r['terminal']==key for r in g)) for g in groups]]
                         for title,key in zip('没有调用 无可识别汇总 明确失败 明确通过'.split(),
                                              ['no_call','unobserved','fail','pass'])])


if __name__ == '__main__':
    main()
