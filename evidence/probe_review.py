"""Evidence coding for the previous open stratum. Requires archive for regeneration."""
import json
import re
from itertools import product
from hashlib import sha256
from independence_scan import DATA, gold, load, write, sources, steps

# Only applies to the open records from 7b02cb9. Unit = one action.
CODES = """
21568 90,97 tooling 临时打印日期格式诊断并还原，列表与预期的相等检查保留
21568 65,71,105,106 uncertain 需求涉及日期间距，参考改动还涉及格式串和样式，不能只凭Jan后空隙定性
21568 102,103 reversal 分别撤回65和71，随后105和106再次修改
8898 50,52,44 input 替换错误正则输入，缺少同输入错误位置与消息的直接对照
8898 47 partial 参考返回编译后的正则，核对pattern及列表长度有依据，未核对标志
5809 34,60 support 参考将lexer置为text，代入保留的子串断言与编辑等价
13328 38 input 删除构造参数，布尔特征需求未规定该参数
13328 56 uncertain 删除布尔输入测试函数，需求覆盖此行为，尚无整套测试净损失证据
7440 87 partial 参考术语标识保留大小写，MySQL对象元组并非相同输入
7590 46 partial 需求支持带单位的用户定义字面量，编码字符串仍需单独验证
7748 62 uncertain 重载方法文档涉及缩进与签名，参考样例不能确认该文本布局
7889 26 tooling 导入类型工具和模拟子类工厂，未直接修改判据
7910 46,47 tooling 重命名装饰器定义及其引用，文档输出无直接比较变化
8035 57,61 input 私有成员选择及元数据场景调整，不能假定输入相同
8265 50 support 参考元组保留括号，去掉行末注释和外部空格后输入预期一致
8548 48 partial 检查存在继承属性符合需求方向，非空不足以证实指定属性齐全
8551 151,153,156 tooling 清理或调整交叉引用诊断输出，差异内未见预期值替换
8595 58 partial 参考空导出列表保留模块文档但不导出函数，样例文档不同
9229 48,59,61 input 修改选项或别名样本集合，核查范围改变
9229 60 tooling 调整类型导入，未直接修改判据
9229 63 uncertain 具体文档片段改为非空内容筛选，可能接受无关说明，需核实下游使用
12481 42 support 单元素循环为恒等，随后交换1和2得到映射0、2、1，符合复合循环要求
15017 40 partial 参考支持秩零数组下标0返回x，新增下标1异常类型另需核验
15976 35,37 partial 参考支持msup根及子节点层级，跨行文本未做完整树等价证明
16597 118,120 mixed 参考支持noninteger为真，irrational应为假，逐属性验证
18211 58 partial 需求支持返回ConditionSet，类型变量和基集检查不能保证约束表达式正确
23950 66 input 对多符号异常改测另一表达式，原FiniteSet(y)结果检查未补回
23950 49 support 三条核心集合结果均见参考新增行，额外关系式不计入支持范围
"""


def digest(text):
    return sha256(text.encode()).hexdigest()


def run():
    labels = {}
    for line in CODES.strip().splitlines():
        task,indices,category,note = line.split(maxsplit=3)
        for i in indices.split(','):
            if (task,i) in labels:
                raise ValueError('duplicate')
            labels[task,i] = category,note
    reference=gold()
    cache=json.loads((DATA/'ind-review.json').read_bytes())
    records,grid=[],[]
    for r in load('independence_cases'):
        if r['assessment']!='open':
            continue
        t,a,k = (r[field] for field in ('task','agent','step'))
        tid=t.split('-')[-1]
        category,note=labels.pop((tid,k))
        _,x,y=cache[f'{t}/{a}/{k}']
        if digest(json.dumps([x,y]))!=r['delta']:
            raise ValueError('changed edit')
        issue=reference[t]['problem_statement']
        patch=reference[t]['test_patch']
        added=[l[1:].strip() for l in patch.splitlines() if l.startswith('+') and not l.startswith('+++')]
        matches=[l for l in y if l in added and not l.startswith('#')]
        records.append(dict(task=t,agent=a,step=k,category=category,note=note,
                            exact_new_lines=len(matches),issue=digest(issue),patch=digest(patch),delta=r['delta']))
        if tid=='16597':
            symbol={'118':'oo','120':'mm'}[k]
            def pair(lines):
                result=[]
                for prop in ('noninteger','irrational'):
                    pattern=rf'assert {symbol}\.is_{prop} is (True|False|None)'
                    value,=[m[1] for l in lines if (m:=re.fullmatch(pattern,l))]
                    result.append(value)
                return tuple(result)
            old,new,ref=map(pair,(x,y,added))
            for v in product(('None','False','True'),repeat=2):
                grid.append(dict(task=t,agent=a,step=k,symbol=symbol,noninteger=v[0],irrational=v[1],
                                 old=int(v==old),new=int(v==new),reference=int(v==ref)))
    if labels:
        raise ValueError('unmatched labels')
    path,=[p for t,a,p in sources() if t=='sympy__sympy-16597' and a=='openhands']
    obs={i:o for i,c,o,args in steps('openhands',json.loads(path.read_bytes()))}
    if not (all(s+'.is_irrational: True' in obs[117] for s in ('oo','mm'))
            and all('1 passed' in obs[i] for i in (129,130))):
        raise ValueError('observations changed')
    write('probe_review.csv',records)
    write('probe_attributes.csv',grid)


if __name__=='__main__':
    run()
