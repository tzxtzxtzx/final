"""Audit identical-command transitions. Interpretations are curated, not inferred from counts."""
import hashlib
import json
import re
from benchmark import load, write, OUT

# task, first step -> check in raw feedback, direction, failure mechanism, comparison
NOTES = {
('13346','105'):('QuerySet []','同向','JSON 键的 IN 查询返回空集，新增检查预期两个对象。','官方 test_key_in 同样检查键值列表和对象切片。'),
('11999','32'):('Custom Override','同向','显示方法返回 Active，新增检查预期模型自定义的 Custom Override。','官方也要求自定义显示方法生效，使用了另一模型。'),
('15695','51'):('unexpectedly found','冲突','反向迁移后仍能找到新索引，测试改为要求其消失。','官方要求此时新索引仍存在。中间还有辅助脚本操作，不能确认只有测试变化。'),
('15695','84'):('unexpectedly found','冲突','相邻两次运行之间编辑了索引不存在断言，再次因新索引仍在而失败。','与官方的存在断言相反。与 51→61 同题同方法，不能视为独立复现。'),
('12039','46'):('FIRST_COLUMNDESC','同向','列名与 DESC 之间缺少空格。5 条失败记录含重复子测试。','官方也检查列和后缀之间的空格，检查入口不同。'),
('12276','36'):('True is not False','同向','文件已有初值时控件仍要求必填，新增检查预期 False。','官方通过有初值的文件表单检查 required 属性消失。'),
('11239','36'):('verify-ca','同向','SSL 配置检查预期 verify-ca，实际取到 None。','官方同样测试将 SSL 选项传给 PostgreSQL 客户端。'),
('14140','29'):('not subscriptable','执行异常','两个新检查在分解条件时因对象不可下标访问而中断。','官方也覆盖布尔表达式。须区分实现异常和断言不符。'),
('16333','60'):('before this many-to-many','执行异常','读取未保存用户的 groups 关系时缺少主键，计数断言未完成。','官方测试保存后的多对多关系，当前反馈不能判定保存后行为。'),
('15851','31'):('dbname\', \'--help','同向','实际把 dbname 放在 --help 之前，测试改为要求选项在前。','与官方顺序一致。SWE-agent 第 63 步恢复旧预期，方向恰好相反。'),
('14315','36'):('{},','待辨','命令参数相同，环境字段实际为空字典，预期为 None。','官方在调用进程时检查 env=None，不能据此要求辅助函数也返回 None。'),
('16899','22'):('refers to','同向','只读字段报错文本未指明具体缺失的字段名。','官方新增的消息也要求指出 nonexistent，不能推断两套测试完全等价。'),
('13933','32'):('not found in','待辨','测试要求默认无效选项消息含对象编号，实际消息不含该编号。','官方使用自定义消息模板插入值，不能直接推及默认消息。'),
('16032','76'):('Element counts','同向','新增子查询用例中，出版商结果集合的元素计数不符。','官方也测试带注解及别名过滤的子查询。只确认目标相近。'),
('10973','20'):('No such file or directory','执行异常','六个用例均因找不到 psql 而中断。','模拟进程调用未隔离外部依赖，实际参数断言无法完成。')
}


def collect():
    from transfer import events,trace
    from snapshots import gold
    refs=gold()
    for r in load('oracle_traces'):
        t=r['task']
        token,group,note,comparison=NOTES[t[-5:],r['first']]
        raw=trace(r['agent'],t)[0].read_bytes()
        seq=list(events.openhands(json.loads(raw)))
        a,b=[int(r[k])-1 for k in ('first','second')]
        cmd=seq[a][1].strip()
        assert cmd==seq[b][1].strip()
        text=seq[b][2]
        if t.endswith('14315'):
            token='{},' if '{},' in text else '{}) !='
        assert token in text,t
        assert 'exit code 0' in seq[a][2] and 'exit code 1' in text,t
        failed=re.findall(r'^(FAIL|ERROR): (\w+)',text,re.M)
        assert '|'.join(n for _,n in failed)==r['failures']
        assert {x for x,_ in failed}==({'ERROR'} if group=='执行异常' else {'FAIL'})
        edits=[str(i+1) for i in range(a+1,b) if 'has been edited.' in seq[i][2]]
        assert edits,t
        yield dict(**r,group=group,note=note,comparison=comparison,edits='|'.join(edits),
                   trace_sha=hashlib.sha256(raw).hexdigest(),command_sha=hashlib.sha256(cmd.encode()).hexdigest(),
                   official_sha=hashlib.sha256(refs[t]['test_patch'].encode()).hexdigest())


def build():
    data=dict(traces=load('review15'),runs=load('loss_audit'))
    (OUT/'review15.js').write_text('const auditData='+json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')+';\n',encoding='utf8')


if __name__=='__main__':
    import sys
    if '--raw' in sys.argv:
        write('review15.csv',list(collect()))
    build()
