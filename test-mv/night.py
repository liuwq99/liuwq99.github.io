# -*- coding: utf-8 -*-
"""夜景素材：夜空的画法、阳台外的全景背景、烟 / 打火机 / 烟头这些道具。

颜色都直接写成夜里的样子，不靠引擎的压暗，只用光源的光晕提亮。
这个文件被 import 的时候就把道具登记进 assets，作品里按名字用。"""

import math

from assets import _P, _S, _hash, _rgba, rgb

# ---------- 颜色 ----------
INK = "#07091a"          # 近黑的夜蓝
CONCRETE, CONCRETE_HI, CONCRETE_LO = "#262c5c", "#3a4488", "#141838"
METAL, METAL_HI = "#4d589a", "#808cc8"
WARM = "#f3c566"         # 亮着的窗
EMBER, EMBER_HI = "#ff8a2a", "#ffd36a"
PAPER, FILTER, CHAR = "#e6e2ea", "#d9a85e", "#3a3a48"

RAMP = ["#04061a", "#090d2a", "#101740", "#182255", "#223070", "#2e3d8c", "#3f4ea8", "#5665c0"]  # 夜空，由深到浅
GROUND = ["#06081a", "#0a0e2c", "#101640", "#182050"]  # 楼下街道的地面，由深到浅
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))

MOON = (54, 92, 17)      # 月亮：圆心 x、y 和半径
WIN = dict(x0=18, y0=130, dx=24, dy=20, w=14, h=12)   # 对面楼窗户的网格
LIT = {(0, 1): "warm", (2, 3): "warm", (4, 0): "warm", (1, 5): "warm", (3, 2): "tv"}  # 亮着的几扇：(列, 行) → 种类
STARS = [(4 + _hash(i, 1) * 208, 44 + _hash(i, 2) * 150) for i in range(28)]  # 星星的位置


def mix(c1, c2, u):
    a, b = rgb(c1), rgb(c2)
    return tuple(round(x + (y - x) * u) for x, y in zip(a, b))


def _ramp(v, ramp, x, y):
    """把 0~1 的亮度换成色阶里的一个颜色；相邻两阶之间用 4x4 抖动过渡。"""
    p = max(0.0, min(1.0, v)) * (len(ramp) - 1)
    i = int(p)
    if i >= len(ramp) - 1:
        return rgb(ramp[-1])
    return rgb(ramp[i + 1] if p - i > (BAYER[y % 4][x % 4] + 0.5) / 16 else ramp[i])


def _shade_rows(d, w, y0, y1, ramp, field):
    """逐行铺一层抖动渐变。field(x, y) → 0~1 的亮度。同一颜色连成一段画，快一些。"""
    for y in range(y0, y1):
        run_x, run_c = 0, None
        for x in range(w):
            c = _ramp(field(x, y), ramp, x, y)
            if c != run_c:
                if run_c is not None:
                    d.line([(run_x, y), (x - 1, y)], fill=run_c)
                run_x, run_c = x, c
        d.line([(run_x, y), (w - 1, y)], fill=run_c)


def win_xy(c, r):
    """对面楼第 c 列第 r 行那扇窗的中心。"""
    return WIN["x0"] + c * WIN["dx"] + WIN["w"] / 2, WIN["y0"] + r * WIN["dy"] + WIN["h"] / 2


# ---------- 全景背景 ----------
def _view(d, f, p):
    """从阳台里往外看：夜空、月亮、远处的城市、对面楼、护栏和地面。216x384。"""
    w, h = 216, 384
    mx, my, mr = MOON
    _shade_rows(d, w, 0, 300, RAMP, lambda x, y: 0.46 * (min(y, 290) / 290) ** 1.7
                + (0.3 * (1 - (math.hypot(x - mx, y - my) - mr) / 34) ** 2
                   if mr < math.hypot(x - mx, y - my) < mr + 34 else 0))
    d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=_rgba("#f4ecd2"))
    for cx, cy, cr in ((mx - 5, my - 4, 3), (mx + 7, my + 5, 2), (mx - 9, my + 6, 2), (mx + 4, my - 9, 2)):
        d.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=_rgba("#dccfae"))
    for i, (x, y) in enumerate(STARS):  # 离月亮近的不画：月明星稀
        if math.hypot(x - mx, y - my) > mr + 34:
            d.point((x, y), fill=_rgba("#c3c8ea" if i % 3 == 0 else "#7d84bd"))

    # 楼下的街道：越往下越暗
    _shade_rows(d, w, 196, 301, GROUND, lambda x, y: 0.9 - 0.75 * (y - 196) / 100)
    # 远处的城市轮廓，顶上零星几点灯
    x, i = 0, 0
    while x < w:
        bw, bh = 12 + int(_hash(i, 11, 1) * 22), 12 + int(_hash(i, 11, 2) * 38)
        d.rectangle([x, 200 - bh, x + bw - 1, 240], fill=_rgba("#141c48"))
        for k in range(bw // 5):
            if _hash(i, k, 12) < 0.45:
                d.point((x + 2 + k * 5, 203 - bh + int(_hash(i, k, 13) * (bh - 8))), fill=_rgba("#93a8e6"))
        x, i = x + bw, i + 1
    d.rectangle([176, 142, 181, 200], fill=_rgba("#141c48"))  # 最远那栋楼上的细塔
    # 对面公寓楼：左和顶上被月光勾了一道边
    d.rectangle([6, 118, 145, 300], fill=_rgba("#090c20"))
    d.line([(6, 118), (145, 118)], fill=_rgba("#2a3474"))
    d.line([(6, 118), (6, 300)], fill=_rgba("#232c66"))
    d.rectangle([14, 104, 36, 118], fill=_rgba("#06081a"))   # 楼顶的水箱
    d.line([(120, 118), (120, 96)], fill=_rgba("#06081a"))   # 天线
    d.line([(116, 100), (124, 100)], fill=_rgba("#06081a"))
    for c in range(5):
        for r in range(7):
            x, y = WIN["x0"] + c * WIN["dx"], WIN["y0"] + r * WIN["dy"]
            d.rectangle([x, y, x + 13, y + 11], fill=_rgba("#12183a"))      # 黑着的窗
            d.rectangle([x + 6, y, x + 7, y + 11], fill=_rgba("#090c20"))   # 窗框
            d.rectangle([x, y + 5, x + 13, y + 6], fill=_rgba("#090c20"))
            d.point((x + 1, y + 1), fill=_rgba("#243070"))                  # 月光的反光
            d.point((x + 2, y + 1), fill=_rgba("#243070"))
            d.line([(6, y + 14), (145, y + 14)], fill=_rgba("#0d1130"))     # 每层的楼板线
    for c, r in ((1, 0), (3, 4), (0, 3), (4, 5)):  # 几台空调外机
        x, y = WIN["x0"] + c * WIN["dx"], WIN["y0"] + r * WIN["dy"]
        d.rectangle([x + 3, y + 15, x + 10, y + 18], fill=_rgba("#151a3e"), outline=_rgba("#090c20"))
        d.line([(x + 4, y + 16), (x + 9, y + 16)], fill=_rgba("#232c66"))
    for c, r in ((3, 2), (4, 2), (0, 5), (1, 5)):  # 几个小阳台的栏杆
        x, y = WIN["x0"] + c * WIN["dx"] - 4, WIN["y0"] + r * WIN["dy"]
        d.line([(x, y + 9), (x + 21, y + 9)], fill=_rgba("#232c66"))
        for bx in range(x, x + 22, 3):
            d.line([(bx, y + 9), (bx, y + 12)], fill=_rgba("#161c40"))
    # 楼下的树和路灯（被护栏挡住一截）
    d.ellipse([148, 236, 190, 292], fill=_rgba(INK))
    d.ellipse([186, 228, 224, 290], fill=_rgba(INK))
    for lx, ly in ((177, 248), (206, 236)):  # 路灯的灯头，一盏正好在人身后
        d.line([(lx, 292), (lx, ly)], fill=_rgba("#0e1234"))
        d.rectangle([lx - 2, ly, lx + 2, ly + 2], fill=_rgba("#c9a45a"))
    # 护栏：水泥顶面 + 内侧立面 + 地面
    d.rectangle([0, 285, 215, 294], fill=_rgba(CONCRETE))
    d.line([(0, 285), (215, 285)], fill=_rgba(CONCRETE_HI))
    for x in range(12, 216, 36):
        d.line([(x, 286), (x, 294)], fill=_rgba("#1c2148"))
    d.rectangle([0, 295, 215, 300], fill=_rgba(CONCRETE_LO))
    d.rectangle([0, 301, 215, 383], fill=_rgba("#10132a"))
    for y in range(313, 384, 16):
        d.line([(0, y), (215, y)], fill=_rgba("#090b1e"))
    for x in range(8, 216, 24):
        d.line([(x, 301), (x, 383)], fill=_rgba("#090b1e"))
    d.rectangle([0, 349, 215, 383], fill=_rgba("#0b0d20"))   # 靠近镜头的地方更暗
    for y in range(313, 384, 16):
        d.line([(0, y), (215, y)], fill=_rgba("#07091a"))
    # 护栏顶上的金属扶手
    for x in (10, 46, 82, 118, 154, 190):
        d.line([(x, 284), (x, 288)], fill=_rgba(METAL))
    d.rectangle([0, 282, 215, 283], fill=_rgba(METAL))
    d.line([(0, 282), (215, 282)], fill=_rgba(METAL_HI))


_P("balcony_view", 216, 384, _view)


# ---------- 天上的东西 ----------
def _cloud(d, f, p):
    """一缕薄云：90x12，棋盘格点阵。飘过月亮时像蒙了一层。"""
    for y in range(12):
        for x in range(90):
            a = math.hypot((x - 45) / 44, (y - 6) / 4.5)
            if a < 1 and (x + y) % 2 == 0 and _hash(x, y, 21) < 1.05 - a:
                d.point((x, y), fill=(126, 132, 186, 120))


_P("cloud", 90, 12, _cloud)
_P("beacon", 3, 3, lambda d, f, p: d.point((1, 1), fill=_rgba("#ff5a4a")) if f == 0 else None, frames=4, fps=4)
_S("twinkle_star", ".W.", """
.y.
WYW
.y.
""", ".W.", fps=8)
_P("wire", 66, 1, lambda d, f, p: d.line([(0, 0), (65, 0)], fill=_rgba("#1e2450")))


def _sway(rows, k):
    """挂着的东西被风吹：越靠下往左歪得越多。rows 是字符画，k 是歪的程度。"""
    out = []
    for i, ln in enumerate(rows):
        s = round(k * max(0, i - 3) / (len(rows) - 4))
        out.append(ln[s:] + "." * s)
    return "\n".join(out)


_SHIRT = ["....K......K......", "...QQQQQQQQQQQQ...", ".QQQQQQQQQQQQQQQQ.", ".QQQQQQQQQQQQQQQQ.",
          ".QQ.QQQQQQQQQQ.QQ.", "....QQQQQQQQQQ....", "....QQQQQQQQQQ....", "....QxQQQQQxQQ....",
          "....QxQQQQQxQQ....", "....QQQQQQQQQQ....", "....QQQQQQQQQQ....", ".....QQQQQQQQ....."]
_S("shirt", _sway(_SHIRT, 0), _sway(_SHIRT, 1), _sway(_SHIRT, 2), _sway(_SHIRT, 1), fps=2)
_TOWEL = [".xxxxxx.", ".xxxxxx.", ".xQxxQx.", ".xxxxxx.", ".xxxxxx.", ".xxxxxx.", ".xQxxQx.", ".xxxxxx.", ".xxxxxx.",
          ".xxxxxx.", ".xQxxQx.", ".xxxxxx.", ".xxxxxx.", "..xxxx.."]
_S("towel", _sway(_TOWEL, 0), _sway(_TOWEL, 1), _sway(_TOWEL, 2), _sway(_TOWEL, 1), fps=2)


# ---------- 对面楼亮着的窗 ----------
def _win_lit(d, f, p):
    d.rectangle([0, 0, 13, 11], fill=_rgba("#e8b25a"))
    d.rectangle([0, 0, 13, 4], fill=_rgba("#f6d488"))    # 上半截更亮
    d.rectangle([9, 0, 13, 11], fill=_rgba("#c98a3c"))   # 半边窗帘
    d.rectangle([6, 0, 7, 11], fill=_rgba("#3a2a18"))    # 窗框
    d.rectangle([0, 5, 13, 6], fill=_rgba("#3a2a18"))


def _win_tv(d, f, p):
    d.rectangle([0, 0, 13, 11], fill=_rgba(("#4f7fc8", "#a9c6f2", "#2f5aa8")[f]))
    if f == 1:
        d.rectangle([2, 1, 5, 4], fill=_rgba("#e6eefc"))
    d.rectangle([6, 0, 7, 11], fill=_rgba("#1a2440"))
    d.rectangle([0, 5, 13, 6], fill=_rgba("#1a2440"))


_P("win_lit", 14, 12, _win_lit)
_P("win_tv", 14, 12, _win_tv, frames=3, fps=5)


# ---------- 烟、打火机、烟头 ----------
_S("cig", """
.....O
...WW.
.WWy..
yy....
""")
_S("cig_off", """
.....k
...WW.
.WWy..
yy....
""")
_S("lighter", """
.kkk.
Kss9K
KBBBK
KBBBK
KBBBK
KbBbK
.KKK.
""")
_S("flame", """
...F.
..F[.
.F[[.
.[[[.
.OOO.
..O..
""", """
..F..
.F[..
.F[[.
.[W[.
.OOO.
..O..
""", """
.F...
..[..
.F[[.
.[[[.
.OOO.
..O..
""", fps=12)
_S("cig_pack", """
.KKKKKKKK.
KrrrrrrrrK
KrWWWWrrrK
KrrrrrrrrK
KkkkkkkkkK
.KKKKKKKK.
""")
_S("cig_butt_s", """
.WOK
""")
_S("cig_butt_s_off", """
.WKK
""")
# 夜里的绿植：日记项目里同一棵，换成深绿
_S("plant_night", """
...g.q...
..ggqgg..
.ggggggq.
.gqgggg..
..ggggq..
...rrr...
..rrrrr..
...rrr...
""")


def _butt(d, f, p):
    """地上的一个烟头，20x8。f 是摆放的角度；ember 是烟头的火：None 灭了，0~1 由暗到亮。"""
    x0, y0, x1, y1 = ((1, 3, 18, 3), (1, 5, 18, 2), (1, 2, 18, 5))[f]
    ember = p.get("ember")
    d.ellipse([3, 6, 19, 7], fill=(0, 0, 0, 70))  # 影子：月光从左上方来，影子落在右下方

    def seg(a, b, col):  # 从烟头的一头画到另一头（0 是滤嘴那头，1 是烧过的那头）
        d.line([(round(x0 + (x1 - x0) * a), round(y0 + (y1 - y0) * a)),
                (round(x0 + (x1 - x0) * b), round(y0 + (y1 - y0) * b))], fill=_rgba(col), width=2)

    seg(0, 0.42, FILTER)
    seg(0.42, 0.86, PAPER)
    seg(0.86, 1, CHAR)
    d.point((round(x0 + (x1 - x0) * 0.3), round(y0 + (y1 - y0) * 0.3)), fill=_rgba("#f0d090"))  # 滤嘴上的一道金线
    if ember is not None:
        d.point((x1, y1), fill=_rgba(mix(EMBER, EMBER_HI, ember)))
        if ember > 0.7:
            d.point((x1 + 1, y1), fill=_rgba(EMBER))


_P("cig_butt", 20, 8, lambda d, f, p: _butt(d, f, p))
_P("cig_live", 20, 8, lambda d, f, p: _butt(d, 0, dict(p, ember=(1.0, 0.6, 0.1, 0.45)[f])), frames=4, fps=5)
_P("ash_pile", 16, 5, lambda d, f, p: (d.ellipse([2, 1, 13, 4], fill=_rgba("#5a5e7a")),
                                         d.ellipse([3, 1, 12, 3], fill=_rgba("#8a8fa8"))))
_P("fleck", 1, 1, lambda d, f, p: d.point((0, 0), fill=_rgba(p.get("color", "#8a8fa8"))))


# ---------- 地面近景 ----------
FLOOR = ["#07091c", "#0d1130", "#151a44", "#1f2558", "#2c346e"]  # 地砖：月光照到的地方亮，四角暗


def _floor(d, f, p):
    """低机位看阳台地面：上面是护栏的墙根，下面是一格一格方的地砖。260x384。"""
    w = 260
    d.rectangle([0, 0, 259, 43], fill=_rgba(CONCRETE_LO))  # 护栏内侧的立面
    d.rectangle([0, 0, 259, 2], fill=_rgba(METAL))         # 立面顶上露出一点扶手
    d.rectangle([0, 40, 259, 43], fill=_rgba("#07091a"))   # 墙根的阴影
    _shade_rows(d, w, 44, 384, FLOOR,
                lambda x, y: 0.98 - 0.95 * math.hypot((x - 70) / 220, (y - 200) / 250) ** 0.5)  # 左上方来的一摊月光
    for y in range(44, 384, 26):  # 地砖：一样大的方格
        for x in range(0, 260, 26):
            d.rectangle([x, y, x + 25, y + 25], fill=(255, 255, 255, int(_hash(x, y, 61) * 10)))   # 每块深浅差一点点
            d.line([(x + 1, y + 1), (x + 24, y + 1)], fill=(80, 92, 170, 60))   # 上面和左面被月光描的一道
            d.line([(x + 1, y + 1), (x + 1, y + 24)], fill=(80, 92, 170, 60))
        d.line([(0, y), (259, y)], fill=_rgba("#05061a"))
    for x in range(0, 260, 26):
        d.line([(x, 44), (x, 383)], fill=_rgba("#05061a"))
    for i in range(160):  # 水泥的杂点
        x, y = int(_hash(i, 31) * 260), 44 + int(_hash(i, 32) * 340)
        if x % 26 > 1 and (y - 44) % 26 > 1:
            d.point((x, y), fill=_rgba("#363e78" if i % 4 else "#0a0c24"))


_P("floor_view", 260, 384, _floor)


def _feet(d, f, p):
    """站着的一双脚，方块人：两条直筒的裤腿一直伸出画面，下面是方头的鞋。54x200，锚点是底边中点。"""
    for x0, x1 in ((5, 23), (31, 49)):  # 裤腿是两根一样粗的方柱
        d.rectangle([x0, 0, x1, 183], fill=_rgba("#1c2142"))
        d.rectangle([x0, 0, x0 + 2, 183], fill=_rgba("#2e3562"))   # 左侧面被月光照到
        d.rectangle([x1 - 2, 0, x1, 183], fill=_rgba("#151a34"))   # 右侧面背光
        d.rectangle([x0, 0, x1, 183], outline=_rgba("#0b0d22"))    # 棱边
    for x in (2, 28):
        d.rectangle([x, 184, x + 25, 198], fill=_rgba("#343b74"))  # 鞋：方头
        d.rectangle([x, 184, x + 25, 186], fill=_rgba("#6873b6"))  # 鞋面被月光照到
        d.rectangle([x, 196, x + 25, 198], fill=_rgba("#141838"))  # 鞋底
        d.rectangle([x, 184, x + 25, 198], outline=_rgba("#0b0d22"))
    d.rectangle([0, 199, 53, 199], fill=(0, 0, 0, 90))   # 脚底下的影子


_P("feet", 54, 200, _feet)