#!/usr/bin/env python3
"""物理公式手册插图生成器

用法：python3 -I tools/figs.py 6
- 所有坐标由本脚本计算，输出内联 SVG，写进 src/data/lessons/NN.json 的 figures 字段；
- 讲义文件是手写的紧凑格式，所以只做文本插入（figures 块放在最后一个键之后），其余内容一字不动；
- 用 where: formulas:N 把图放进第 N 条公式卡片；
- 配色沿用手册的「颜色 = 物理量」图例：速度红、加速度蓝、位移绿、时间橙、角度粉
  （样式类见 src/style.css 的 .fig 段；符号用 tm = 与公式同字体的斜体，下标用 sb）。
"""
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
H = 282          # 这张图的高度；两块面板各自一个 viewBox，宽度见 l06_landing_velocity


def f(v):
    s = f'{v:.1f}'
    return s[:-2] if s.endswith('.0') else s


def rad(d):
    return d * math.pi / 180


def pol(x, y, r, a):
    """屏幕坐标（y 向下）的极坐标：0° 向右，角度正值表示顺时针（向下）"""
    return x + r * math.cos(rad(a)), y + r * math.sin(rad(a))


def rich(x, y, parts, anchor='middle'):
    """一段文字。parts = [(文本, '' | 'sub' | 'sup', 样式类), …]；下标 / 上标用 dy 位移，字号走 .sb"""
    out, shift = [], 0
    for s_, kind, cls in parts:
        if kind == 'sub':
            dy, shift, extra = 4 - shift, 4, 'sb'
        elif kind == 'sup':
            dy, shift, extra = -6 - shift, -6, 'sb'
        else:
            dy, shift, extra = -shift, 0, ''
        c = ' '.join(dict.fromkeys((cls, extra)))
        attrs = (f" dy='{dy}'" if dy else '') + (f" class='{c}'" if c else '')
        out.append(f"<tspan{attrs}>{s_}</tspan>")
    return f"<text x='{f(x)}' y='{f(y)}' text-anchor='{anchor}'>" + ''.join(out) + '</text>'


def at(x, y, s_, cls='t-ink2', anchor='middle'):
    return f"<text class='{cls}' x='{f(x)}' y='{f(y)}' text-anchor='{anchor}'>{s_}</text>"


def arrow(x1, y1, x2, y2, lc, hc, s=11, w=5.2):
    """带箭头的线段：(x1, y1) 指向 (x2, y2)；线画到箭头底边，不会从箭头尖露出来"""
    L = math.hypot(x2 - x1, y2 - y1)
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    bx, by = x2 - ux * s * 0.85, y2 - uy * s * 0.85
    px, py = -uy, ux
    pts = f'{f(x2)},{f(y2)} {f(bx + px * w)},{f(by + py * w)} {f(bx - px * w)},{f(by - py * w)}'
    return f"<line class='{lc}' x1='{f(x1)}' y1='{f(y1)}' x2='{f(bx)}' y2='{f(by)}'/><polygon class='{hc}' points='{pts}'/>"


def arc(x, y, r, a, cls='f-th'):
    """以 (x, y) 为顶点，从水平向右转到角度 a（向下为正）的圆弧"""
    x2, y2 = pol(x, y, r, a)
    return f"<path class='{cls}' d='M {f(x + r)} {f(y)} A {f(r)} {f(r)} 0 0 1 {f(x2)} {f(y2)}'/>"


def right_angle(bx, by, dx, dy, s=10):
    """直角标记：顶点 (bx, by)，两条边朝 (dx, 0) 与 (0, dy) 方向"""
    return f"<path class='f-rot' d='M {f(bx + dx * s)} {f(by)} L {f(bx + dx * s)} {f(by + dy * s)} L {f(bx)} {f(by + dy * s)}'/>"


def dot(x, y, r=3.5):
    return f"<circle class='f-dot' cx='{f(x)}' cy='{f(y)}' r='{r}'/>"


def svg(w, h, body):
    """一块面板。多块面板用 panels 放在一起，窄屏时自动上下叠放（见 style.css 的 .fig-row）"""
    return f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}'>{body}</svg>"


# 常用符号（与公式同色：速度红、重力加速度蓝、时间橙）
V0 = [('v', '', 'tm t-v'), ('0', 'sub', 'sb t-v')]
VX = [('v', '', 'tm t-v'), ('x', 'sub', 'sb t-v'), (' = ', '', 't-ink')] + V0
VY = [('v', '', 'tm t-v'), ('y', 'sub', 'sb t-v'), (' = ', '', 't-ink'), ('g', '', 'tm t-a'), ('t', '', 'tm t-t')]
GT = [('g', '', 'tm t-a'), ('t', '', 'tm t-t')]


# ---------------- 第 6 课：平抛运动 ----------------

def l06_landing_velocity():
    """落地速度：左 = 轨迹 + 落地点的速度分解，右 = 抽出来的直角三角形（v 是斜边）"""
    th = math.degrees(math.atan2(73.2, 56))        # 落地偏角 ≈ 52.6°，两块面板共用
    a = 56.0                                        # 水平分速度 v₀ 的箭头长度
    b = a * math.tan(rad(th))                       # 竖直分速度 gt 的箭头长度

    # ---- 左：物理图景 ----
    ox, oy = 68.0, 64.0                             # 抛出点 O
    xt = 160.0                                      # 水平射程（作图用）
    k = math.tan(rad(th)) / (2 * xt)                # 抛物线 y = k x²，使落点处切线斜率 = tan θ（合速度沿切线）
    px, py = ox + xt, oy + k * xt * xt              # 落地点 P
    ax, ay = px + a, py                             # 水平分速度箭头的终点 A
    bx, by = px, py + b                             # 竖直分速度箭头的终点 B
    cx, cy = px + a, py + b                         # 合速度箭头的终点 C
    n = 48
    pts = [(ox + s, oy + k * s * s) for s in (xt * i / n for i in range(n + 1))]
    lx, ly = pol(px, py, 37, th / 2)                # 角标放在角的平分线上
    left = ''.join([
        at(8, 17, '落地瞬间的速度分解', 't-title', 'start'),
        # 轨迹与抛出点
        "<path class='f-traj' d='M %s'/>" % ' L '.join(f'{f(x)} {f(y)}' for x, y in pts),
        dot(ox, oy), rich(ox - 10, oy + 4.5, [('抛出点 ', '', 't-ink2'), ('O', '', 'tm t-ink2')], 'end'),
        arrow(ox, oy, ox + a, oy, 'f-v', 'f-vh'), rich(ox + a / 2, oy - 10, V0),
        # 落地点 P 的速度矩形：淡红填充的直角三角形就是公式里的那个三角形
        dot(px, py),
        f"<polygon class='f-fill' points='{f(px)},{f(py)} {f(ax)},{f(ay)} {f(cx)},{f(cy)}'/>",
        f"<line class='f-dash' x1='{f(ax)}' y1='{f(ay)}' x2='{f(cx)}' y2='{f(cy)}'/>",
        f"<line class='f-dash' x1='{f(bx)}' y1='{f(by)}' x2='{f(cx)}' y2='{f(cy)}'/>",
        arrow(px, py, ax, ay, 'f-v', 'f-vh'), arrow(px, py, bx, by, 'f-v', 'f-vh'),
        arrow(px, py, cx, cy, 'f-vb', 'f-vbh', s=12),
        arc(px, py, 24, th), at(lx, ly + 5, 'θ', 'tm t-th'),
        rich((px + ax) / 2, py - 9, VX),                            # 水平分速度：标在箭头上方
        rich(px - 8, (py + by) / 2 + 5, VY, 'end'),                 # 竖直分速度：标在箭头左侧
        at((px + cx) / 2 - 8, (py + cy) / 2 + 15, 'v', 'tm t-v'),   # 合速度：标在斜边下方
        rich(px - 10, py + 8, [('落地点 ', '', 't-ink2'), ('P', '', 'tm t-ink2')], 'end'),
    ])

    # ---- 右：速度三角形（首尾相接：v₀ 接 gt，合速度是 v）。单独一块面板，坐标系从 0 起 ----
    qx, qy = 46.0, 72.0                             # 三角形的顶点（对应落地点 P）
    la = 124.0
    lb = la * math.tan(rad(th))
    ux, uy = qx + la, qy                            # 水平直角边的终点
    tx, ty = qx + la, qy + lb                       # 竖直直角边的终点（也是斜边的终点）
    hx, hy = (qx + tx) / 2, (qy + ty) / 2           # 斜边中点
    nx, ny = -(ty - qy), tx - qx                    # 斜边的法向量（指向三角形外侧）
    L = math.hypot(nx, ny)
    gx, gy = pol(qx, qy, 44, th / 2)
    right = ''.join([
        at(18, 17, '速度三角形', 't-title', 'start'),
        f"<polygon class='f-fill' points='{f(qx)},{f(qy)} {f(ux)},{f(uy)} {f(tx)},{f(ty)}'/>",
        arrow(qx, qy, ux, uy, 'f-v', 'f-vh'),
        arrow(ux, uy, tx, ty, 'f-v', 'f-vh'),
        arrow(qx, qy, tx, ty, 'f-vb', 'f-vbh', s=12),
        right_angle(ux, uy, -1, 1),
        arc(qx, qy, 30, th), at(gx, gy + 5, 'θ', 'tm t-th'),
        at(qx - 9, qy + 5, 'P', 'tm t-ink2', 'end'),
        rich((qx + ux) / 2, qy - 10, V0),                                        # 邻边 v₀：标在边的上方
        rich(ux + 10, (uy + ty) / 2 + 5, GT, 'start'),                          # 对边 gt：标在边的右侧
        at(hx + nx / L * 17, hy + ny / L * 17 + 5, 'v', 'tm t-v'),             # 斜边 v：标在边的外侧
        at(122, 94, '邻边', 't-dim'), at(146, 124, '对边', 't-dim'), at(124, 146, '斜边', 't-dim'),
        at(140, 268, '斜边用勾股定理求，偏角用正切求', 't-dim'),
    ])
    return {'id': 'landing-velocity', 'where': 'formulas:4',
            'title': '落地速度是直角三角形的斜边：平抛过程中水平分速度一直是 v₀，竖直分速度越落越大，落地时达到 gt，两者合成就是落地速度 v；'
                     'v 与水平方向的夹角 θ 满足 tan θ = 对边 ÷ 邻边 = gt / v₀。所以 v 不是 v₀ + gt，偏角也不是速度的比值',
            'panels': [svg(290, H, left), svg(270, H, right)]}


FIGS = {
    6: [l06_landing_velocity],
}


def apply(n):
    p = ROOT / 'src' / 'data' / 'lessons' / f'{n:02d}.json'
    text = p.read_text(encoding='utf-8')
    before = json.loads(text)
    figs = [fn() for fn in FIGS[n]]
    assert len({fg['id'] for fg in figs}) == len(figs)
    # 去掉已有的 figures 块（本脚本总把它放在最后一个键，位于结尾的 } 之前）
    m = re.search(r'\n  "figures": \[\n.*?\n  \]', text, re.S)
    if m:
        text = re.sub(r',\n}\n$', '\n}\n', text[:m.start()] + text[m.end():])
    assert text.endswith('\n}\n'), '讲义文件结尾不是 "\\n}\\n"'
    block = '\n  "figures": [\n' + ',\n'.join('    ' + json.dumps(fg, ensure_ascii=False) for fg in figs) + '\n  ]'
    text = text[:-3] + ',' + block + '\n}\n'
    after = json.loads(text)
    # 除 figures / fig 以外必须与原文件完全一致
    keep = json.loads(json.dumps(before, ensure_ascii=False))
    keep.pop('figures', None)
    chk = json.loads(json.dumps(after, ensure_ascii=False))
    chk.pop('figures')
    assert chk == keep, '讲义其它内容被改动'
    assert after['figures'] == figs
    p.write_text(text, encoding='utf-8')
    print(f'第 {n} 讲：插图 {len(figs)} 张 →', ', '.join(f"{fg['id']}@{fg['where']}" for fg in figs))


if __name__ == '__main__':
    for a in sys.argv[1:]:
        apply(int(a))
