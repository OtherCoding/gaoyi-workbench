#!/usr/bin/env python3
"""讲义插图生成器（三角函数图象类）

用法：python3 -I tools/figs.py 23 24
- 所有坐标由本脚本计算，输出内联 SVG，写进 src/data/lessons/NN.json 的 figures 字段；
- 讲义的其它内容原样保留；公式卡片不再单独写 fig，统一用 where: formulas:N 放置。
"""
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PI = math.pi
W = 480          # viewBox 宽度（.fig 最大宽度 480px，1:1 显示）
LEFT = 40        # x 轴起点留白


def f(v):
    s = f'{v:.1f}'
    return s[:-2] if s.endswith('.0') else s


def tw(label):
    """估算文本宽度（px）：中日韩字符 15，其余 7.7"""
    return sum(15 if ord(c) > 0x2E80 else 7.7 for c in label)


class Panel:
    """一个坐标系：x 以弧度为单位，y 以函数值为单位"""

    def __init__(self, x0, x1, sy, oy, ytop=1.25, top=0):
        self.x0, self.x1, self.sy, self.oy, self.ytop, self.top = x0, x1, sy, oy, ytop, top
        self.sx = (W - LEFT - 50) / (x1 - x0)
        self.ox = LEFT - x0 * self.sx

    def X(self, x):
        return self.ox + x * self.sx

    def Y(self, y):
        return self.oy - y * self.sy

    def curve(self, fn, a, b, cls='fs-main', ymax=None):
        n = max(24, int((b - a) * 20))
        segs, cur = [], []
        for i in range(n + 1):
            x = a + (b - a) * i / n
            y = fn(x)
            if ymax is not None and abs(y) > ymax:
                if len(cur) > 1:
                    segs.append(cur)
                cur = []
                continue
            cur.append((self.X(x), self.Y(y)))
        if len(cur) > 1:
            segs.append(cur)
        return ''.join("<path class='%s' d='M %s'/>" % (cls, ' L '.join('%s %s' % (f(px), f(py)) for px, py in seg)) for seg in segs)

    def axes(self, bottom=6, xlab=True, olab=True, opos='bl'):
        o = []
        L, R = self.X(self.x0), W - 12
        o.append(f"<line class='fs-ax' x1='{f(L)}' y1='{f(self.oy)}' x2='{f(R)}' y2='{f(self.oy)}'/>")
        o.append(f"<polygon class='fs-arr' points='{f(R + 10)},{f(self.oy)} {f(R - 2)},{f(self.oy - 5.5)} {f(R - 2)},{f(self.oy + 5.5)}'/>")
        if xlab:
            o.append(f"<text class='t-ink2' x='{f(R)}' y='{f(self.oy + 19)}'>x</text>")
        t = self.oy - self.sy * self.ytop
        o.append(f"<line class='fs-ax' x1='{f(self.ox)}' y1='{f(self.oy + bottom)}' x2='{f(self.ox)}' y2='{f(t)}'/>")
        o.append(f"<polygon class='fs-arr' points='{f(self.ox)},{f(t - 10)} {f(self.ox - 5.5)},{f(t + 2)} {f(self.ox + 5.5)},{f(t + 2)}'/>")
        o.append(f"<text class='t-ink2' x='{f(self.ox + 8)}' y='{f(t - 1)}'>y</text>")
        if olab:
            o.append(f"<text class='t-ink2' x='{f(self.ox - 7)}' y='{f(self.oy + (17 if opos == 'bl' else -8))}' text-anchor='end'>O</text>")
        return ''.join(o)

    def xt(self, x, lab, dy=18):            # x 轴刻度（垫底色，曲线穿过也能看清）
        w = tw(lab) * 13 / 15 + 6
        return (f"<rect class='fs-mask' x='{f(self.X(x) - w / 2)}' y='{f(self.oy + dy - 12)}' width='{f(w)}' height='15'/>"
                f"<text class='t-dim' x='{f(self.X(x))}' y='{f(self.oy + dy)}' text-anchor='middle'>{lab}</text>")

    def yt(self, y, lab, dy=0):             # y 轴刻度（垫底色）
        w = tw(lab) * 13 / 15 + 4
        return (f"<rect class='fs-mask' x='{f(self.ox - 7 - w)}' y='{f(self.Y(y) + dy - 7)}' width='{f(w)}' height='15'/>"
                f"<text class='t-dim' x='{f(self.ox - 7)}' y='{f(self.Y(y) + 5 + dy)}' text-anchor='end'>{lab}</text>")

    def drop(self, x, y, cls='fs-dash'):   # 从点 (x, y) 到 x 轴的虚线（点在轴下方时给刻度文字留空）
        if y >= 0:
            return f"<line class='{cls}' x1='{f(self.X(x))}' y1='{f(self.Y(y))}' x2='{f(self.X(x))}' y2='{f(self.oy)}'/>"
        return (f"<line class='{cls}' x1='{f(self.X(x))}' y1='{f(self.Y(y))}' x2='{f(self.X(x))}' y2='{f(self.oy + 27)}'/>"
                f"<line class='{cls}' x1='{f(self.X(x))}' y1='{f(self.oy + 7)}' x2='{f(self.X(x))}' y2='{f(self.oy)}'/>")

    def vline(self, x, y1, y2, cls='fs-dash'):
        return f"<line class='{cls}' x1='{f(self.X(x))}' y1='{f(self.Y(y1))}' x2='{f(self.X(x))}' y2='{f(self.Y(y2))}'/>"

    def hline(self, x1, x2, y, cls='fs-dash'):
        return f"<line class='{cls}' x1='{f(self.X(x1))}' y1='{f(self.Y(y))}' x2='{f(self.X(x2))}' y2='{f(self.Y(y))}'/>"

    def dot(self, x, y, r=4):
        return f"<circle class='fs-dot' cx='{f(self.X(x))}' cy='{f(self.Y(y))}' r='{r}'/>"

    def txt(self, x, y, s, cls='t-main', anchor='middle', dx=0, dy=0):
        return f"<text class='{cls}' x='{f(self.X(x) + dx)}' y='{f(self.Y(y) + dy)}' text-anchor='{anchor}'>{s}</text>"


def legend(items, y0=14):
    """右上角图例：[(线型, 文字样式, 文字), …]"""
    o = []
    for i, (lc, tc, label) in enumerate(items):
        y = y0 + i * 19
        tx = W - 8 - tw(label)
        o.append(f"<text class='{tc}' x='{W - 8}' y='{y + 5}' text-anchor='end'>{label}</text>")
        o.append(f"<line class='{lc}' x1='{f(tx - 30)}' y1='{y}' x2='{f(tx - 10)}' y2='{y}'/>")
    return ''.join(o)


def harrow(px1, px2, py, lc, hc):
    """水平箭头：从 px1 指向 px2（像素坐标）"""
    if px2 < px1:
        pts = f'{f(px2)},{f(py)} {f(px2 + 11)},{f(py - 5.5)} {f(px2 + 11)},{f(py + 5.5)}'
    else:
        pts = f'{f(px2)},{f(py)} {f(px2 - 11)},{f(py - 5.5)} {f(px2 - 11)},{f(py + 5.5)}'
    return f"<line class='{lc}' x1='{f(px1)}' y1='{f(py)}' x2='{f(px2)}' y2='{f(py)}'/><polygon class='{hc}' points='{pts}'/>"


def varrow(px, py1, py2, lc, hc):
    """竖直箭头：从 py1 指向 py2（像素坐标）"""
    if py2 < py1:
        pts = f'{f(px)},{f(py2)} {f(px - 5.5)},{f(py2 + 11)} {f(px + 5.5)},{f(py2 + 11)}'
    else:
        pts = f'{f(px)},{f(py2)} {f(px - 5.5)},{f(py2 - 11)} {f(px + 5.5)},{f(py2 - 11)}'
    return f"<line class='{lc}' x1='{f(px)}' y1='{f(py1)}' x2='{f(px)}' y2='{f(py2)}'/><polygon class='{hc}' points='{pts}'/>"


def bracket(px1, px2, py, cls):
    """带端点的尺寸线"""
    return (f"<path class='{cls}' d='M {f(px1)} {f(py - 5)} V {f(py)} H {f(px2)} V {f(py - 5)}'/>")


def qarrow(x1, y1, cx, cy, x2, y2, lc, hc, s=9):
    """二次贝塞尔箭头：(x1, y1) 出发，经控制点 (cx, cy)，箭头落在 (x2, y2)（像素坐标）"""
    dx, dy = x2 - cx, y2 - cy
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    bx, by = x2 - ux * s, y2 - uy * s
    px, py = -uy, ux
    pts = f'{f(x2)},{f(y2)} {f(bx + px * s * 0.6)},{f(by + py * s * 0.6)} {f(bx - px * s * 0.6)},{f(by - py * s * 0.6)}'
    return f"<path class='{lc}' d='M {f(x1)} {f(y1)} Q {f(cx)} {f(cy)} {f(bx)} {f(by)}'/><polygon class='{hc}' points='{pts}'/>"


def darrow(px1, px2, py, lc, hc):
    """双向水平箭头（像素坐标）"""
    return (f"<line class='{lc}' x1='{f(px1)}' y1='{f(py)}' x2='{f(px2)}' y2='{f(py)}'/>"
            f"<polygon class='{hc}' points='{f(px1)},{f(py)} {f(px1 + 11)},{f(py - 5.5)} {f(px1 + 11)},{f(py + 5.5)}'/>"
            f"<polygon class='{hc}' points='{f(px2)},{f(py)} {f(px2 - 11)},{f(py - 5.5)} {f(px2 - 11)},{f(py + 5.5)}'/>")


SUBSZ = 12       # 上下标字号


def cw(s_, size):
    """估算一段文字的宽度（px）：中日韩字符按 1 个字宽，其余按 0.6"""
    return sum((size if ord(c) > 0x2E80 else 0.6 * size) for c in s_)


SIZECLS = {13: 'sz13', 17: 'sz17', 18: 'sz18', 20: 't-big'}   # 字号必须走 CSS 类：font-size 属性会被 .fig text 覆盖


def rich(x, y, parts, anchor='middle', size=None):
    """带上下标与配色的一段文字。parts = [(文本, '' | 'sub' | 'sup' | 'ssub', 颜色类, 前置间距 px), …]，后三项可省略"""
    head = f"<text x='{f(x)}' y='{f(y)}' text-anchor='{anchor}'" + (f" class='{SIZECLS[size]}'" if size else '') + '>'
    out, shift = [], 0
    for part in parts:
        s_, kind, tc, gap = (list(part) + ['', '', 0])[:4]
        if kind == 'sub':
            dy, shift, szc = 4 - shift, 4, 'sb'
        elif kind == 'sup':
            dy, shift, szc = -6 - shift, -6, 'sb'
        elif kind == 'ssub':                 # 上标里的下标（如 a 的 log_a N 次方）
            dy, shift, szc = -3 - shift, -3, 'ss'
        else:
            dy, shift, szc = -shift, 0, ''
        cls = ' '.join(c for c in (szc, tc) if c)
        attrs = (f" dy='{dy}'" if dy else '') + (f" class='{cls}'" if cls else '') + (f" dx='{f(gap)}'" if gap else '')
        out.append(f"<tspan{attrs}>{s_}</tspan>")
    return head + ''.join(out) + '</text>'


def witems(items, size=20):
    """一行 items 的估算宽度：('gap', px) 或 (文本, 类型[, 颜色类[, 前置间距]])"""
    w = 0
    for it in items:
        if it[0] == 'gap':
            w += it[1]
        else:
            w += cw(it[0], SUBSZ if it[1] else size) + (it[3] if len(it) > 3 else 0)
    return w


def seq(x, y, items, size=20):
    """从 x 起向右排一行 items：('gap', px) 或 (文本, '' | 'sub' | 'sup' | 'ssub', 颜色类)；返回 (SVG, 各文字的中心 x 列表, 行末 x)"""
    out, centers, cur = [], [], x
    for it in items:
        if it[0] == 'gap':
            cur += it[1]
            continue
        s_, kind, tc = (list(it) + ['', ''])[:3]
        w = cw(s_, SUBSZ if kind else size)
        out.append(rich(cur, y, [tuple(it[:4])], anchor='start', size=size))
        centers.append(cur + w / 2)
        cur += w
    return ''.join(out), centers, cur


def svg(h, body, w=W, y0=0):
    """y0：viewBox 的上边界（裁掉顶部的空白）"""
    return f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 {y0} {w} {h}'>{body}</svg>"


def deg(d):
    return d * PI / 180


def pol(cx, cy, r, a):
    """屏幕坐标（y 向下）的极坐标：0° 向右，角度正值表示顺时针"""
    return cx + r * math.cos(deg(a)), cy + r * math.sin(deg(a))


def arc(cx, cy, r, a1, a2, cls='fs-main'):
    """从方向 a1 到方向 a2 的圆弧（小于半圈）"""
    x1, y1 = pol(cx, cy, r, a1)
    x2, y2 = pol(cx, cy, r, a2)
    return f"<path class='{cls}' d='M {f(x1)} {f(y1)} A {f(r)} {f(r)} 0 0 {1 if a2 > a1 else 0} {f(x2)} {f(y2)}'/>"


def at(x, y, s_, cls='t-ink2', anchor='middle'):
    return f"<text class='{cls}' x='{f(x)}' y='{f(y)}' text-anchor='{anchor}'>{s_}</text>"


def right_angle(bx, by, dx, dy, s=10):
    """直角标记：顶点 (bx, by)，两条边朝 (dx, 0) 与 (0, dy) 方向"""
    return f"<path class='fs-rot' d='M {f(bx + dx * s)} {f(by)} L {f(bx + dx * s)} {f(by + dy * s)} L {f(bx)} {f(by + dy * s)}'/>"


def cross_axes(ox, oy, xl, xr, yt, yb):
    """过 (ox, oy) 的两条带箭头坐标轴"""
    return (f"<line class='fs-ax' x1='{f(xl)}' y1='{f(oy)}' x2='{f(xr - 8)}' y2='{f(oy)}'/>"
            f"<polygon class='fs-arr' points='{f(xr)},{f(oy)} {f(xr - 12)},{f(oy - 5.5)} {f(xr - 12)},{f(oy + 5.5)}'/>"
            f"<line class='fs-ax' x1='{f(ox)}' y1='{f(yb)}' x2='{f(ox)}' y2='{f(yt + 10)}'/>"
            f"<polygon class='fs-arr' points='{f(ox)},{f(yt)} {f(ox - 5.5)},{f(yt + 12)} {f(ox + 5.5)},{f(yt + 12)}'/>")


def ptitle(s, top):
    return f"<text class='t-main' x='8' y='{top + 17}'>{s}</text>"


sin, cos, tan = math.sin, math.cos, math.tan


# ---------------- 第 23 讲：图象与性质 ----------------

def l23_odd_even():
    ph, h = 164, 46
    out = []
    # 上：sin x
    p = Panel(-2.2 * PI, 2.2 * PI, h, 96, top=0)
    a = 2 * PI / 3
    out += [ptitle('y = sin x（奇函数）：关于原点对称', 0), p.axes(bottom=4, opos='ul'),
            p.hline(-a - 0.35, a + 0.35, 0) if False else f"<line class='fs-dash' x1='{f(p.X(-a - 0.35))}' y1='{f(p.Y(-sin(a) * (a + 0.35) / a))}' x2='{f(p.X(a + 0.35))}' y2='{f(p.Y(sin(a) * (a + 0.35) / a))}'/>",
            p.curve(sin, -2 * PI, 2 * PI, 'fs-main'), p.dot(a, sin(a)), p.dot(-a, -sin(a)),
            p.txt(a, sin(a), 'P', dx=8, dy=-6), p.txt(-a, -sin(a), 'P′', anchor='end', dx=-8, dy=16),
            p.xt(-2 * PI, '−2π'), p.xt(-PI, '−π'), p.xt(PI, 'π'), p.xt(2 * PI, '2π'), p.yt(1, '1'), p.yt(-1, '−1')]
    # 下：cos x
    q = Panel(-2.2 * PI, 2.2 * PI, h, 96 + ph, top=ph)
    b = PI / 3
    out += [ptitle('y = cos x（偶函数）：关于 y 轴对称', ph), q.axes(bottom=4),
            q.hline(-b, b, cos(b)), q.curve(cos, -2 * PI, 2 * PI, 'fs-alt'), q.dot(b, cos(b)), q.dot(-b, cos(b)),
            q.txt(b, cos(b), 'Q', 't-alt', dx=7, dy=-8), q.txt(-b, cos(b), 'Q′', 't-alt', anchor='end', dx=-7, dy=-8),
            q.xt(-2 * PI, '−2π'), q.xt(-PI, '−π'), q.xt(PI, 'π'), q.xt(2 * PI, '2π'), q.yt(1, '1'), q.yt(-1, '−1')]
    return {'id': 'odd-even', 'where': 'concepts',
            'title': '上：sin x 的图象关于原点对称，是奇函数，sin(−x) = −sin x；下：cos x 的图象关于 y 轴对称，是偶函数，cos(−x) = cos x',
            'svg': svg(2 * ph, ''.join(out))}


def l23_five_points():
    p = Panel(-0.4 * PI, 2.4 * PI, 60, 92, ytop=1.3)
    pts = [(0, 0, '① (0, 0)', 'end', -8, -8), (PI / 2, 1, '② (π/2, 1)', 'middle', 0, -10), (PI, 0, '③ (π, 0)', 'middle', 0, -10),
           (3 * PI / 2, -1, '④ (3π/2, −1)', 'middle', 0, 24), (2 * PI, 0, '⑤ (2π, 0)', 'end', -7, -8)]
    out = [p.axes(bottom=4), p.drop(PI / 2, 1), p.drop(3 * PI / 2, -1), p.curve(sin, 0, 2 * PI, 'fs-main')]
    for x, y, lab, anc, dx, dy in pts:
        out += [p.dot(x, y), p.txt(x, y, lab, 't-main', anc, dx, dy)]
    out += [p.txt(1.9 * PI, 1.35, 'y = sin x', 't-main'), p.xt(PI / 2, 'π/2'), p.xt(PI, 'π'), p.xt(3 * PI / 2, '3π/2'), p.xt(2 * PI, '2π'),
            p.yt(1, '1'), p.yt(-1, '−1')]
    return {'id': 'five-points', 'where': 'concepts',
            'title': '五点法：y = sin x 在 [0, 2π] 上依次经过 (0, 0)、(π/2, 1)、(π, 0)、(3π/2, −1)、(2π, 0)，函数值依次是 0、1、0、−1、0，把这五个点光滑地连起来就是一段正弦曲线',
            'svg': svg(186, ''.join(out))}


def l23_period():
    p = Panel(-0.3 * PI, 2.3 * PI, 44, 90)
    out = [legend([('fs-main', 't-main', 'y = sin x'), ('fs-alt', 't-alt', 'y = sin 2x（ω = 2）')]), p.axes(bottom=4),
           p.curve(sin, 0, 2 * PI, 'fs-main'), p.curve(lambda x: sin(2 * x), 0, 2 * PI, 'fs-alt'),
           bracket(p.X(0), p.X(PI), p.oy + 36, 'fs-alt'), bracket(p.X(0), p.X(2 * PI), p.oy + 66, 'fs-main'),
           f"<text class='t-alt' x='{f(p.X(PI / 2))}' y='{f(p.oy + 52)}' text-anchor='middle'>T = π</text>",
           f"<text class='t-main' x='{f(p.X(PI))}' y='{f(p.oy + 82)}' text-anchor='middle'>T = 2π</text>",
           p.xt(PI / 2, 'π/2'), p.xt(PI, 'π'), p.xt(3 * PI / 2, '3π/2'), p.xt(2 * PI, '2π'), p.yt(1, '1'), p.yt(-1, '−1')]
    return {'id': 'period', 'where': 'formulas:1',
            'title': '周期就是一个完整波形的长度：y = sin x 每隔 2π 重复一次，T = 2π；y = sin 2x 每隔 π 就重复一次，T = 2π/ω = π，ω 越大周期越短',
            'svg': svg(184, ''.join(out))}


def l23_sin_monotone():
    p = Panel(-1.25 * PI, 2.25 * PI, 50, 96)
    out = [legend([('fs-main', 't-main', '递增（从左下到右上）'), ('fs-alt', 't-alt', '递减（从左上到右下）')]), p.axes(bottom=4, opos='ul'),
           p.curve(sin, -PI / 2, PI / 2, 'fs-main'), p.curve(sin, 3 * PI / 2, 2 * PI, 'fs-main'),
           p.curve(sin, PI / 2, 3 * PI / 2, 'fs-alt'), p.curve(sin, -PI, -PI / 2, 'fs-alt'),
           p.drop(-PI / 2, -1), p.drop(PI / 2, 1), p.drop(3 * PI / 2, -1),
           p.dot(PI / 2, 1), p.dot(-PI / 2, -1), p.dot(3 * PI / 2, -1),
           p.txt(-0.8, 1.12, '递增', 't-main'), p.txt(PI, -1.3, '递减', 't-alt'),
           p.xt(-PI, '−π'), p.xt(-PI / 2, '−π/2'), p.xt(PI / 2, 'π/2'), p.xt(PI, 'π'), p.xt(3 * PI / 2, '3π/2'), p.xt(2 * PI, '2π'),
           p.yt(1, '1'), p.yt(-1, '−1')]
    return {'id': 'sin-monotone', 'where': 'formulas:2',
            'title': 'y = sin x 的单调性：在 [−π/2, π/2]（以及每个整体加 2kπ 的区间）上递增，在 [π/2, 3π/2] 上递减；递增与递减总在波峰（x = π/2 + 2kπ）和波谷（x = −π/2 + 2kπ）处交替',
            'svg': svg(176, ''.join(out))}


def l23_tan_branch():
    p = Panel(-1.35 * PI, 1.35 * PI, 17, 118, ytop=4.9)
    top, bot = p.Y(4.9), p.Y(-4.9)
    out = [f"<text class='t-main' x='8' y='17'>y = tan x</text>", "<text class='t-ink2' x='100' y='17'>渐近线 x = π/2 + kπ（虚线，取不到）</text>", p.axes(bottom=4, xlab=False, olab=False),
           p.vline(-PI / 2, 4.9, 6 / p.sy), p.vline(PI / 2, 4.9, 6 / p.sy),
           p.vline(-PI / 2, -28 / p.sy, -4.9), p.vline(PI / 2, -28 / p.sy, -4.9),
           p.curve(tan, -1.33 * PI, -PI / 2 - 0.03, 'fs-main', ymax=4.6), p.curve(tan, -PI / 2 + 0.03, PI / 2 - 0.03, 'fs-main', ymax=4.6),
           p.curve(tan, PI / 2 + 0.03, 1.33 * PI, 'fs-main', ymax=4.6),
           p.dot(PI / 4, 1), p.drop(PI / 4, 1), p.hline(0, PI / 4, 1),
           f"<line class='fs-dash' x1='{f(p.X(-PI / 2))}' y1='{f(bot)}' x2='{f(p.X(-PI / 2))}' y2='{f(p.oy + 96)}'/>",
           f"<line class='fs-dash' x1='{f(p.X(PI / 2))}' y1='{f(bot)}' x2='{f(p.X(PI / 2))}' y2='{f(p.oy + 96)}'/>",
           bracket(p.X(-PI / 2), p.X(PI / 2), p.oy + 96, 'fs-main'),
           f"<text class='t-main' x='{f(p.ox)}' y='{f(p.oy + 113)}' text-anchor='middle'>相邻两条渐近线之间：T = π</text>",
           p.xt(-PI, '−π'), p.xt(-PI / 2, '−π/2'), p.xt(PI / 2, 'π/2'), p.xt(PI, 'π'), p.yt(1, '1'), p.yt(-1, '−1')]
    return {'id': 'tan-branch', 'where': 'formulas:2',
            'title': 'y = tan x 的图象被直线 x = π/2 + kπ 隔成一段一段的分支：每个分支都是递增的，相邻两条渐近线之间正好一个周期 T = π，分支两端（虚线处）取不到',
            'svg': svg(240, ''.join(out))}


def l23_sin_extreme():
    p = Panel(-0.3 * PI, 2.3 * PI, 32, 104, ytop=2.25)
    out = [legend([('fs-main', 't-main', 'y = sin x'), ('fs-alt', 't-alt', 'y = −2 sin x')]), p.axes(bottom=4),
           p.hline(0, 2 * PI, 1), p.hline(0, 2 * PI, -1),
           p.curve(sin, 0, 2 * PI, 'fs-main'), p.curve(lambda x: -2 * sin(x), 0, 2 * PI, 'fs-alt'),
           p.dot(PI / 2, 1), p.dot(3 * PI / 2, -1), p.dot(3 * PI / 2, 2), p.dot(PI / 2, -2),
           p.txt(PI / 2, 1, '最大值 1', anchor='end', dx=-8, dy=-8), p.txt(3 * PI / 2, -1, '最小值 −1', anchor='end', dx=-8, dy=18),
           p.txt(3 * PI / 2, 2, '最大值 2', 't-alt', dy=-9), p.txt(PI / 2, -2, '最小值 −2', 't-alt', dy=24),
           p.xt(PI / 2, 'π/2'), p.xt(PI, 'π'), p.xt(3 * PI / 2, '3π/2'), p.xt(2 * PI, '2π'), p.yt(1, '1'), p.yt(-1, '−1'), p.yt(2, '2'), p.yt(-2, '−2')]
    return {'id': 'sin-extreme', 'where': 'formulas:3',
            'title': '最值在波峰、波谷处取到：y = sin x 在 x = π/2 取最大值 1，在 x = 3π/2 取最小值 −1；乘 −2 后图象上下翻转并拉长 2 倍，y = −2 sin x 的最大值 2 在 x = 3π/2（sin x = −1 处）取到',
            'svg': svg(200, ''.join(out))}


def l23_symmetry():
    ph, h = 166, 46
    out = []
    p = Panel(-1.2 * PI, 2.2 * PI, h, 98, top=0)
    out += [ptitle('y = sin x：对称轴 x = π/2 + kπ（过波峰、波谷）', 0), p.axes(bottom=4, opos='ul'),
            p.drop(-PI / 2, -1), p.drop(PI / 2, 1), p.drop(3 * PI / 2, -1), p.curve(sin, -1.2 * PI, 2.2 * PI, 'fs-main')]
    for x in (-PI, 0, PI, 2 * PI):
        out.append(p.dot(x, 0))
    out += [p.txt(PI, 0, '对称中心 (kπ, 0)', anchor='start', dx=7, dy=-9),
            p.xt(-PI, '−π'), p.xt(PI, 'π'), p.xt(2 * PI, '2π'), p.yt(1, '1'), p.yt(-1, '−1')]
    q = Panel(-1.2 * PI, 2.2 * PI, h, 98 + ph, top=ph)
    out += [ptitle('y = cos x：对称轴 x = kπ（过波峰、波谷）', ph), q.axes(bottom=4),
            q.drop(-PI, 1), q.drop(PI, -1), q.curve(cos, -1.2 * PI, 2.2 * PI, 'fs-alt')]
    for x in (-PI / 2, PI / 2, 3 * PI / 2):
        out.append(q.dot(x, 0))
    out += [q.txt(PI / 2, 0, '对称中心 (π/2 + kπ, 0)', 't-alt', anchor='start', dx=7, dy=-9),
            q.xt(-PI, '−π'), q.xt(-PI / 2, '−π/2'), q.xt(PI / 2, 'π/2'), q.xt(PI, 'π'), q.yt(1, '1', -12), q.yt(-1, '−1')]
    return {'id': 'symmetry', 'where': 'formulas:4',
            'title': '上：y = sin x 的对称轴是过波峰、波谷的竖直线 x = π/2 + kπ，对称中心是它与 x 轴的交点 (kπ, 0)；下：y = cos x 正相反，对称轴是 x = kπ，对称中心是 (π/2 + kπ, 0)',
            'svg': svg(2 * ph, ''.join(out))}


# ---------------- 第 24 讲：y = A sin(ωx + φ) ----------------

def l24_shift_vs_scale():
    p = Panel(-0.55 * PI, 0.75 * PI, 40, 112)
    g = lambda x: sin(2 * x + PI / 3)
    gh = lambda x: sin(2 * x + 2 * PI / 3)
    out = [legend([('fs-main', 't-main', 'y = sin 2x'), ('fs-alt', 't-alt', 'y = sin(2x + π/3)'), ('fs-ghost', 't-ink2', 'y = sin(2x + 2π/3)')]), p.axes(bottom=4),
           p.curve(gh, -PI / 2, 0.72 * PI, 'fs-ghost'), p.curve(lambda x: sin(2 * x), 0, 0.72 * PI, 'fs-main'),
           p.curve(g, -PI / 6, 0.72 * PI, 'fs-alt'),
           p.dot(0, 0), p.dot(-PI / 6, 0), p.dot(-PI / 3, 0),
           harrow(p.X(0), p.X(-PI / 6), p.oy + 40, 'fs-alt', 'fs-arr3'),
           f"<text class='t-alt' x='{f((p.X(0) + p.X(-PI / 6)) / 2)}' y='{f(p.oy + 63)}' text-anchor='middle'>左移 π/6（正确）</text>",
           harrow(p.X(0), p.X(-PI / 3), p.oy + 82, 'fs-ghost', 'fs-arr'),
           f"<text class='t-ink2' x='{f((p.X(0) + p.X(-PI / 3)) / 2)}' y='{f(p.oy + 105)}' text-anchor='middle'>左移 π/3（错误）</text>",
           p.xt(-PI / 3, '−π/3'), p.xt(-PI / 6, '−π/6'), p.xt(PI / 4, 'π/4'), p.xt(PI / 2, 'π/2'), p.yt(1, '1'), p.yt(-1, '−1')]
    return {'id': 'shift-vs-scale', 'where': 'concepts',
            'title': '先伸缩、后平移时平移量会变：y = sin 2x 左移 π/6 才得到 y = sin(2x + π/3)（因为 2x + π/3 = 2(x + π/6)）；如果左移 π/3，得到的是 sin(2x + 2π/3)，不是目标',
            'svg': svg(226, ''.join(out))}


def l24_amplitude():
    p = Panel(-0.3 * PI, 2.3 * PI, 30, 100, ytop=2.25)
    out = [legend([('fs-main', 't-main', 'y = sin x'), ('fs-alt', 't-alt', 'y = 2 sin x')]), p.axes(bottom=4),
           p.hline(0, PI / 2, 1), p.hline(0, PI / 2, 2),
           p.curve(sin, 0, 2 * PI, 'fs-main'), p.curve(lambda x: 2 * sin(x), 0, 2 * PI, 'fs-alt'),
           p.dot(PI / 2, 1), p.dot(PI / 2, 2),
           p.txt(PI / 2 + 0.12, 1.45, '纵坐标变为 2 倍', anchor='start'),
           p.xt(PI / 2, 'π/2'), p.xt(PI, 'π'), p.xt(3 * PI / 2, '3π/2'), p.xt(2 * PI, '2π'), p.yt(1, '1'), p.yt(-1, '−1'), p.yt(2, '2'), p.yt(-2, '−2')]
    return {'id': 'amplitude', 'where': 'formulas:1',
            'title': '振幅变换 A：把 y = sin x 图象上每一点的纵坐标变为 2 倍（横坐标不变），得到 y = 2 sin x；波峰从 1 升到 2，A 就是波峰的高度',
            'svg': svg(176, ''.join(out))}


def l24_period_transform():
    p = Panel(-0.3 * PI, 2.3 * PI, 36, 88, ytop=1.5)
    out = [legend([('fs-main', 't-main', 'y = sin x'), ('fs-alt', 't-alt', 'y = sin 2x')]), p.axes(bottom=4),
           p.drop(PI / 2, 1), p.drop(PI / 4, 1), p.curve(sin, 0, 2 * PI, 'fs-main'), p.curve(lambda x: sin(2 * x), 0, 2 * PI, 'fs-alt'),
           p.dot(PI / 2, 1), p.dot(PI / 4, 1),
           harrow(p.X(PI / 2), p.X(PI / 4), p.Y(1.2), 'fs-main', 'fs-arr4'),
           p.txt(PI / 2 + 0.1, 1.5, '横坐标 × 1/2', anchor='start'),
           p.xt(PI / 4, 'π/4'), p.xt(PI / 2, 'π/2'), p.xt(PI, 'π'), p.xt(3 * PI / 2, '3π/2'), p.xt(2 * PI, '2π'), p.yt(1, '1'), p.yt(-1, '−1')]
    return {'id': 'period-transform', 'where': 'formulas:2',
            'title': '周期变换 ω：把 y = sin x 图象上每一点的横坐标变为原来的 1/2（纵坐标不变），得到 y = sin 2x；第一个波峰从 x = π/2 提前到 π/4，周期变为 2π/ω = π',
            'svg': svg(150, ''.join(out))}


def l24_phase_shift():
    p = Panel(-0.75 * PI, 1.9 * PI, 36, 92, ytop=0.95)
    out = [legend([('fs-main', 't-main', 'y = sin x'), ('fs-alt', 't-alt', 'y = sin(x − π/3)')]), p.axes(bottom=4, olab=False),
           p.drop(PI / 2, 1), p.drop(5 * PI / 6, 1), p.curve(sin, -0.75 * PI, 1.9 * PI, 'fs-main'),
           p.curve(lambda x: sin(x - PI / 3), -0.5 * PI, 1.9 * PI, 'fs-alt'),
           p.dot(PI / 2, 1), p.dot(5 * PI / 6, 1),
           harrow(p.X(PI / 2), p.X(5 * PI / 6), p.Y(1.2), 'fs-alt', 'fs-arr3'),
           p.txt(PI / 2, 1.5, '右移 π/3', 't-alt', anchor='start', dx=8),
           harrow(p.X(PI / 2), p.X(PI / 6), p.Y(1.55), 'fs-dash', 'fs-arr'),
           p.txt(PI / 2, 1.9, '左移 π/3 → sin(x + π/3)', 't-ink2', anchor='end', dx=-8),
           p.xt(PI / 2, 'π/2'), p.xt(5 * PI / 6, '5π/6'), p.xt(2 * PI, '2π'),
           p.yt(1, '1'), p.yt(-1, '−1')]
    return {'id': 'phase-shift', 'where': 'formulas:3',
            'title': '相位变换 φ：y = sin(x − π/3) 是把 y = sin x 向右平移 π/3（x → x − π/3）；y = sin(x + π/3) 则是向左平移 π/3（x → x + π/3），图象形状不变',
            'svg': svg(158, ''.join(out))}


def l24_three_params():
    p = Panel(-0.25 * PI, 1.45 * PI, 32, 112, ytop=2.0)
    fn = lambda x: 2 * sin(2 * x - PI / 3)
    x0, T = PI / 6, PI
    by = p.Y(2) - 22
    out = [p.axes(bottom=4),
           p.curve(fn, -0.22 * PI, x0, 'fs-ghost'), p.curve(fn, x0 + T, 1.42 * PI, 'fs-ghost'),
           p.vline(x0, 0, 2 + 22 / p.sy), p.vline(x0 + T, 0, 2 + 22 / p.sy),
           p.drop(x0 + T / 4, 2), p.drop(x0 + T / 2, 0), p.drop(x0 + 3 * T / 4, -2),
           bracket(p.X(x0), p.X(x0 + T), by, 'fs-main'),
           f"<text class='t-main' x='{f(p.X(x0 + T / 2))}' y='{f(by - 9)}' text-anchor='middle'>周期 T = 2π/ω = π</text>",
           f"<text class='t-main' x='8' y='17'>y = 2 sin(2x − π/3)</text>",
           p.curve(fn, x0, x0 + T, 'fs-main')]
    for x, y in ((x0, 0), (x0 + T / 4, 2), (x0 + T / 2, 0), (x0 + 3 * T / 4, -2), (x0 + T, 0)):
        out.append(p.dot(x, y))
    out += [p.txt(x0, 0, '起点', anchor='end', dx=-7, dy=-9),
            p.txt(x0 + T / 4, 2, '最大值 A = 2', anchor='start', dx=8, dy=-7),
            p.txt(x0 + 3 * T / 4, -2, '最小值 −2', dy=24),
            p.xt(x0, 'π/6'), p.xt(x0 + T / 4, '5π/12'), p.xt(x0 + T / 2, '2π/3'), p.xt(x0 + 3 * T / 4, '11π/12'), p.xt(x0 + T, '7π/6'),
            p.yt(2, '2'), p.yt(-2, '−2')]
    return {'id': 'three-params', 'where': 'formulas:4',
            'title': 'y = A sin(ωx + φ) 的三个参数：A = 2 是波峰的高度（振幅），T = 2π/ω = π 是一个完整波形的长度（周期），起点 x₀ = −φ/ω = π/6 是上升段与 x 轴的交点（这里 φ = −π/3）',
            'svg': svg(204, ''.join(out))}


# ---------------- 第 21 讲：三角函数的概念 ----------------

def l21_special_triangles():
    o = []
    # 左：含 30° 角的三角尺，三边 1、√3、2
    u = 86.6
    B = (44, 182.0)
    C = (44 + u * math.sqrt(3), 182.0)
    A = (44, 182 - u)
    o += [f"<polygon class='fs-tri' points='{f(A[0])},{f(A[1])} {f(B[0])},{f(B[1])} {f(C[0])},{f(C[1])}'/>",
          f"<path class='fs-main' d='M {f(A[0])} {f(A[1])} L {f(B[0])} {f(B[1])} L {f(C[0])} {f(C[1])} Z'/>", right_angle(B[0], B[1], 1, -1),
          arc(C[0], C[1], 26, 180, 210), arc(A[0], A[1], 26, 30, 90)]
    lx, ly = pol(C[0], C[1], 48, 196)
    o += [at(lx, ly + 5, '30°', 't-main')]
    lx, ly = pol(A[0], A[1], 44, 62)
    o += [at(lx, ly + 5, '60°', 't-main'),
          at(A[0] - 10, (A[1] + B[1]) / 2 + 5, '1', anchor='end'), at((B[0] + C[0]) / 2, B[1] + 24, '√3'),
          at((A[0] + C[0]) / 2 + 16, (A[1] + C[1]) / 2 - 6, '2')]
    # 右：等腰直角三角尺，三边 1、1、√2
    B = (236, 182.0)
    C = (366, 182.0)
    A = (236, 52.0)
    o += [f"<polygon class='fs-tri' points='{f(A[0])},{f(A[1])} {f(B[0])},{f(B[1])} {f(C[0])},{f(C[1])}'/>",
          f"<path class='fs-main' d='M {f(A[0])} {f(A[1])} L {f(B[0])} {f(B[1])} L {f(C[0])} {f(C[1])} Z'/>", right_angle(B[0], B[1], 1, -1),
          arc(C[0], C[1], 26, 180, 225), arc(A[0], A[1], 26, 45, 90)]
    lx, ly = pol(C[0], C[1], 50, 202)
    o += [at(lx, ly + 5, '45°', 't-main')]
    lx, ly = pol(A[0], A[1], 48, 70)
    o += [at(lx, ly + 5, '45°', 't-main'),
          at(A[0] - 10, (A[1] + B[1]) / 2 + 5, '1', anchor='end'), at((B[0] + C[0]) / 2, B[1] + 24, '1'),
          at((A[0] + C[0]) / 2 + 14, (A[1] + C[1]) / 2 - 8, '√2')]
    return {'id': 'special-triangles', 'where': 'concepts',
            'title': '特殊值表来自两把三角尺：含 30° 角的三边比是 1 : √3 : 2，等腰直角的三边比是 1 : 1 : √2。sin 30° = 对边 ÷ 斜边 = 1/2，cos 30° = 邻边 ÷ 斜边 = √3/2，tan 30° = 对边 ÷ 邻边 = 1/√3 = √3/3，都从左图读出来；45° 的三个值从右图读',
            'svg': svg(226, ''.join(o), 400)}


def l21_right_triangle_def():
    O = (60.0, 250.0)
    u = 44
    P = (O[0] + 4 * u, O[1] - 3 * u)
    M = (P[0], O[1])
    o = [cross_axes(O[0], O[1], 24, 388, 80, 276), at(380, 272, 'x'), at(O[0] + 8, 92, 'y'),
         f"<line class='fs-dash' x1='{f(P[0])}' y1='{f(P[1])}' x2='{f(M[0])}' y2='{f(M[1])}'/>",
         f"<line class='fs-main' x1='{f(O[0])}' y1='{f(O[1])}' x2='{f(P[0])}' y2='{f(P[1])}'/>", right_angle(M[0], M[1], -1, -1),
         arc(O[0], O[1], 36, 0, -36.87), f"<circle class='fs-dot' cx='{f(P[0])}' cy='{f(P[1])}' r='4'/>"]
    lx, ly = pol(O[0], O[1], 52, -18)
    o += [at(lx, ly + 5, 'α', 't-main'),
          at((O[0] + P[0]) / 2 - 12, (O[1] + P[1]) / 2 - 10, 'r = √(x² + y²) = 5', anchor='end'),
          at((O[0] + M[0]) / 2, O[1] + 22, 'x = 4'), at(M[0] + 10, (P[1] + M[1]) / 2 + 5, 'y = 3', anchor='start'),
          at(P[0] + 10, P[1] - 10, 'P(x, y) = (4, 3)', anchor='start'), at(O[0] - 8, O[1] + 20, 'O', anchor='end'),
          at(M[0], O[1] + 22, 'M')]
    return {'id': 'right-triangle-def', 'where': 'formulas:1',
            'title': '定义就是直角三角形里的比值：角 α 终边上取一点 P(x, y)，r = √(x² + y²)。图中 P(4, 3)，r = 5，所以 sin α = y/r = 3/5，cos α = x/r = 4/5，tan α = y/x = 3/4，和初中的「对边比斜边、邻边比斜边、对边比邻边」是一回事',
            'svg': svg(212, ''.join(o), 400, 80)}


def l21_unit_circle_def():
    cx, cy, R, a = 170.0, 168.0, 100.0, 50.0
    px, py = pol(cx, cy, R, -a)
    ex, ey = pol(cx, cy, R + 16, -a)
    o = [cross_axes(cx, cy, 30, 388, 40, 292), at(380, cy + 20, 'x'), at(cx + 8, 52, 'y'),
         f"<circle class='fs-cir' cx='{f(cx)}' cy='{f(cy)}' r='{f(R)}'/>",
         f"<line class='fs-dash' x1='{f(px)}' y1='{f(py)}' x2='{f(px)}' y2='{f(cy)}'/>",
         f"<line class='fs-dash' x1='{f(px)}' y1='{f(py)}' x2='{f(cx)}' y2='{f(py)}'/>",
         f"<line class='fs-main' x1='{f(cx)}' y1='{f(cy)}' x2='{f(ex)}' y2='{f(ey)}'/>",
         f"<circle class='fs-dot' cx='{f(cx)}' cy='{f(cy)}' r='3'/><circle class='fs-dot' cx='{f(px)}' cy='{f(py)}' r='4'/>",
         arc(cx, cy, 34, 0, -a)]
    lx, ly = pol(cx, cy, 50, -a / 2)
    o += [at(lx, ly + 5, 'α', 't-main'),
          at(px + 12, py - 14, 'P(x, y)', anchor='start'), at(px + 12, py + 9, 'sin α = y', 't-main', 'start'),
          at((cx + px) / 2, cy + 21, 'cos α = x', 't-main'), at(cx - 8, cy + 20, 'O', anchor='end'),
          at(cx, cy + R + 20, '单位圆：r = 1', 't-dim')]
    return {'id': 'unit-circle-def', 'where': 'formulas:2',
            'title': '点 P 取在单位圆上时 r = 1，定义变成本质的记忆方式：sin α 就是 P 的纵坐标 y，cos α 就是 P 的横坐标 x，tan α = y/x。角 α 的终边转到哪里，P 就跟着走到哪里，三个值只由终边位置决定',
            'svg': svg(274, ''.join(o), 400, 30)}


def l21_quadrant_signs():
    o = [cross_axes(200, 150, 20, 388, 22, 262), at(380, 170, 'x'), at(208, 34, 'y'),
         at(212, 140, 'Ⅰ', 't-main', 'start'), at(188, 140, 'Ⅱ', 't-main', 'end'),
         at(188, 172, 'Ⅲ', 't-main', 'end'), at(212, 172, 'Ⅳ', 't-main', 'start')]
    for x, y1, y2, l1, l2 in ((300, 66, 88, 'x > 0，y > 0', 'sin、cos、tan 全正'), (100, 66, 88, 'x < 0，y > 0', '只有 sin 为正'),
                              (100, 222, 244, 'x < 0，y < 0', '只有 tan 为正'), (300, 222, 244, 'x > 0，y < 0', '只有 cos 为正')):
        o += [at(x, y1, l1, 't-dim'), at(x, y2, l2, 't-main')]
    o += [at(200, 286, '一全正、二正弦、三正切、四余弦', 't-main')]
    return {'id': 'quadrant-signs', 'where': 'formulas:4',
            'title': '符号看终边所在的象限：一全正、二正弦、三正切、四余弦。原因是 x、y 的正负——第一象限 x > 0、y > 0，三个比值全正；第二象限 y > 0、x < 0，只有 y/r（正弦）为正；第三象限 x < 0、y < 0，只有 y/x（正切）为正；第四象限 x > 0、y < 0，只有 x/r（余弦）为正',
            'svg': svg(290, ''.join(o), 400, 14)}


def l16_parity_monotone():
    """上：奇函数在对称区间上单调性相同；下：偶函数相反"""
    ph = 225
    out = []
    a, b = 0.6, 1.6
    p = Panel(-2.1, 2.1, 60, 120)
    g = lambda x: 0.2 * x ** 3
    out += [ptitle('奇函数：在 [a, b] 与 [−b, −a] 上单调性相同（这里都递增）', 0), p.axes(bottom=4),
            p.curve(g, -1.9, 1.9, 'fs-ghost'), p.curve(g, a, b, 'fs-main'), p.curve(g, -b, -a, 'fs-main'),
            p.txt(1.1, g(1.1) + 0.5, '递增', 't-main'), p.txt(-1.1, g(-1.1) - 0.5, '递增', 't-main'),
            p.xt(-1.1, '[−b, −a]'), p.xt(1.1, '[a, b]')]
    q = Panel(-2.1, 2.1, 60, 120 + ph, top=ph)
    h = lambda x: 0.5 * x * x
    out += [ptitle('偶函数：在 [a, b] 与 [−b, −a] 上单调性相反（左减右增）', ph), q.axes(bottom=4),
            q.curve(h, -1.9, 1.9, 'fs-ghost'), q.curve(h, a, b, 'fs-main'), q.curve(h, -b, -a, 'fs-alt'),
            q.txt(1.1, h(1.1) + 0.5, '递增', 't-main'), q.txt(-1.1, h(-1.1) + 0.5, '递减', 't-alt'),
            q.xt(-1.1, '[−b, −a]'), q.xt(1.1, '[a, b]')]
    return {'id': 'parity-monotone', 'where': 'formulas:4',
            'title': '奇函数在关于原点对称的两个区间 [a, b] 与 [−b, −a] 上单调性相同（上图两段都递增）；偶函数在这两个区间上单调性相反（下图左边递减、右边递增）。知道了一侧的单调性，另一侧可以直接推出来',
            'svg': svg(2 * ph, ''.join(out))}



# ---------------- 第 17 讲：幂函数 ----------------

def _fixed(x0_px, oy, sx, sy):
    """自定义比例的坐标系：每单位 sx / sy 像素，原点在 (x0_px, oy)"""
    p = Panel(0, 1, sy, oy)
    p.sx, p.ox = sx, x0_px
    return p


def l17_power_quadrant():
    """第一象限里五个幂函数的上下顺序"""
    p = _fixed(52, 300, 208, 104)
    p.ytop = 2.85
    o = [p.axes(bottom=4), p.vline(1, 0, 2.7), p.dot(1, 1),
         p.curve(lambda x: 1 / x, 0.38, 1.95, 'fs-rot'), p.curve(math.sqrt, 0, 1.95, 'fs-alt-d'),
         p.curve(lambda x: x, 0, 1.95, 'fs-main'), p.curve(lambda x: x * x, 0, 1.665, 'fs-alt'),
         p.curve(lambda x: x ** 3, 0, 1.405, 'fs-main-d'),
         p.xt(1, '1'), p.yt(1, '1'),
         "<text class='t-dim' x='60' y='122'>0 &lt; x &lt; 1</text>", "<text class='t-main' x='60' y='144'>指数越大越靠下</text>",
         "<text class='t-dim' x='350' y='194'>x &gt; 1</text>", "<text class='t-main' x='350' y='216'>指数越大越靠上</text>",
         "<text class='t-main-d' x='333' y='26' text-anchor='end'>y = x³</text>",
         "<text class='t-alt' x='408' y='26'>y = x²</text>",
         "<text class='t-main' x='452' y='88' text-anchor='end'>y = x</text>",
         "<text class='t-alt-d' x='456' y='178' text-anchor='end'>y = √x</text>",
         "<text class='t-ink2' x='456' y='272' text-anchor='end'>y = 1/x</text>",
         "<text class='t-ink2' x='268' y='294'>(1, 1)：五个图象的公共点</text>"]
    return {'id': 'power-quadrant', 'where': 'formulas:2',
            'title': '五个幂函数的图象都过点 (1, 1)。在 0 < x < 1 这一段，指数越大图象越靠下（从上到下：1/x、√x、x、x²、x³）；在 x > 1 这一段正好反过来，指数越大越靠上（从上到下：x³、x²、x、√x、1/x）',
            'svg': svg(318, ''.join(o))}


def l17_power_symmetry():
    """整个坐标系里的五个幂函数：看奇偶对称"""
    p = _fixed(230, 190, 62, 62)
    p.ytop = 2.95
    o = [legend([('fs-main', 't-main', 'y = x'), ('fs-alt', 't-alt', 'y = x²'), ('fs-main-d', 't-main-d', 'y = x³'),
                 ('fs-alt-d', 't-alt-d', 'y = √x'), ('fs-rot', 't-ink2', 'y = 1/x')], y0=262),
         p.axes(bottom=4),
         f"<line class='fs-dash' x1='{f(p.X(-1.2))}' y1='{f(p.Y(-1.728))}' x2='{f(p.X(1.2))}' y2='{f(p.Y(1.728))}'/>",
         p.hline(-1.2, 1.2, 1.44),
         p.curve(lambda x: 1 / x, -2.7, -0.37, 'fs-rot'), p.curve(lambda x: 1 / x, 0.37, 3.8, 'fs-rot'),
         p.curve(math.sqrt, 0, 3.8, 'fs-alt-d'), p.curve(lambda x: x * x, -1.73, 1.73, 'fs-alt'),
         p.curve(lambda x: x, -2.7, 2.95, 'fs-main'), p.curve(lambda x: x ** 3, -1.44, 1.44, 'fs-main-d'),
         p.dot(1.2, 1.728), p.dot(-1.2, -1.728), p.dot(1.2, 1.44), p.dot(-1.2, 1.44),
         f"<text class='t-main-d' x='{f(p.X(-1.2) + 8)}' y='{f(p.Y(-1.728) + 19)}'>关于原点对称</text>",
         f"<text class='t-alt' x='{f(p.X(-1.2) - 8)}' y='{f(p.Y(1.44) - 8)}' text-anchor='end'>关于 y 轴对称</text>",
         p.xt(-2, '−2'), p.xt(-1, '−1'), p.xt(1, '1'), p.xt(2, '2'), p.yt(-2, '−2'), p.yt(-1, '−1'), p.yt(1, '1'), p.yt(2, '2')]
    return {'id': 'power-symmetry', 'where': 'formulas:4',
            'title': '奇偶性看图象：y = x、y = x³、y = 1/x 的图象绕原点转 180° 后与自身重合，是奇函数；y = x² 的图象沿 y 轴翻折后重合，是偶函数；y = √x 只在 y 轴右侧有图象，定义域不关于原点对称，非奇非偶',
            'svg': svg(358, ''.join(o))}


# ---------------- 第 15 讲：函数的单调性 ----------------

def l15_monotone_def():
    """上：增函数；下：减函数。两点 x₁ < x₂，看函数值谁大"""
    ph = 206
    out = []
    base = lambda x: 0.35 * x + 0.08 * x * x + 1.1
    for top, fn, lc, tc, head, rel in ((0, base, 'fs-main', 't-main', '增函数：x₁ < x₂ 时 f(x₁) < f(x₂)，图象从左到右上升', '<'),
                                       (ph, lambda x: 2.84 - base(x), 'fs-alt', 't-alt', '减函数：x₁ < x₂ 时 f(x₁) > f(x₂)，图象从左到右下降', '>')):
        p = Panel(-2.0, 2.3, 50, 140 + top, top=top)
        x1, x2 = -1.0, 1.2
        y1, y2 = fn(x1), fn(x2)
        ax = p.ox - 62
        hc = 'fs-arr4' if rel == '<' else 'fs-arr3'
        out += [ptitle(head, top), p.axes(bottom=4), p.drop(x1, y1), p.drop(x2, y2), p.hline(0, x1, y1), p.hline(0, x2, y2),
                p.curve(fn, -1.8, 2.1, lc), p.dot(x1, y1), p.dot(x2, y2),
                p.xt(x1, 'x₁'), p.xt(x2, 'x₂'), p.yt(y1, 'f(x₁)'), p.yt(y2, 'f(x₂)'),
                harrow(p.X(x1), p.X(x2), p.oy + 40, lc, hc),
                varrow(ax, p.Y(y1), p.Y(y2), lc, hc),
                f"<text class='{tc}' x='{f((p.X(x1) + p.X(x2)) / 2)}' y='{f(p.oy + 59)}' text-anchor='middle'>x₁ &lt; x₂</text>",
                f"<text class='{tc}' x='{f(ax - 8)}' y='{f((p.Y(y1) + p.Y(y2)) / 2 + 5)}' text-anchor='end'>f(x₁) {rel} f(x₂)</text>"]
    return {'id': 'monotone-def', 'where': 'formulas:1',
            'title': '增减函数的定义看两点：在区间上任取 x₁ < x₂，图象从左到右上升，就有 f(x₁) < f(x₂)，是增函数；图象从左到右下降，就有 f(x₁) > f(x₂)，是减函数。注意 x₁、x₂ 是区间内任意取的两个点，不是特殊点',
            'svg': svg(2 * ph, ''.join(out))}


def l15_parabola_monotone():
    """二次函数以对称轴为界，左边递减、右边递增"""
    f = lambda x: 0.5 * (x + 0.6) ** 2 - 0.8
    p = Panel(-2.7, 2.0, 52, 150)
    xv = -0.6
    out = [p.axes(bottom=4), p.vline(xv, f(xv), 2.3), p.curve(f, -2.7, xv, 'fs-alt'), p.curve(f, xv, 2.0, 'fs-main'), p.dot(xv, f(xv)),
           f"<text class='t-ink2' x='{f(p.X(xv))}' y='26' text-anchor='middle'>对称轴 x = −b/(2a)</text>",
           p.txt(-2.0, 1.75, '递减', 't-alt'), p.txt(1.25, 0.55, '递增', 't-main'),
           p.txt(xv, f(xv), '顶点（最小值）', anchor='start', dx=9, dy=16),
           p.xt(-2, '−2'), p.xt(-1, '−1'), p.xt(1, '1'), p.yt(-1, '−1'), p.yt(1, '1')]
    return {'id': 'parabola-monotone', 'where': 'formulas:2',
            'title': '二次函数 y = ax² + bx + c（a > 0）以对称轴 x = −b/(2a) 为界：左边递减、右边递增，顶点是最低点；a < 0 时开口向下，结论相反',
            'svg': svg(218, ''.join(out))}


def l15_reciprocal_branches():
    """反比例函数：两支各自递减，合起来不是递减"""
    f = lambda x: 1 / x
    p = Panel(-2.6, 2.6, 52, 150)
    out = [p.axes(bottom=4), p.curve(f, -2.6, -0.62, 'fs-main', ymax=1.6), p.curve(f, 0.62, 2.6, 'fs-main', ymax=1.6),
           p.drop(-1, -1), p.drop(1, 1), p.dot(-1, -1), p.dot(1, 1),
           p.txt(-1, -1, 'A(−1, −1)', anchor='end', dx=-8, dy=20), p.txt(1, 1, 'B(1, 1)', anchor='start', dx=8, dy=-8),
           p.txt(-2.0, -0.9, '左支：递减', 't-alt', anchor='end', dx=-6, dy=4), p.txt(1.9, 0.9, '右支：递减', 't-alt', anchor='start', dx=6, dy=4),
           f"<text class='t-ink2' x='{f(p.ox + 8)}' y='{f(p.oy + 46)}'>x = 0 处无定义，图象断开</text>",
           p.xt(-1, '−1'), p.xt(1, '1'), p.yt(-1, '−1'), p.yt(1, '1')]
    return {'id': 'reciprocal-branches', 'where': 'formulas:3',
            'title': '反比例函数 y = k/x（k > 0）的两支各自递减，但不能说「在定义域上递减」：取 x₁ = −1 < x₂ = 1，f(x₁) = −1 < f(x₂) = 1，不符合减函数的定义。所以单调区间要分开写：(−∞, 0) 和 (0, +∞)',
            'svg': svg(246, ''.join(out))}


def l15_hook_function():
    """对勾函数 y = x + 1/x"""
    f = lambda x: x + 1 / x
    p = Panel(-3.4, 3.4, 38, 160)
    out = [legend([('fs-main', 't-main', '递增'), ('fs-alt', 't-alt', '递减')]), p.axes(bottom=4),
           f"<line class='fs-dash' x1='{f(p.X(-2.9))}' y1='{f(p.Y(-2.9))}' x2='{f(p.X(2.9))}' y2='{f(p.Y(2.9))}'/>",
           p.curve(f, -3.4, -1, 'fs-alt', ymax=2.9), p.curve(f, -1, -0.35, 'fs-main', ymax=2.9),
           p.curve(f, 0.35, 1, 'fs-alt', ymax=2.9), p.curve(f, 1, 3.4, 'fs-main', ymax=2.9),
           p.dot(1, 2), p.dot(-1, -2),
           p.txt(1, 2, '最低点', anchor='end', dx=-8, dy=18), p.txt(-1, -2, '最高点', anchor='start', dx=8, dy=-14),
           p.txt(2.2, 2.2, 'y = x', 't-ink2', anchor='start', dx=6, dy=16),
           p.xt(-1, '−1'), p.xt(1, '1'), p.yt(-2, '−2'), p.yt(2, '2')]
    return {'id': 'hook-function', 'where': 'formulas:4',
            'title': '对勾函数 y = x + a/x（a > 0）被 y 轴分成左右两支，越来越贴近直线 y = x。右支在 (0, √a] 上递减、在 [√a, +∞) 上递增，最低点是 (√a, 2√a)；左支是右支绕原点转 180° 得到的。图中 a = 1：最低点 (1, 2)，最小值是 2',
            'svg': svg(276, ''.join(out))}


def l15_composite_monotone():
    """同增异减：内外层单调性的四种组合"""
    cell = lambda x, y, s_, tc: f"<text class='{tc}' x='{x}' y='{y}' text-anchor='middle'>{s_}</text>"
    box = lambda x, y: f"<rect class='fs-box' x='{x}' y='{y}' width='160' height='80'/>"
    return {'id': 'composite-monotone', 'where': 'formulas:5',
            'title': '复合函数 y = f(g(x)) 的单调性——同增异减：内层 g 与外层 f 的单调性相同（同增或同减），复合后递增；相反则递减。先用内层的区间求出 u = g(x) 的范围，再按外层的单调性判断',
            'svg': svg(226, "<text class='t-dim' x='12' y='24'>y = f(g(x))</text>" + cell(230, 24, '内层 g 递增', 't-ink2') + cell(390, 24, '内层 g 递减', 't-ink2')
                          + "<text class='t-ink2' x='140' y='76' text-anchor='end'>外层 f 递增</text><text class='t-ink2' x='140' y='156' text-anchor='end'>外层 f 递减</text>"
                          + box(150, 34) + box(310, 34) + box(150, 114) + box(310, 114)
                          + cell(230, 80, '递增', 't-main t-big') + cell(390, 80, '递减', 't-alt t-big') + cell(230, 160, '递减', 't-alt t-big') + cell(390, 160, '递增', 't-main t-big')
                          + cell(240, 216, '同增异减：内外相同 → 递增；内外相反 → 递减', 't-main'))}


# ---------------- 第 16 讲：函数的奇偶性 ----------------

def l16_parity_graphs():
    """上：偶函数关于 y 轴对称；下：奇函数关于原点对称"""
    ph = 150
    out = []
    p = Panel(-1.6, 1.6, 60, 124)
    a = 1.1
    f = lambda x: 0.5 * x * x
    out += [ptitle('偶函数：f(−a) = f(a)，图象关于 y 轴对称', 0), p.axes(bottom=4), p.hline(-a, a, f(a)),
            p.curve(f, -1.6, 1.6, 'fs-main'), p.dot(a, f(a)), p.dot(-a, f(a)),
            p.txt(a, f(a), '(a, f(a))', anchor='start', dx=8, dy=20), p.txt(-a, f(a), '(−a, f(a))', anchor='end', dx=-8, dy=20),
            p.xt(-a, '−a'), p.xt(a, 'a'), p.yt(1, '1')]
    q = Panel(-1.6, 1.6, 60, 124 + ph, top=ph)
    b = 1.0
    g = lambda x: 0.2 * x ** 3
    out += [ptitle('奇函数：f(−a) = −f(a)，图象关于原点对称', ph), q.axes(bottom=4),
            f"<line class='fs-dash' x1='{f(q.X(-1.45))}' y1='{f(q.Y(g(-1.45)))}' x2='{f(q.X(1.45))}' y2='{f(q.Y(g(1.45)))}'/>",
            q.curve(g, -1.6, 1.6, 'fs-main'), q.dot(b, g(b)), q.dot(-b, -g(b)),
            q.txt(b, g(b), '(a, f(a))', anchor='start', dx=8, dy=24), q.txt(-b, -g(b), '(−a, −f(a))', anchor='end', dx=-8, dy=-20),
            q.xt(-b, '−a'), q.xt(b, 'a'), q.yt(1, '1'), q.yt(-1, '−1')]
    return {'id': 'parity-graphs', 'where': 'formulas:2',
            'title': '上：偶函数图象上，点 (a, f(a)) 与 (−a, f(a)) 关于 y 轴对称，所以 f(−a) = f(a)；下：奇函数图象上，点 (a, f(a)) 与 (−a, −f(a)) 关于原点对称，所以 f(−a) = −f(a)。反过来，图象关于 y 轴对称的函数一定是偶函数，关于原点对称的一定是奇函数',
            'svg': svg(2 * ph + 44, ''.join(out))}


# ---------------- 第 12 讲：对数（指对互化与运算性质） ----------------

def l12_log_ladder():
    """以 2 为底：真数每乘一个 2，对数每加一个 1"""
    xs = [116, 180, 244, 308, 372, 436]
    y1, y2 = 70, 136
    out = [ptitle('以 2 为底：上面每乘一个 2，下面每加一个 1', 0),
           at(8, y1 - 5, '真数 N', 't-ink2', 'start'),
           rich(8, y2 - 5, [('对数', '', 't-main'), ('2', 'sub', 't-main'), ('N', '', 't-main', 4)], anchor='start')]
    for x, n_, l_ in zip(xs, ['1', '2', '4', '8', '16', '32'], ['0', '1', '2', '3', '4', '5']):
        out += [at(x, y1, n_, 't-big'), at(x, y2, l_, 't-main t-big'), varrow(x, y1 + 12, y2 - 22, 'fs-main', 'fs-arr4')]
    for a, b in zip(xs, xs[1:]):
        out += [at((a + b) / 2, y1 - 14, '×2', 't-dim'), at((a + b) / 2, y2 + 24, '+1', 't-dim')]
    out.append(rich(240, 192, [('真数相乘 ⇔ 对数相加：4 × 8 = 16，对数 2 + 3 = 5', '', 't-dim')]))
    return {'id': 'log-ladder', 'where': 'concepts',
            'title': '以 2 为底的对数回答「2 的几次方等于真数」：上面一排真数每乘一个 2，下面一排对数每加一个 1。所以真数相乘对应对数相加，例如 4 × 8 = 16 对应 2 + 3 = 5',
            'svg': svg(206, ''.join(out))}


def l12_exp_log_convert():
    """指对互化：三个数各归各位"""
    out = [at(20, 24, '指数式', 't-ink2', 'start'), at(265, 24, '对数式', 't-ink2', 'start'),
           "<rect class='fs-box' x='20' y='34' width='195' height='74'/>", "<rect class='fs-box' x='265' y='34' width='195' height='74'/>",
           darrow(222, 258, 71, 'fs-main', 'fs-arr4')]
    left = [('a', '', ''), ('x', 'sup', 't-main'), ('gap', 16), ('=', '', ''), ('gap', 16), ('N', '', 't-alt')]
    right = [('x', '', 't-main'), ('gap', 10), ('=', '', ''), ('gap', 10), ('log', '', ''), ('a', 'sub', ''), ('gap', 7), ('N', '', 't-alt')]
    out += [seq(117.5 - witems(left) / 2, 86, left)[0], seq(362.5 - witems(right) / 2, 86, right)[0],
            rich(117.5, 126, [('a', '', 't-dim'), (' 是底数，', '', 't-dim'), ('x', '', 't-main'), (' 是指数，', '', 't-dim'), ('N', '', 't-alt'), (' 是幂', '', 't-dim')], size=13),
            rich(362.5, 126, [('x', '', 't-main'), (' 是对数，', '', 't-dim'), ('a', '', 't-dim'), (' 是底数，', '', 't-dim'), ('N', '', 't-alt'), (' 是真数', '', 't-dim')], size=13),
            rich(240, 154, [('底数 a 不动；指数 x 变成对数，跑到最前面；', '', 't-main')]),
            rich(240, 176, [('幂 N 变成真数，留在最后。', '', 't-main')]),
            "<rect class='fs-tri' x='20' y='188' width='440' height='34'/>"]
    ex = [('2', '', ''), ('3', 'sup', 't-main'), ('gap', 14), ('=', '', ''), ('gap', 14), ('8', '', 't-alt'), ('gap', 36), ('⇔', '', 't-ink2', 10), ('gap', 36),
          ('log', '', ''), ('2', 'sub', ''), ('gap', 7), ('8', '', 't-alt'), ('gap', 12), ('=', '', ''), ('gap', 12), ('3', '', 't-main')]
    out.append(seq(240 - witems(ex) / 2 - 5, 212, ex)[0])
    return {'id': 'exp-log-convert', 'where': 'formulas:1',
            'title': '指对互化时三个数各归各位：底数 a 不动；指数 x 变成对数，写到最前面；幂 N 变成真数，跟在 log 后面。下面的 2³ = 8 与 log₂ 8 = 3 是同一个关系',
            'svg': svg(232, ''.join(out))}


def l12_log_special_values():
    """三个特殊值都来自定义：真数 → 对数 → 再当指数"""
    c1, c2, c3 = 60, 235, 405
    rows = [62, 104, 146]
    out = [at(c1, 24, '真数 N', 't-ink2'), rich(c2, 24, [('对数 log', '', 't-ink2'), ('a', 'sub', 't-ink2'), ('N', '', 't-ink2', 3)]), at(c3, 24, '再当一次指数', 't-ink2'),
           "<rect class='fs-tri' x='16' y='124' width='448' height='38'/>",
           "<line class='fs-ghost' x1='16' y1='80' x2='464' y2='80'/>", "<line class='fs-ghost' x1='16' y1='122' x2='464' y2='122'/>"]
    cells = [(at(c1, rows[0], '1', 't-big'), rich(c2, rows[0], [('log', '', ''), ('a', 'sub', ''), ('1 = ', '', ''), ('0', '', 't-main')], size=20), rich(c3, rows[0], [('a', '', ''), ('0', 'sup', ''), (' = 1', '', '')], size=20)),
             (at(c1, rows[1], 'a', 't-big'), rich(c2, rows[1], [('log', '', ''), ('a', 'sub', ''), ('a = ', '', ''), ('1', '', 't-main')], size=20), rich(c3, rows[1], [('a', '', ''), ('1', 'sup', ''), (' = a', '', '')], size=20)),
             (at(c1, rows[2], 'N', 't-big'), rich(c2, rows[2], [('log', '', ''), ('a', 'sub', ''), ('N', '', '', 5)], size=20),
              rich(c3, rows[2], [('a', '', ''), ('log', 'sup', ''), ('a', 'ssub', ''), ('N', 'sup', '', 2), (' = N', '', 't-main')], size=20))]
    for i, y in enumerate(rows):
        out += list(cells[i]) + [harrow(100, 158, y - 7, 'fs-main', 'fs-arr4'), harrow(300, 344, y - 7, 'fs-main', 'fs-arr4')]
    out.append(rich(240, 184, [('真数 1 的对数是 0，真数 a 的对数是 1；先求对数再当指数，等于没动', '', 't-main')]))
    return {'id': 'log-special-values', 'where': 'formulas:2',
            'title': '三个特殊值都来自定义：真数 1 的对数是 0，真数 a 的对数是 1；一般的真数 N 先求对数、再放回指数位置，得到的还是 N，这就是对数恒等式',
            'svg': svg(198, ''.join(out))}


def l12_log_rules():
    """运算性质一览：乘变加、除变减、指数提前"""
    y1, y2, y3 = 60, 106, 152
    out = ["<line class='fs-ghost' x1='16' y1='78' x2='464' y2='78'/>", "<line class='fs-ghost' x1='16' y1='124' x2='464' y2='124'/>",
           at(20, y1, '乘变加', 't-main', 'start'), at(20, y2, '除变减', 't-main', 'start'), at(20, y3, '指数提前', 't-main', 'start')]
    lg = [('log', '', ''), ('a', 'sub', '')]
    r1 = lg + [(' (M ', '', ''), ('×', '', 't-main'), (' N) = ', '', '')] + lg + [(' M ', '', ''), ('+', '', 't-alt', 3), ('log', '', '', 3), ('a', 'sub', ''), (' N', '', '')]
    r2 = lg + [(' (M ', '', ''), ('÷', '', 't-main'), (' N) = ', '', '')] + lg + [(' M ', '', ''), ('−', '', 't-alt', 3), ('log', '', '', 3), ('a', 'sub', ''), (' N', '', '')]
    r3 = lg + [('M', '', ''), ('n', 'sup', 't-main'), ('=', '', '', 12), ('n', '', 't-alt', 12), ('log', '', '', 4), ('a', 'sub', ''), ('M', '', '', 4)]
    for items, y in ((r1, y1), (r2, y2)):
        out.append(rich(300 - witems(items, 17) / 2, y, items, anchor='start', size=17))
    s3, c3, _ = seq(300 - witems(r3, 17) / 2, y3, r3, size=17)
    out += [s3, qarrow(c3[3], y3 - 15, (c3[3] + c3[5]) / 2, y3 - 28, c3[5], y3 - 15, 'fs-alt', 'fs-arr3', s=8)]
    out.append(rich(240, 184, [('只能拆乘、除、乘方，不能拆加减：log', '', 't-dim'), ('a', 'sub', 't-dim'), (' (M + N) ≠ log', '', 't-dim'), ('a', 'sub', 't-dim'), (' M + log', '', 't-dim'), ('a', 'sub', 't-dim'), (' N', '', 't-dim')]))
    return {'id': 'log-rules', 'where': 'formulas:4',
            'title': '运算性质一览：真数相乘，对数相加；真数相除，对数相减；真数的指数提到前面变成系数。真数的加减不能拆',
            'svg': svg(198, ''.join(out))}


def l12_change_base():
    """换底公式：真数上、原底下；接龙 a → b → c"""
    out = [rich(8, 24, [('换底：真数上分子，原底下分母', '', 't-main')], anchor='start'),
           "<line class='fs-ax' x1='150' y1='63' x2='270' y2='63'/>",
           rich(210, 54, [('log', '', ''), ('c', 'sub', ''), ('b', '', 't-alt', 5)], size=18),
           rich(210, 86, [('log', '', ''), ('c', 'sub', ''), ('a', '', '', 5)], size=18),
           at(125, 68, '=', 't-big'),
           rich(284, 54, [('分子：真数 b 的对数', '', 't-dim')], anchor='start'),
           rich(284, 86, [('分母：原底 a 的对数', '', 't-dim')], anchor='start'),
           "<line class='fs-ax' x1='16' y1='106' x2='464' y2='106'/>",
           qarrow(80, 178, 240, 140, 400, 178, 'fs-alt', 'fs-arr3', s=10),
           rich(240, 150, [('以 a 为底 c 的对数', '', 't-alt')]),
           harrow(100, 218, 198, 'fs-main', 'fs-arr4'), harrow(262, 380, 198, 'fs-main', 'fs-arr4'),
           rich(159, 186, [('log', '', 't-main'), ('a', 'sub', 't-main'), ('b', '', 't-main', 3)]),
           rich(321, 186, [('log', '', 't-main'), ('b', 'sub', 't-main'), ('c', '', 't-main', 3)]),
           at(80, 204, 'a', 't-big'), at(240, 204, 'b', 't-big'), at(400, 204, 'c', 't-big'),
           rich(240, 226, [('接龙：中间的 b 既是底数又是真数，正好抵消', '', 't-dim')])]
    # 左边的原式 log_a b：底数 a 标在下方，真数 b 标在上方
    s0, c0, _ = seq(34, 68, [('log', '', ''), ('a', 'sub', ''), ('gap', 6), ('b', '', 't-alt')])
    out += [s0, rich(c0[1], 92, [('底数 a', '', 't-dim')], size=13), rich(c0[2], 42, [('真数 b', '', 't-dim')], size=13)]
    return {'id': 'change-base', 'where': 'formulas:5',
            'title': '换底公式：换成新底 c 时，真数 b 的对数放在分子，原底 a 的对数放在分母。下图是接龙：以 a 为底 b 的对数乘以以 b 为底 c 的对数，等于以 a 为底 c 的对数，中间的 b 既是底数又是真数，正好抵消',
            'svg': svg(238, ''.join(out))}


# ---------------- 第 13 讲：函数的概念和图象 ----------------

def sarrow(x1, y1, x2, y2, lc, hc, s=9):
    """直线箭头（像素坐标）"""
    return qarrow(x1, y1, (x1 + x2) / 2, (y1 + y2) / 2, x2, y2, lc, hc, s)


def numline(x1, x2, y):
    """数轴：细线，右端带箭头"""
    return (f"<line class='fs-ax' x1='{f(x1)}' y1='{f(y)}' x2='{f(x2 - 8)}' y2='{f(y)}'/>"
            f"<polygon class='fs-arr' points='{f(x2)},{f(y)} {f(x2 - 10)},{f(y - 5)} {f(x2 - 10)},{f(y + 5)}'/>")


def seg(x1, x2, y, left, right):
    """数轴上的一段粗线；left / right：'f' 实心、'h' 空心、'a' 箭头（无穷）、'' 无端点"""
    o = [f"<line class='fs-thick' x1='{f(x1 + (10 if left == 'a' else 0))}' y1='{f(y)}' x2='{f(x2 - (10 if right == 'a' else 0))}' y2='{f(y)}'/>"]
    for x, kind, sgn in ((x1, left, 1), (x2, right, -1)):
        if kind == 'f':
            o.append(f"<circle class='fs-dot-m' cx='{f(x)}' cy='{f(y)}' r='5'/>")
        elif kind == 'h':
            o.append(f"<circle class='fs-dot-h' cx='{f(x)}' cy='{f(y)}' r='5'/>")
        elif kind == 'a':
            o.append(f"<polygon class='fs-arr4' points='{f(x)},{f(y)} {f(x - sgn * 11)},{f(y - 5.5)} {f(x - sgn * 11)},{f(y + 5.5)}'/>")
    return ''.join(o)


def l13_function_machine():
    """f 是机器：x 是输入，f(x) 是输出"""
    box = lambda x, y, w, h: f"<rect class='fs-box' x='{x}' y='{y}' width='{w}' height='{h}'/>"
    out = [at(95, 26, '输入', 't-ink2'), at(390, 26, '输出', 't-ink2'),
           box(190, 34, 100, 206), at(240, 132, 'f', 't-main t-big'), rich(240, 154, [('对应关系', '', 't-dim')], size=13)]
    ins = [[('x', '', '')], [('2', '', '')], [('x + 1', '', '')]]
    outs = [[('f', '', 't-main'), ('(x)', '', '')], [('f', '', 't-main'), ('(2)', '', '')], [('f', '', 't-main'), ('(x + 1)', '', '')]]
    for yc, i_, o_ in zip((60, 123, 186), ins, outs):
        out += [box(40, yc - 20, 110, 40), rich(95, yc + 6, i_, size=18), harrow(158, 182, yc, 'fs-main', 'fs-arr4'),
                harrow(298, 322, yc, 'fs-main', 'fs-arr4'), box(330, yc - 20, 120, 40), rich(390, yc + 6, o_, size=18)]
    out.append(rich(240, 264, [('f(2) 是把 2 代入；f(x + 1) 是把 x + 1 整体代入', '', 't-dim')]))
    return {'id': 'function-machine', 'where': 'concepts',
            'title': '把对应关系 f 想成一台机器：左边放进什么，右边就得到 f 作用在它上面的结果。放进 2 得到 f(2)，放进 x + 1 得到 f(x + 1)——括号里的式子要整体代入',
            'svg': svg(278, ''.join(out))}


def l13_function_mapping():
    """任意 → 唯一：多对一可以，一对多不行"""
    out = []
    cya, ry, rx = 124, 76, 34
    for x0, head, tc, arrows, b_elems, cap in (
            (10, '✓ 是函数：多对一可以', 't-main', [(88, 88, 'fs-main'), (124, 124, 'fs-main'), (160, 124, 'fs-main')], ['2', '4', '6'], 'A 中每个 x 都有且只有一个 y 和它对应'),
            (250, '✗ 不是函数：一对多', 't-alt', [(88, 88, 'fs-alt'), (88, 124, 'fs-alt'), (124, 160, 'fs-main')], ['2', '−2', '5'], 'x = 1 对应了两个值，所以不是函数')):
        xa, xb = x0 + 50, x0 + 170
        out += [rich(x0 + 4, 24, [(head, '', tc)], anchor='start', size=13),
                f"<ellipse class='fs-cir' cx='{xa}' cy='{cya}' rx='{rx}' ry='{ry}'/>", f"<ellipse class='fs-cir' cx='{xb}' cy='{cya}' rx='{rx}' ry='{ry}'/>",
                at(xa, 40, 'A', 't-ink2'), at(xb, 40, 'B', 't-ink2')]
        for y, s_ in zip((88, 124, 160), ['1', '2', '3']):
            out.append(at(xa, y + 7, s_, 't-big'))
        for y, s_ in zip((88, 124, 160), b_elems):
            out.append(at(xb, y + 7, s_, 't-big'))
        for y1, y2, lc in arrows:
            ea = xa + rx * math.sqrt(1 - ((y1 - cya) / ry) ** 2) + 4          # 从 A 的边界出发
            eb = xb - rx * math.sqrt(1 - ((y2 - cya) / ry) ** 2) - 4          # 到 B 的边界为止
            out.append(sarrow(ea, y1, eb, y2, lc, 'fs-arr4' if lc == 'fs-main' else 'fs-arr3', s=8))
        out.append(rich(x0 + 110, 224, [(cap, '', 't-dim')]))
    return {'id': 'function-mapping', 'where': 'formulas:1',
            'title': '左：集合 A 中的每个 x 都有且只有一个 y 和它对应，是函数（几个 x 对应同一个 y 也可以，B 中可以有元素用不到）；右：x = 1 对应了两个值，是一对多，不是函数',
            'svg': svg(238, ''.join(out))}


def l13_interval_lines():
    """六种区间在数轴上的画法"""
    ax1, ax2, a, b = 150, 466, 232, 410
    rows = [('[a, b]', 'a ≤ x ≤ b', 'f', 'f', a, b), ('(a, b)', 'a < x < b', 'h', 'h', a, b),
            ('[a, b)', 'a ≤ x < b', 'f', 'h', a, b), ('(a, b]', 'a < x ≤ b', 'h', 'f', a, b),
            ('[a, +∞)', 'x ≥ a', 'f', 'a', a, ax2), ('(−∞, b)', 'x < b', 'a', 'h', ax1, b)]
    out = [rich(8, 22, [('实心点：包含端点；空心点：不包含端点；粗线：x 的范围', '', 't-main')], anchor='start')]
    for i, (iv, ineq, l, r, p, q) in enumerate(rows):
        yc = 58 + i * 44
        out += [rich(12, yc + 5, [(iv, '', 't-ink2')], anchor='start', size=18), rich(12, yc + 23, [(ineq, '', 't-dim')], anchor='start', size=13),
                numline(ax1, ax2, yc), seg(p, q, yc, l, r)]
        for x, lab in ((a, 'a'), (b, 'b')):
            if x in (p, q):
                out.append(at(x, yc + 22, lab, 't-dim'))
    return {'id': 'interval-lines', 'where': 'formulas:2',
            'title': '区间在数轴上的样子：包含端点画实心点，不包含端点画空心点，粗线表示 x 能取到的范围。无穷的一端画箭头，并且永远用小括号',
            'svg': svg(312, ''.join(out))}


def l13_domain_lines():
    """求定义域：把每个限制画在数轴上，再取交集"""
    ax1, ax2, m, n = 150, 466, 200, 330
    out = [ptitle('例：f(x) = √(x + 2) + 1/(x − 1) 的定义域', 0)]
    rows = [('被开方数 ≥ 0', 'x + 2 ≥ 0', 't-ink2', [seg(m, ax2, 60, 'f', 'a')]),
            ('分母 ≠ 0', 'x − 1 ≠ 0', 't-ink2', [seg(ax1, n, 108, '', 'h'), seg(n, ax2, 108, 'h', 'a')]),
            ('取交集', '两行都满足', 't-main', [seg(m, n, 156, 'f', 'h'), seg(n, ax2, 156, 'h', 'a')])]
    for i, (lab, sub, tc, parts) in enumerate(rows):
        yc = 60 + i * 48
        out += [rich(12, yc - 2, [(lab, '', tc)], anchor='start'), rich(12, yc + 16, [(sub, '', 't-dim')], anchor='start', size=13),
                numline(ax1, ax2, yc)] + parts + [at(m, yc + 22, '−2', 't-dim'), at(n, yc + 22, '1', 't-dim')]
    out.append(rich(240, 208, [('x ≥ −2 且 x ≠ 1，所以定义域是 [−2, 1) ∪ (1, +∞)', '', 't-main')]))
    return {'id': 'domain-lines', 'where': 'formulas:3',
            'title': '求定义域的做法：把每个限制各画在一行数轴上（根号里 ≥ 0 得 x ≥ −2，分母不为 0 得 x ≠ 1），再看哪些范围两行都满足，就是取交集',
            'svg': svg(222, ''.join(out))}


def l13_composite_order():
    """复合函数：先里后外"""
    boxw, gap = 46, 26

    def chain(y, items, lc, hc):
        widths = [boxw if k == 'box' else cw(s_, 18) for k, s_ in items]
        x = (W - sum(widths) - gap * (len(items) - 1)) / 2
        o = []
        for j, ((k, s_), w) in enumerate(zip(items, widths)):
            o.append(f"<rect class='fs-box' x='{f(x)}' y='{f(y - 20)}' width='{boxw}' height='40'/>" + at(x + w / 2, y + 7, s_, 't-main t-big')
                     if k == 'box' else rich(x + w / 2, y + 6, [(s_, '', '')], size=18))
            x += w
            if j < len(items) - 1:
                o.append(harrow(x + 4, x + gap - 4, y, lc, hc))
            x += gap
        return ''.join(o)

    out = [rich(12, 24, [('f(g(x))：先里后外——x 先进入 g，结果再进入 f', '', 't-main')], anchor='start'),
           chain(66, [('text', 'x'), ('box', 'g'), ('text', 'g(x)'), ('box', 'f'), ('text', 'f(g(x))')], 'fs-main', 'fs-arr4'),
           rich(12, 124, [('g(f(x))：先进入 f 再进入 g，顺序不同，结果不同', '', 't-alt')], anchor='start'),
           chain(166, [('text', 'x'), ('box', 'f'), ('text', 'f(x)'), ('box', 'g'), ('text', 'g(f(x))')], 'fs-alt', 'fs-arr3'),
           rich(240, 208, [('例：f(x) = √x，g(x) = x + 1，则 f(g(x)) = √(x + 1)，g(f(x)) = √x + 1', '', 't-dim')])]
    return {'id': 'composite-order', 'where': 'formulas:4',
            'title': '复合函数像流水线，按箭头顺序走：f(g(x)) 是 x 先进入 g，得到的 g(x) 再进入 f；g(f(x)) 的顺序相反，结果一般不同',
            'svg': svg(222, ''.join(out))}


def l13_graph_point():
    """图象上的点 (x, f(x))；竖着看每个 x 只有一个点"""
    p = Panel(-1.5, 3.5, 84, 224, ytop=2.15)
    fn = lambda x: abs(x - 1)
    x0 = 2.5
    out = [ptitle('y = |x − 1|：图象上每个点都是 (x, f(x))', 0), p.axes(bottom=4),
           f"<path class='fs-main' d='M {f(p.X(-1.5))} {f(p.Y(2.15))} L {f(p.X(1))} {f(p.Y(0))} L {f(p.X(3.15))} {f(p.Y(2.15))}'/>",
           f"<line class='fs-alt-d' x1='{f(p.X(0.5))}' y1='{f(p.Y(1.95))}' x2='{f(p.X(0.5))}' y2='{f(p.oy)}'/>", p.dot(0.5, fn(0.5)),
           p.txt(0.5, 1.95, '每个 x 只有一个点', anchor='start', dx=8, dy=-4, cls='t-alt'),
           p.drop(x0, fn(x0)), p.hline(0, x0, fn(x0)), p.dot(x0, fn(x0)),
           p.txt(x0, fn(x0), '(x₀, f(x₀))', anchor='end', dx=-10, dy=-8),
           p.xt(x0, 'x₀'), p.yt(fn(x0), 'f(x₀)'), p.yt(1, '1'), p.xt(1, '1')]
    return {'id': 'graph-point', 'where': 'methods:4',
            'title': '图象上横坐标为 x₀ 的点，纵坐标就是 f(x₀)：从 x₀ 竖着上去碰到图象，再横着读到 y 轴。竖着看，每个 x 只对应一个点，这正是函数「任意 → 唯一」的要求',
            'svg': svg(252, ''.join(out))}


# ---------------- 第 18 讲：指数函数 ----------------

def l18_two_shapes():
    """两类图象：a > 1 上升、0 < a < 1 下降，都过 (0, 1)"""
    p = Panel(-2.4, 2.4, 44, 250, ytop=4.8)
    o = [p.axes(bottom=4),
         p.curve(lambda x: 2 ** x, -2.4, 2.16, 'fs-main'),
         p.curve(lambda x: 0.5 ** x, -2.16, 2.4, 'fs-alt'),
         p.dot(0, 1, 4.5), p.yt(1, '1'), p.xt(-1, '−1'), p.xt(1, '1'),
         "<text class='t-main' x='398' y='48' text-anchor='end'>y = 2^x ↗</text>",
         "<text class='t-dim' x='380' y='68' text-anchor='end'>(a &gt; 1，上升)</text>",
         "<text class='t-alt' x='74' y='48'>y = (1/2)^x ↘</text>",
         "<text class='t-dim' x='92' y='68'>(0 &lt; a &lt; 1，下降)</text>",
         "<text class='t-ink2' x='243' y='200'>(0, 1)：两条曲线在这里相交</text>",
         "<text class='t-dim' x='240' y='288' text-anchor='middle'>两类图象都在 x 轴上方；x 轴是渐近线：无限贴近、永不相交</text>"]
    return {'id': 'exp-two-shapes', 'where': 'concepts:2',
            'title': '指数函数只有两类图象：a > 1（如 y = 2^x）从左到右上升，0 < a < 1（如 y = (1/2)^x）从左到右下降；两类都过定点 (0, 1)（两条曲线正是在这里相交）、整个在 x 轴上方，x 轴是渐近线',
            'svg': svg(302, ''.join(o))}


def l18_fixed_point():
    """无论底数是几，a^0 = 1，所有指数函数都过 (0, 1)"""
    p = Panel(-2.2, 2.2, 42, 252, ytop=4.95)
    o = [p.axes(bottom=4),
         p.curve(lambda x: 3 ** x, -1.42, 1.4, 'fs-main'),
         p.curve(lambda x: 2 ** x, -2.2, 2.05, 'fs-alt'),
         p.curve(lambda x: (1 / 3) ** x, -1.4, 2.2, 'fs-main-d'),
         p.dot(0, 1, 5.5), p.yt(1, '1'), p.xt(-1, '−1'), p.xt(1, '1'),
         "<text class='t-main' x='368' y='56'>y = 3^x</text>",
         "<text class='t-alt' x='412' y='96'>y = 2^x</text>",
         "<text class='t-main-d' x='118' y='56'>y = (1/3)^x</text>",
         "<text class='t-ink2' x='243' y='196'>(0, 1)</text>",
         "<text class='t-main' x='240' y='288' text-anchor='middle'>x = 0 时 a^0 = 1，与 a 是几无关 ⇒ 恒过定点 (0, 1)</text>"]
    return {'id': 'exp-fixed-point', 'where': 'formulas:2',
            'title': '无论底数是多少，x = 0 时 a^0 = 1，所以所有指数函数的图象都恒过定点 (0, 1)，与 a > 1 还是 0 < a < 1 无关；求 y = a^(g(x)) + k 型的定点，就令指数部分 g(x) = 0',
            'svg': svg(302, ''.join(o))}


def l18_base_order():
    """y 轴右侧底大图高，左侧相反"""
    p = Panel(-2.2, 2.2, 40, 250, ytop=5.6)
    o = [legend([('fs-main', 't-main', 'y = 3^x'), ('fs-alt', 't-alt', 'y = 2^x'), ('fs-main-d', 't-main-d', 'y = (1/3)^x')], y0=16),
         p.axes(bottom=4),
         p.curve(lambda x: 3 ** x, -2.2, 1.62, 'fs-main'),
         p.curve(lambda x: 2 ** x, -2.2, 2.2, 'fs-alt'),
         p.curve(lambda x: (1 / 3) ** x, -1.62, 2.2, 'fs-main-d'),
         p.vline(1, 0, 3.18), p.vline(-1, 0, 3.18),
         p.hline(0, 1, 3), p.hline(0, 1, 2), p.hline(0, 1, 1 / 3),
         p.dot(1, 3), p.dot(1, 2), p.dot(1, 1 / 3), p.dot(-1, 3), p.dot(-1, 1 / 3),
         p.xt(-1, '−1'), p.xt(1, '1'), p.yt(3, '3'), p.yt(2, '2'), p.yt(1 / 3, '1/3'),
         "<text class='t-main' x='240' y='288' text-anchor='middle'>y 轴右侧底大图高（x = 1 处 3 &gt; 2 &gt; 1/3）；y 轴左侧正好反过来</text>"]
    return {'id': 'exp-base-order', 'where': 'formulas:3',
            'title': '比大小、识图都要用「底大图高」：在 y 轴右侧（x > 0），底数越大图象越高——x = 1 处 3^1 = 3 最上、2^1 = 2 居中、(1/3)^1 = 1/3 最下；在 y 轴左侧（x < 0）正好反过来，(1/3)^(−1) = 3 升到最上、3^(−1) = 1/3 沉到最下',
            'svg': svg(302, ''.join(o))}


def l18_symmetry():
    """y = 2^x 与 y = (1/2)^x 关于 y 轴对称"""
    p = Panel(-2.4, 2.4, 46, 250, ytop=4.8)
    ox, top = f(p.X(0)), f(p.Y(4.55))
    o = [p.axes(bottom=4),
         p.curve(lambda x: 2 ** x, -2.4, 2.12, 'fs-main'),
         p.curve(lambda x: 0.5 ** x, -2.12, 2.4, 'fs-alt'),
         f"<line class='fs-axis-hl' x1='{ox}' y1='{top}' x2='{ox}' y2='{f(p.oy)}'/>",
         p.hline(-1, 1, 2), p.dot(1, 2), p.dot(-1, 2),
         p.xt(-1, '−1'), p.xt(1, '1'), p.yt(2, '2'), p.yt(1, '1'),
         "<text class='t-main' x='400' y='46' text-anchor='end'>y = 2^x</text>",
         "<text class='t-alt' x='78' y='46'>y = (1/2)^x = 2^(−x)</text>",
         "<text class='t-ink2' x='324' y='152'>(1, 2)</text>",
         "<text class='t-ink2' x='146' y='152' text-anchor='end'>(−1, 2)</text>",
         "<text class='t-main' x='240' y='288' text-anchor='middle'>把 x 换成 −x ⇒ 图象沿 y 轴翻折：(1, 2) ↔ (−1, 2)</text>"]
    return {'id': 'exp-symmetry', 'where': 'formulas:4',
            'title': 'y = 2^x 与 y = (1/2)^x 的图象关于 y 轴对称：因为 (1/2)^x = 2^(−x)，把 x 换成 −x 就是沿 y 轴翻折；图上的 (1, 2) 与 (−1, 2) 是一对对称点，纵坐标相同、横坐标相反',
            'svg': svg(302, ''.join(o))}


# ---------------- 第 19 讲：对数函数 ----------------

def _logp():
    """对数函数通用坐标系：x ∈ [−0.6, 6]，y ∈ [−1.3, 2.6]，x 轴在 y = 196（负值区截短，给下方说明留空间）"""
    return Panel(-0.6, 6.0, 62, 196, ytop=2.6)


def _lg(base_txt, tc):
    """带下标的 y = log_b x 标签（x、y 由调用处给）"""
    return lambda x, y, anchor='start': rich(x, y, [('y = log', '', tc), (base_txt, 'sub', tc), ('x', '', tc)], anchor=anchor)


def l19_two_shapes():
    """两类图象：a > 1 上升、0 < a < 1 下降，都过 (1, 0)，y 轴是渐近线"""
    p = _logp()
    o = [p.axes(bottom=4),
         p.curve(lambda x: math.log2(x), 2 ** -1.0, 6.0, 'fs-main'),
         p.curve(lambda x: math.log(x, 0.5), 2 ** -1.3, 2 ** 1.25, 'fs-alt'),
         p.dot(1, 0, 4.5), p.xt(1, '1'), p.xt(2, '2'), p.xt(4, '4'), p.yt(1, '1'),
         _lg('2', 't-main')(440, 60, 'end'),
         "<text class='t-dim' x='440' y='79' text-anchor='end'>a &gt; 1，上升</text>",
         _lg('1/2', 't-alt')(118, 44),
         "<text class='t-dim' x='118' y='63'>0 &lt; a &lt; 1，下降</text>",
         "<text class='t-ink2' x='146' y='186'>(1, 0)</text>",
         "<text class='t-dim' x='240' y='318' text-anchor='middle'>图象都在 y 轴右侧；y 轴是渐近线：无限贴近、永不相交</text>"]
    return {'id': 'log-two-shapes', 'where': 'concepts:2',
            'title': '对数函数只有两类图象：a > 1（如 y = log₂x）从左到右上升，0 < a < 1（如 y = log₁/₂x）从左到右下降；两类都过定点 (1, 0)、整个在 y 轴右侧，y 轴是渐近线',
            'svg': svg(330, ''.join(o))}


def l19_fixed_point():
    """无论底数是几，log_a 1 = 0，所有对数函数都过 (1, 0)；x > 1 时底大图低"""
    p = _logp()
    t = math.log(2, 3)
    o = [legend([('fs-main', 't-main', 'y = log₂x'), ('fs-alt', 't-alt', 'y = log₃x'), ('fs-main-d', 't-main-d', 'y = log₁/₂x')], y0=14),
         p.axes(bottom=4),
         p.curve(lambda x: math.log2(x), 2 ** -1.0, 4.6, 'fs-main'),
         p.curve(lambda x: math.log(x, 3), 3 ** -1.0, 5.4, 'fs-alt'),
         p.curve(lambda x: math.log(x, 0.5), 2 ** -0.9, 2 ** 0.9, 'fs-main-d'),
         p.vline(2, 0, 1), p.hline(1, 2, 1), p.vline(2, 0, t), p.hline(1, 2, t),
         p.dot(1, 0, 5.5), p.dot(2, 1), p.dot(2, t),
         p.xt(1, '1'), p.xt(2, '2'), p.xt(4, '4'), p.yt(1, '1'), p.yt(t, '0.63'),
         "<text class='t-ink2' x='146' y='186'>(1, 0)</text>",
         "<text class='t-dim' x='240' y='318' text-anchor='middle'>log_a 1 = 0 ⇒ 恒过 (1, 0)；x &gt; 1 时底大图低：log₂2 = 1 在上、log₃2 ≈ 0.63 在下</text>"]
    return {'id': 'log-fixed-point', 'where': 'formulas:3',
            'title': '无论底数是多少，真数为 1 时 log_a 1 = 0，所以所有对数函数的图象都恒过定点 (1, 0)；求 y = log_a g(x) + k 型的定点，就令真数部分 g(x) = 1。x > 1 时「底大图低」：底数越大图象越靠下（x = 2 处 log₂2 = 1 在上、log₃2 ≈ 0.63 在下）',
            'svg': svg(330, ''.join(o))}


def l19_inverse():
    """y = 2^x 与 y = log₂x 关于直线 y = x 对称（x、y 等比例）"""
    s, ox, oy = 44, 170, 215
    def X(x): return ox + x * s
    def Y(y): return oy - y * s
    def curve(fn, a, b, cls, ymax):
        n, segs, cur = 160, [], []
        for i in range(n + 1):
            x = a + (b - a) * i / n
            y = fn(x)
            if abs(y) > ymax:
                if len(cur) > 1: segs.append(cur)
                cur = []; continue
            cur.append((X(x), Y(y)))
        if len(cur) > 1: segs.append(cur)
        return ''.join("<path class='%s' d='M %s'/>" % (cls, ' L '.join('%s %s' % (f(px), f(py)) for px, py in seg)) for seg in segs)
    ax = (f"<line class='fs-ax' x1='60' y1='{f(oy)}' x2='455' y2='{f(oy)}'/>"
          f"<polygon class='fs-arr' points='465,{f(oy)} 453,{f(oy - 5.5)} 453,{f(oy + 5.5)}'/>"
          f"<text class='t-ink2' x='455' y='{f(oy + 19)}'>x</text>"
          f"<line class='fs-ax' x1='{f(ox)}' y1='{f(oy + 4)}' x2='{f(ox)}' y2='22'/>"
          f"<polygon class='fs-arr' points='{f(ox)},12 {f(ox - 5.5)},24 {f(ox + 5.5)},24'/>"
          f"<text class='t-ink2' x='{f(ox + 8)}' y='22'>y</text>"
          f"<text class='t-ink2' x='{f(ox - 7)}' y='{f(oy + 17)}' text-anchor='end'>O</text>")
    ticks = ''.join(
        f"<rect class='fs-mask' x='{f(X(t) - 8)}' y='{f(oy + 6)}' width='16' height='15'/>"
        f"<text class='t-dim' x='{f(X(t))}' y='{f(oy + 18)}' text-anchor='middle'>{lab}</text>"
        f"<rect class='fs-mask' x='{f(ox - 26)}' y='{f(Y(t) - 7)}' width='19' height='15'/>"
        f"<text class='t-dim' x='{f(ox - 8)}' y='{f(Y(t) + 5)}' text-anchor='end'>{lab}</text>"
        for t, lab in ((1, '1'), (2, '2')))
    o = [ax, ticks,
         f"<line class='fs-dash' x1='{f(ox - 2.6 * s)}' y1='{f(oy + 2.6 * s)}' x2='{f(ox + 4.3 * s)}' y2='{f(oy - 4.3 * s)}'/>",
         "<text class='t-ink2' x='372' y='40'>y = x</text>",
         curve(lambda x: 2 ** x, -2.6, 2.0, 'fs-main', 4.0),
         curve(math.log2, 0.2, 4.4, 'fs-alt', 3.4),
         f"<circle class='fs-dot' cx='{f(X(2))}' cy='{f(Y(4))}' r='4'/>",
         f"<circle class='fs-dot' cx='{f(X(4))}' cy='{f(Y(2))}' r='4'/>",
         f"<text class='t-main' x='{f(X(2) + 10)}' y='{f(Y(4) + 4)}'>(2, 4)</text>",
         f"<text class='t-alt' x='{f(X(4) + 10)}' y='{f(Y(2) - 12)}'>(4, 2)</text>",
         rich(96, 44, [('y = 2', '', 't-main'), ('x', 'sup', 't-main')], anchor='end'),
         rich(446, 196, [('y = log', '', 't-alt'), ('2', 'sub', 't-alt'), ('x', '', 't-alt')], anchor='end'),
         "<text class='t-main' x='240' y='318' text-anchor='middle'>互为反函数：点 (m, n) ↔ (n, m)，图象关于直线 y = x 对称</text>"]
    return {'id': 'log-inverse', 'where': 'formulas:6',
            'title': 'y = 2ˣ 与 y = log₂x 互为反函数：y = 2ˣ 上的点 (2, 4) 对应 y = log₂x 上的 (4, 2)（因为 log₂4 = 2），每一对点都关于直线 y = x 对称，所以两条图象整体关于 y = x 对称；升降趋势相同，定义域与值域正好对调',
            'svg': svg(330, ''.join(o))}


def l19_reciprocal_base():
    """y = log₂x 与 y = log₁/₂x 关于 x 轴对称"""
    p = _logp()
    o = [p.axes(bottom=4),
         p.curve(lambda x: math.log2(x), 2 ** -1.0, 6.0, 'fs-main'),
         p.curve(lambda x: math.log(x, 0.5), 2 ** -1.3, 2 ** 1.25, 'fs-alt'),
         f"<line class='fs-axis-hl' x1='{f(p.X(0) + 6)}' y1='{f(p.Y(0))}' x2='{f(p.X(6))}' y2='{f(p.Y(0))}'/>",
         p.vline(2, -1, 1), p.dot(2, 1), p.dot(2, -1),
         p.xt(1, '1'), p.xt(2, '2'), p.xt(4, '4'), p.yt(1, '1'), p.yt(-1, '−1'),
         _lg('2', 't-main')(440, 60, 'end'),
         _lg('1/2', 't-alt')(440, 82, 'end'),
         "<text class='t-ink2' x='188' y='118' text-anchor='end'>(2, 1)</text>",
         "<text class='t-ink2' x='210' y='272'>(2, −1)</text>",
         "<text class='t-main' x='240' y='318' text-anchor='middle'>log₁/₂x = −log₂x ⇒ 图象关于 x 轴对称：(2, 1) ↔ (2, −1)</text>"]
    return {'id': 'log-reciprocal-base', 'where': 'formulas:4',
            'title': '底数互为倒数时，log₁/₂x = −log₂x，所以 y = log₂x 与 y = log₁/₂x 的图象关于 x 轴对称：同一个 x = 2 处，一个取 1、一个取 −1。指数函数 y = 2ˣ 与 y = (1/2)ˣ 是关于 y 轴对称，两者别混',
            'svg': svg(330, ''.join(o))}


FIGS = {
    19: [l19_two_shapes, l19_fixed_point, l19_inverse, l19_reciprocal_base],
    18: [l18_two_shapes, l18_fixed_point, l18_base_order, l18_symmetry],
    13: [l13_function_machine, l13_function_mapping, l13_interval_lines, l13_domain_lines, l13_composite_order, l13_graph_point],
    12: [l12_log_ladder, l12_exp_log_convert, l12_log_special_values, l12_log_rules, l12_change_base],
    15: [l15_monotone_def, l15_parabola_monotone, l15_reciprocal_branches, l15_hook_function, l15_composite_monotone],
    16: [l16_parity_graphs, l16_parity_monotone],
    17: [l17_power_quadrant, l17_power_symmetry],
    21: [l21_special_triangles, l21_right_triangle_def, l21_unit_circle_def, l21_quadrant_signs],
    23: [l23_odd_even, l23_five_points, l23_period, l23_sin_monotone, l23_tan_branch, l23_sin_extreme, l23_symmetry],
    24: [l24_shift_vs_scale, l24_amplitude, l24_period_transform, l24_phase_shift, l24_three_params],
}


def apply(n):
    p = ROOT / 'src' / 'data' / 'lessons' / f'{n}.json'
    data = json.loads(p.read_text(encoding='utf-8'))
    keep = json.loads(json.dumps(data, ensure_ascii=False))
    figs = [fn() for fn in FIGS[n]]
    assert len({fg['id'] for fg in figs}) == len(figs)
    for fml in data['formulas']:
        fml.pop('fig', None)
    data['figures'] = figs
    text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    assert json.loads(text) == data
    # 除 figures / fig 以外必须与原文件完全一致
    keep.pop('figures', None)
    for fml in keep['formulas']:
        fml.pop('fig', None)
    chk = json.loads(json.dumps(data, ensure_ascii=False))
    chk.pop('figures')
    assert chk == keep, '讲义其它内容被改动'
    p.write_text(text, encoding='utf-8')
    print(f'第 {n} 讲：插图 {len(figs)} 张 →', ', '.join(f"{fg['id']}@{fg['where']}" for fg in figs))


if __name__ == '__main__':
    for a in sys.argv[1:]:
        apply(int(a))
