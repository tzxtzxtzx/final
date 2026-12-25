"""Render the two exploratory comparisons as editable vector graphics."""
from sources import HERE, read

NAVY, GREY, GREEN, RED = '#152e45', '#4d6577', '#007765', '#b64a29'


def main():
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="680" viewBox="0 0 1140 680">',
           '<rect width="1140" height="680" fill="#f6f8fa"/>',
           '<g font-family="Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif">']

    def label(x, y, s, size=17, color=NAVY, weight=400, anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{s}</text>')

    def box(x, y, w, h, color):
        svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" rx="3"/>')

    label(40, 58, '同一处改动，能说明多少问题？', 32, weight=700)
    label(40, 94, 'SWE-bench Verified   /   8 份公开提交   /   两组分析使用不同的任务范围', 18, GREY)
    for x in [32, 581]:
        box(x, 126, 527, 488, 'white')
    label(57, 172, 'A    参考位置的容差', 23, weight=700)
    label(57, 205, '245 道成败有分歧的题  ·  单位为补丁数', 16, GREY)
    label(57, 250, '容差', 16, GREY)
    label(168, 250, '成功却零命中', 16, GREEN, 700)
    label(378, 250, '失败却全命中', 16, RED, 700)
    radii = read(HERE / 'radii.csv')[:6]
    for j, r in enumerate(radii):
        y = 294 + j*45
        n, m = int(r['zero_success']), int(r['full_failure'])
        label(57, y, ['精确', '半行', '1 行', '3 行', '5 行', '10 行'][j])
        for x, v, c in [(168, n, GREEN), (378, m, RED)]:
            box(x, y-13, v*.40, 14, c)
            label(x+v*.40+8, y, v, 16, c, 700)
    label(57, 576, '两列分别以 1,377 份成功、583 份失败为分母。', 16, GREY)
    label(606, 172, 'B    没有参考答案时选哪份补丁', 23, weight=700)
    label(606, 205, '359 道八方齐全的题  ·  并列时取均匀抽取期望', 16, GREY)
    table = {r['comparator']: float(r['baseline']) for r in read(HERE / 'selection.csv')
             if r['panel'] == 'all' and r['sample'] == 'complete'}
    control = read(HERE / 'placebo.csv')[0]
    data = [('等概率抽取', table['uniform']), ('文件共识', table['file']),
            ('仓库内打乱选择', float(control['expected'])), ('位置共识', float(control['observed'])),
            ('按其他仓库成绩选', table['other_repos']), ('事后可达上限', table['oracle'])]
    for i, (name, v) in enumerate(data):
        y = 274 + i*48
        c = GREEN if i == 3 else GREY
        label(606, y, name, 17, c, 700 if i == 3 else 400)
        box(772, y-14, 226, 15, '#edf2f5')
        box(772, y-14, 226*v, 15, c)
        label(1081, y, f'{v:.1%}', 17, c, 700, 'end')
    label(606, 576, '灰色底条为 0 到 100%。打乱时保留各提交的选择频率。', 15, GREY)
    label(40, 652, 'A 读取参考补丁逐位置核对。B 的位置共识只比较候选，按其与其余候选的平均位置 Jaccard 排序。', 16, GREY)
    svg.extend(['</g>', '</svg>'])
    (HERE / 'findings.svg').write_text('\n'.join(svg)+'\n', encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
