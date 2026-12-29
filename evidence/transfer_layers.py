"""Evidence ledger. Keep solver output and independent entailment checks separate."""
from benchmark import load,write
import csv
from benchmark import OUT


def implication(extras):
    pairs=[p.split('=',1) for p in extras.split('|') if p]
    for k,p in pairs:
        for j,q in pairs:
            if k=='has' and j=='absent' and q in p:
                return p,q


def audit():
    for r in load('transfer_grid'):
        if r['unrestricted']=='unknown':
            pair=implication(r['extras'])
            yield dict(extras=r['extras'],smt='unknown',reason=' contains '.join(pair) if pair else '',
                       secondary='empty' if pair else 'unknown')


def ledger():
    # Editorial interpretation of named projections, not learned labels.
    descriptions={
        'normalized_text':('E2','complete_projected','正则文本和顺序，未证明编译对象等价'),
        'stable_output':('E5','partial','历史同源码恢复检查后失败，见 linkage 与 loss_audit，未提交测试编辑'),
        'replacement':('E3','changed','两个术语对象投影要求互换，未证明哪个投影可达'),
        'attribute_vector':('E4','changed','参考要求 irrational=False，向量满足改后检查但违背参考，属性可达性未知'),
        'rendered_tuple':('E2','complete_projected','长度和渲染文本，元素原始类型与对象相等性未知'),
        'bar_positions':('E3','partial','固定首项非数值，后两项均有限仍可能不同于旧坐标'),
        'type_omitted':('E3','escape','空元组通过长度检查，旧检查要求列表'),
        'level_count':('E3','escape','三个等高线级别满足新检查，旧检查要求五个'),
        'dtype_unit':('E3','escape','同为时间间隔类型，毫秒与秒不同'),
    }
    for name in ('transfer_cases','transfer_scripts'):
        for r in load(name):
            key=r.get('kind',r['projection'])
            if key in ('drop_index','stronger_contract','independent_baseline'):
                continue
            if key=='output_text':
                if r['step']=='57':
                    # String membership is transitive, independent of the solver timeout.
                    level,label,why='E2','stronger','子串传递性证明无遗漏，但仅含短名称的输出被误拒的可能性增加'
                else:
                    level,label,why='E3','changed','example.foo() bar() 满足新条件但违反原禁止项'
            else:
                level,label,why=descriptions[key]
                expected='complete' if label=='complete_projected' else label
                if r['status']!=expected:
                    raise ValueError((key,r['status']))
            if level=='E5':
                history,=[x for x in load('loss_audit') if x['task']==r['task'] and x['pair']=='46-56']
                link,=[x for x in load('linkage_matches') if x['task']==r['task'] and x['editor']==r['agent']]
                unit,=[u for u in load('transfer_units') if u['unit']==r['unit']]
                if (history['ref'],history['submission'],link['own'],unit['sha'])!=('PP','PF','1',link['trace']):
                    raise ValueError('historical identity mismatch')
            yield dict(task=r['task'],source=r.get('source','outside'),agent=r['agent'],step=r['step'],
                       projection=r['projection'],solver=r['status'],decision=label,level=level,scope=why)


if __name__=='__main__':
    unresolved=list(audit())
    with (OUT/'transfer_secondary.csv').open('w',encoding='utf8',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=['extras','smt','reason','secondary'],lineterminator='\n')
        writer.writeheader()
        writer.writerows(unresolved)
    write('transfer_layers.csv',list(ledger()))
