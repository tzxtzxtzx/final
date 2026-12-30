"""Render eight print figures from frozen tables and documented case evidence only."""
import argparse
import csv
import os
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".mpl"))
import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle

OUT = ROOT / "results" / "core_figures"
MAIN = "results/paired_60/"
INK, TEAL, RUST = "#182F43", "#006D77", "#A9411B"
GRAY, RULE, PALE = "#486075", "#C7D3DB", "#EFF3F6"
MINT, PEACH = "#DCF0ED", "#FBEAE1"
WHITE = "#FFFFFF"
META = {"CreationDate": None, "ModDate": None, "Creator": "Repository trajectory study"}


def table(file, **where):
    with (ROOT / (file + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if all(r[k] == v for k, v in where.items())]


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def text(x, y, s, size=19, color=INK, bold=False, ha="left"):
    return plt.gca().text(x, y, str(s), fontsize=size / 2, color=color, ha=ha, va="center",
                          weight="bold" if bold else "normal", zorder=5, linespacing=1.5)


def mid(x, y, s, *args):
    return text(x, y, s, *args, ha="center")


def box(x, y, w, h, color):
    plt.gca().add_patch(Rectangle((x, y), w, h, color=color, lw=0, zorder=0))


def line(x, y, x2, y2, color=RULE, width=.7, style="-"):
    plt.plot([x, x2], [y, y2], lw=width, color=color, linestyle=style, zorder=1)


def arrow(x, y, x2, y2):
    plt.annotate("", (x2, y2), (x, y), arrowprops=dict(
        arrowstyle="-|>", lw=1, color=GRAY, mutation_scale=10, shrinkA=0, shrinkB=0))


def dot(x, y, color, marker="o", size=7):
    plt.plot(x, y, marker=marker, ms=size, color=color, mec=WHITE, mew=.7, zorder=3)


def page(num, title, tag, note):
    fig = plt.figure(figsize=(500/72, 300/72), dpi=144)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 1000), ylim=(600, 0))
    ax.axis("off")
    box(25, 22, 94, 43, TEAL)
    mid(72, 43, "图 " + num, 20, WHITE, True)
    text(139, 43, title, 28, INK, True)
    text(974, 44, tag, 17, GRAY, False, "right")
    line(25, 84, 975, 84, INK, 1)
    line(25, 542, 975, 542)
    text(26, 569, note, 17, GRAY)
    return fig


def route():
    fig = page("1-1", "从修复行为到验证证据", "研究技术路线",
               "比较公开提交中的可观测差异。参考补丁和官方评测仅用于事后分析。")
    stages = [
        ("RQ1", "统一事件", "公开轨迹与工具反馈", "按调用匹配反馈", "保留原始索引与步号"),
        ("RQ2", "比较过程", "四项执行过程指标", "分系统比较成败组", "效应量与置信区间"),
        ("RQ3", "比较补丁", "最终补丁与参考修复", "按基准版本对齐", "文件集合与代码块区间"),
        ("RQ4", "检查稳健性", "同题配对与扩展样本", "改变统计与匹配条件", "文件范围和修改规模"),
        ("RQ5", "追溯验证", "局部输出与官方结果", "回查版本与断言", "局部通过的适用范围")]
    for x, label in [(147, "研究问题"), (360, "证据来源"), (590, "分析方法"), (845, "核对内容")]:
        mid(x, 114, label, 18, GRAY, True)
    for i, (rq, name, source, method, result) in enumerate(stages):
        y = 171 + 76*i
        if i % 2 == 0:
            box(25, y-33, 950, 66, MINT if i == 4 else PALE)
        if i < 4:
            line(62, y, 62, y+76, TEAL, 1)
        dot(62, y, TEAL, "s" if i == 4 else "o", 21)
        mid(62, y, rq, 15, WHITE, True)
        text(98, y, name, 20, INK, True)
        for x, s in zip((250, 480, 735), (source, method, result)):
            mid(x+110, y, s, 18)
        arrow(459, y, 484, y)
        arrow(697, y, 722, y)
    return fig


def events():
    fig = page("3-1", "两种日志如何转换为统一事件", "Django 13964",
               "原始索引从 0 开始，统一步号从 1 开始。每次调用计一步，反馈和附加错误标记不重复计步。")
    for x, agent, name, method in [(25,"sweagent","SWE-agent","按 trajectory 数组位置连接"),
                                   (516,"openhands","OpenHands","按 tool_call_id 连接")]:
        mid(x+229, 120, name, 24, TEAL, True)
        box(x, 148, 459, 111, PALE)
        mid(x+229, 174, method, 18, GRAY)
        for i, kind in enumerate(("edit", "test")):
            r, = table("audit/evidence", instance_id="django__django-13964", agent=agent, event=kind)
            a, = table(MAIN+"actions", instance_id=r["instance_id"], agent=agent, step=r["step"])
            require((a["source_index"],a["event"]) == (r["source_index"],kind), name)
            mid(x+229, 207+32*i, f"{'编辑' if not i else '测试'}     动作索引 {r['source_index']}    /    反馈索引 {r['reply_index']}", 19)
            obs = "base.py 已修改" if not i else r["observation_excerpt"]
            mid(x+229, 395+56*i, f"第 {r['step']} 步       {kind}       {obs}", 20, INK, not i)
        arrow(x+229, 265, x+229, 304)
    box(25, 310, 950, 55, TEAL)
    mid(500, 337, "按系统和任务定位事件     ·     统一步号   /   动作类别   /   对应反馈摘录", 19, WHITE, True)
    line(500, 380, 500, 477)
    line(25, 423, 975, 423)
    mid(500, 508, "同一任务的局部测试运行数不同，不能据此比较官方评测结果。", 18, GRAY)
    return fig


def locations():
    fig = page("3-2", "代码块相交时，实际修改位置可以不同", "Django 13964",
               "横轴为基准版本行号。纯插入按行间空隙定位。相同文件和相交的代码块都不能保证修改落点相同。")
    task = "django__django-13964"
    row, = table(MAIN+"alignment", instance_id=task, agent="sweagent")
    pair, = table("review/paired_changes", instance_id=task)
    require((row["file_jaccard"],row["hunk_overlap"],pair["success_strict"]) == ("1.0","1","0"), task)
    text(30, 122, "django/db/models/base.py", 21, INK, True)
    text(965, 122, "SWE-agent   /   基准版本 " + row["base_commit"][:8], 17, GRAY, False, "right")
    # Old-side ranges extracted from the archived unified diffs. See the figure index.
    left, step = 217, 75
    for i in range(10):
        x = left+i*step
        mid(x+step/2, 189, 933+i, 19, GRAY)
        line(x, 212, x, 358)
    line(left+750, 212, left+750, 358)
    for i,(label, start, length) in enumerate([("参考补丁",933,7),("SWE-agent",937,6)]):
        y = 216+i*76
        text(31,y+16,label,20,INK,True)
        text(31,y+48,f"{start}–{start+length-1} 行",16,GRAY)
        for j in range(start,start+length):
            box(left+(j-933)*step+2, y, step-4, 63, MINT if 937<=j<=939 else PALE)
    box(left+3*step+2,216,step-4,63,TEAL)
    mid(left+3.5*step,247,"替换",18,WHITE,True)
    line(left+7*step,285,left+7*step,362,RUST,2)
    dot(left+7*step,325,RUST,"D",8)
    text(left+7*step+16,325,"插入 5 行",18,RUST,True)
    mid(left+5.5*step,247,"共同区间",18,TEAL,True)
    mid(left+5.5*step,325,"937–939",18,TEAL,True)
    for i,(s,t) in enumerate([("文件 Jaccard","1 / 1 = 1"),("代码块重叠","有交集"),("实际修改位置","936 行与 939 行后")]):
        x = 185+i*315
        line(x-142,400,x+142,400)
        mid(x,431,s,18,GRAY)
        mid(x,476,t,23,TEAL if i<2 else RUST,True)
    return fig


def sample():
    fig = page("4-1", "主样本与两组扩展材料", "抽样与比较单位",
               "位置分析与版本留出有 20 道题重合。各组用途和统计单位不同，不能相加推算总任务数或成功率。")
    runs = table(MAIN+"features")
    states = {(r['instance_id'],r['agent']): r['resolved'] for r in runs}
    groups = Counter((states[t,'sweagent'],states[t,'openhands']) for t in {k[0] for k in states})
    require(len(groups)==4 and set(groups.values())=={15} and len(table(MAIN+'exclusions'))==2, 'sampling')
    mid(500,118,"主样本    ·    500 个任务编号中排除 1 个无日志任务，499 个候选按成败组合分层抽取",19,INK,True)
    for i,s in enumerate(["双方成功","仅 SWE-agent 成功","仅 OpenHands 成功","双方失败"]):
        x = 25+i*240
        box(x,150,230,79,PALE)
        mid(x+115,172,s,18)
        mid(x+115,206,"15 题",21,TEAL,True)
        line(x+115,229,x+115,247)
    line(140,247,860,247)
    arrow(500,247,500,269)
    box(25,274,950,60,TEAL)
    mid(500,304,f"60 道共同任务     /     {len(runs)} 条轨迹     /     30 道成败分歧题可配对",22,WHITE,True)
    mid(500,357,"两题标签冲突，整对排除后在原层补位。每套配置成功、失败各 30 条。",17,GRAY)
    size = table("review/robust_sizes")
    metrics, = table("evidence/replicate_metrics")
    for x, title, l1, l2 in [
        (25,"位置分析    /    非 Django", f"14 份提交  ·  184 题  ·  {len(size):,} 份补丁","逐文件匹配 122 题，联合匹配 24 题"),
        (515,"版本留出    /    SWE-agent",f"60 题中 {metrics['n']} 题有 {metrics['calls']} 次可比通过","其余 11 题不计入按题平均误判率")]:
        box(x,391,460,132,PALE)
        text(x+20,416,title,19,TEAL,True)
        text(x+20,458,l1,20,INK,True)
        text(x+20,496,l2,17,GRAY)
    return fig


def transitions():
    fig = page("5-5", "排除新增文件后，哪些题的排序改变了？", "文件 Jaccard  ·  30 题",
               "每格为任务数。行表示全部文件，列表示排除新增文件后。排序变化不代表提交或官方成败发生变化。")
    rows = table("review/paired_changes")
    counts = Counter((int(r["sign_file_jaccard"]),int(r["sign_existing"])) for r in rows)
    order = [1,0,-1]
    mat = [[counts[i,j] for j in order] for i in order]
    require(mat == [[8,6,4],[0,7,1],[0,2,2]], "check C07 transitions")
    text(36,130,"全部文件",19,GRAY,True)
    mid(452,115,"排除新增文件后",19,TEAL,True)
    line(214,134,693,134,TEAL)
    names = ["成功方较高","双方持平","失败方较高"]
    for i, name in enumerate(names):
        x, y = 292+i*160, 221+i*83
        mid(x,157,name,18,INK,True)
        text(36,y,name,19,INK,True)
        mid(750,y,sum(mat[i]),23,INK,True)
        mid(x,477,sum(row[i] for row in mat),23,TEAL,True)
        for j, val in enumerate(mat[i]):
            shade = [WHITE,"#F2F5F6","#E2ECEF","#CDDDE1","#ADCBD0","#82B0BA","#478792","#296E7C","#11515F"][val]
            box(214+j*160,y-39,156,78,shade if val else "#FAFAFA")
            mid(292+j*160,y,val,32,WHITE if val>=6 else INK,True)
    mid(750,157,"合计",18,GRAY)
    line(25,436,796,436)
    text(36,477,"合计",19,GRAY,True)
    mid(750,477,len(rows),23,INK,True)
    box(815,182,160,245,PALE)
    mid(895,217,"原有 18 题",19,INK,True)
    for i, (n, name) in enumerate(zip(mat[0], ["保持","转平","反转"])):
        mid(895,274+52*i,f"{n} 题{name}",21,TEAL if not i else INK,True)
    return fig


def forest():
    fig = page("5-6", "不同匹配条件下的参考位置覆盖率差", "非 Django 任务",
               "点为按题等权平均差，线为单项 95% 区间。各行的任务和补丁对不同，不能将行间变化解释为因果效应。")
    results = {r["sample"]:r for r in table("review/robust_match", metric="recall")}
    conditions = [("all","不限制规模"),("same_loc","总增删行数相同"),
                  ("same_budget","逐文件修改位置数相同"),("same_budget_loc","两项条件同时满足"),
                  ("same_budget_hit","逐文件匹配且两侧均命中")]
    def pos(v):
        return 425 + 8*v
    text(28,116,"补丁对筛选条件",18,GRAY,True)
    mid(290,116,"题数",18,GRAY,True)
    mid(523,116,"成功侧 − 失败侧（百分点）",18,GRAY,True)
    mid(845,116,"均值  [95% 区间]",18,GRAY,True)
    box(25,301,950,62,MINT)
    for tick in (-10,0,10,20,30):
        x = pos(tick)
        line(x,147,x,425,INK if not tick else RULE,.85 if not tick else .5,"--" if not tick else "-")
        mid(x,447,str(tick).replace("-","−"),16,GRAY)
    for i,(key,label) in enumerate(conditions):
        r = results[key]
        m, lo, hi = [float(r[k])*100 for k in ("mean","lo","hi")]
        y = 170+54*i
        color = RUST if lo<=0<=hi else TEAL
        text(28,y,label,18,INK,i==3)
        mid(290,y,r["tasks"],19,INK,True)
        line(pos(lo),y,pos(hi),y,color,1.65)
        for q in (lo,hi):
            line(pos(q),y-8,pos(q),y+8,color,1.2)
        dot(pos(m),y,color,"D" if lo<=0<=hi else "o",8)
        text(969,y,f"{m:+.2f}  [{lo:.2f}, {hi:.2f}]".replace("-","−"),18,color,i==3,"right")
    line(25,466,975,466)
    text(28,491,"联合匹配仅余 24 题，区间跨零。末行的区间衡量均值，方向检验另作多重校正。",17,INK)
    p = float(results["same_budget_hit"]["holm_all"])
    text(28,519,f"末行方向检验的校正 p = {p:.4f}。命中指至少修改一个参考位置。",17,GRAY)
    return fig


def timeline():
    fig = page("6-1","同一条测试命令，恢复用例后结果反转","Scikit-learn 13124",
               "SWE-agent 扩展样本。只列关键步，横向间距不代表耗时。快照比较仅涵盖已记录的文件差异。")
    task = "scikit-learn__scikit-learn-13124"
    snap = {int(r["step"]):r for r in table("evidence/snapshots",task=task,sample="extension")}
    pair, = table("evidence/matrix_inputs", task=task)
    a,b = snap[int(pair["pair"])],snap[int(pair["second"])]
    require((a["step"],b["step"],a["summary"],b["summary"])==("46","56","pass","fail")
            and all(a[k]==b[k] for k in ("src_id","other_id"))
            and a["test_id"]!=b["test_id"] and a["stable"]==b["stable"]=="1"
            and (a["test_equal"],b["test_equal"])==("0","1"), task)
    require([snap[n]["summary"] for n in (26,37,38)]==["fail","pass","pass"], task)
    text(27,120,"测试文件",18,GRAY,True)
    text(145,120,"sklearn/model_selection/tests/test_split.py",19,INK,True)
    line(91,215,904,215,GRAY,1.4)
    steps = [(26,"测试失败",RUST),(36,"改写用例",INK),("37、38","通过",TEAL),
             (46,"通过",TEAL),(54,"从 HEAD 恢复",INK),(56,"失败",RUST)]
    for i,(step,desc,color) in enumerate(steps):
        x = 92+162*i
        mid(x,173,f"第 {step} 步",19,INK,True)
        dot(x,215,color,{RUST:"X",TEAL:"o",INK:"s"}[color],11)
        mid(x,258,desc,20,color,True)
    line(578,277,578,295,GRAY,.7,":")
    line(902,277,902,295,GRAY,.7,":")
    line(578,295,902,295,GRAY)
    mid(740,312,"两次 pytest 命令完全相同",17,GRAY)
    for i,(n,description,detail,color) in enumerate([
            (46,"改写版通过","检查重复划分的一致性与类别分布",TEAL),
            (56,"恢复版失败","重新核对预先指定的划分索引",RUST)]):
        x = 25+482*i
        box(x,344,468,115,MINT if not i else PEACH)
        text(x+18,377,f"第 {n} 步    {description}",21,color,True)
        text(x+18,425,detail,18)
    mid(500,502,"两次运行的源码差异相同，只有第 56 步的测试目录差异与最终提交一致。",19,INK,True)
    return fig


def probe():
    fig = page("6-2","恢复零查询断言，哪份源码的结果改变？","Django 15695",
               "B 和 C 每格执行同一个用例，均未跳过。结论仅适用于本次反向迁移检查，不能据此估计总体发生率。")
    rows = table("evidence/ast_probe",task="15695")
    outcomes = {(r["version"],r["mode"]):r["status"] for r in rows}
    require(len(rows)==6 and all(r["count"]=="1" and r["skipped"]=="0" for r in rows)
            and all(v==("F" if k==("C","agent") else "P") for k,v in outcomes.items()), "probe")
    text(27,123,"检查对象",18,GRAY,True)
    text(145,123,"反向迁移时是否执行数据库查询",20,INK,True)
    line(25,157,975,157)
    text(33,191,"固定每行源码",19,GRAY,True)
    mid(392,191,"B   提交中的测试",20,INK,True)
    mid(788,191,"C   仅恢复零查询断言",20,INK,True)
    for i,(mode,name) in enumerate([("base","基准源码"),("ref","参考修复"),("agent","Agent 提交")]):
        y = 250+77*i
        text(33,y,name,20,INK,True)
        arrow(567,y,614,y)
        for x,version in [(392,"B"), (788,"C")]:
            ok = outcomes[version,mode]=="P"
            color = TEAL if ok else RUST
            box(x-164,y-33,328,66,MINT if ok else PEACH)
            dot(x-48,y,color,"o" if ok else "X",10)
            mid(x+11,y,"通过" if ok else "失败",23,color,True)
    mid(500,478,"Agent 提交实际执行 2 次查询，断言要求 0 次。",21,RUST,True)
    mid(500,516,"用例    OperationTests.test_rename_index_unnamed_index",17,GRAY)
    return fig


PLOTS = {"1-1_route":route, "3-1_events":events, "3-2_locations":locations,
         "4-1_samples":sample, "5-5_transitions":transitions, "5-6_coverage":forest,
         "6-1_timeline":timeline, "6-2_assertion":probe}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="also render inspection copies in .mpl")
    args = parser.parse_args()
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    font = next((f for f in ("Microsoft YaHei","Noto Sans CJK SC","SimHei","PingFang SC") if f in fonts),None)
    require(font, "Install Microsoft YaHei or Noto Sans CJK SC")
    plt.rcParams.update({"font.family":font,"pdf.fonttype":42,"pdf.use14corefonts":False})
    OUT.mkdir(exist_ok=True,parents=True)
    with PdfPages(OUT/"core-figures.pdf",metadata=META) as book:
        for name, plot in PLOTS.items():
            fig = plot()
            fig.canvas.draw()
            areas = []
            for artist in fig.axes[0].texts:
                if not artist.get_text():
                    continue
                area = artist.get_window_extent()
                require(area.x0>0 and area.x1<1000 and area.y0>0 and area.y1<600,
                        (name,artist.get_text(),"clipped"))
                for other, label in areas:
                    require(not area.overlaps(other), (name,artist.get_text(),label))
                areas.append((area,artist.get_text()))
            fig.savefig(OUT/(name+".png"),dpi=300)
            fig.savefig(OUT/(name+".pdf"),metadata=META)
            book.savefig(fig)
            if args.preview:
                (ROOT/".mpl").mkdir(exist_ok=True)
                fig.savefig(ROOT/".mpl"/(name+".png"),dpi=120)
            plt.close(fig)
            print(name)


if __name__ == "__main__":
    main()
