# -*- coding: utf-8 -*-
"""食物定义：碗里的东西全部参数化。

碗、房间、门口那一幕都是公共的，一种食物只是碗口里画的东西不同（bowl_view
的 params 里传食物名）。换 / 加一种食物只需要在 FOODS 里加一项（一个名字）；
只有全新种类的配料才需要到 TOPPINGS 里补一个小画函数。

每项字段：
  label     食物名。画面里的标签、预览页的页签都用它
  kind      "soup"（有汤，铺满碗口）或 "dry"（没汤，堆出碗沿）
  colors    这种食物的用色，碗底和配料都从这里取
  toppings  [("配料名", 数量), ...] 按顺序画：先画的面条会被后面画的牛肉片盖住

食物直接画进 bowl_view 的画布（paint_food(d, key)），所有图元都用 Food 的
几何函数裁剪：有汤的只画在碗口椭圆里，干面堆按"鼓出碗沿的半球"算。
碗口内圈的位置（BOWL_*）和 room.py 的 bowl_view 保持一致。
"""

import math

from assets import _hash, rgb

# 碗口内圈在 bowl_view 里的椭圆：圆心、横半径、竖半径（room.py 与这里共用）。
# 特写是约 40° 的俯视：椭圆比较饱满，碗口宽约占画面宽的 2/3。
BOWL_CX, BOWL_CY, BOWL_RX, BOWL_RY = 108, 150, 68, 39

# 干面堆：一个圆心在碗口里的扁半球，顶上鼓出碗沿十几行
_BALL = dict(cx=BOWL_CX, cy=BOWL_CY - 6, rx=BOWL_RX * 0.82, ry=50)


def _ellipse_half(dy, rx=BOWL_RX, ry=BOWL_RY):
    """碗口椭圆在某一行（离圆心 dy 行）的半宽。"""
    return rx * math.sqrt(max(0.0, 1.0 - (dy / ry) ** 2)) if abs(dy) < ry else 0.0


def _ball_half(y):
    u = (y - _BALL["cy"]) / _BALL["ry"]
    return _BALL["rx"] * math.sqrt(max(0.0, 1.0 - u * u))


def mound_top():
    """干面堆的堆顶在第几行。"""
    return _BALL["cy"] - _BALL["ry"]


class Food:
    """碗口的几何："在碗里吗"、"在面堆上吗"、这一行允许画多宽。"""

    cx, cy = BOWL_CX, BOWL_CY

    @staticmethod
    def in_bowl(x, y, inset=0):
        dx, dy = (x - Food.cx) / max(1, BOWL_RX - inset), (y - Food.cy) / max(1, BOWL_RY - inset)
        return dx * dx + dy * dy <= 1.0

    @staticmethod
    def in_mound(x, y, inset=0):
        return abs(x - Food.cx) <= Food.half_at(y) - inset

    @staticmethod
    def half_at(y):
        """干面堆这一行的半宽：碗口以上是鼓出来的半球，以下是碗口内圈。两段都是连续的。"""
        eh = _ellipse_half(y - Food.cy)
        if y < Food.cy:
            return max(_ball_half(y), eh)
        return eh


def _mix(c1, c2, u):
    a, b = rgb(c1), rgb(c2)
    return tuple(round(x + (y - x) * u) for x, y in zip(a, b))


def _blob(d, x, y, r, col, hi):
    d.ellipse([x - r, y - max(1, r // 2), x + r, y + max(1, r // 2)], fill=rgb(col))
    if r >= 3:
        d.ellipse([x - r + 1, y - max(1, r // 2) + 1, x + r - 2, y], fill=rgb(hi))


# ---------- 两种碗底 ----------

def _soup_base(F, d, cols):
    """红油汤底：整碗铺满，中间亮、边缘深，再漂几块亮亮的辣油。"""
    for y in range(F.cy - BOWL_RY, F.cy + BOWL_RY):
        half = _ellipse_half(y - F.cy, BOWL_RX - 1, BOWL_RY - 1)
        if half <= 0:
            continue
        t = max(0.0, 1.0 - abs(y - F.cy) / BOWL_RY)         # 越靠碗口中线越亮
        col = _mix(cols["broth"], cols["broth_hi"], 0.3 + 0.5 * t)
        d.line([(round(F.cx - half), y), (round(F.cx + half), y)], fill=col)
    for i in range(12):                                      # 辣油：不规则的亮块
        a = _hash(i, 41) * 6.28
        rr = 4 + _hash(i, 42) * 18
        x = F.cx + math.cos(a) * rr * 1.7
        y = F.cy + math.sin(a) * rr * 0.8
        if F.in_bowl(x, y, 5):
            _blob(d, round(x), round(y), 2 + int(_hash(i, 43) * 3), cols["oil"], cols["oil_hi"])
    _rim_shade(d, cols["deep"])                              # 贴着碗壁一圈压深


def _rim_shade(d, col):
    """贴着碗口内壁一圈压深：食物和碗壁交界才不会显得悬空。"""
    for y in range(Food.cy - BOWL_RY, Food.cy + BOWL_RY):
        half = _ellipse_half(y - Food.cy, BOWL_RX - 1, BOWL_RY - 1)
        inner = _ellipse_half(y - Food.cy, BOWL_RX - 6, BOWL_RY - 3)
        if half - inner >= 1:
            for x0, x1 in ((Food.cx - half, Food.cx - inner), (Food.cx + inner, Food.cx + half)):
                a, b = round(x0), round(x1)
                if b >= a:
                    d.line([(a, y), (b, y)], fill=rgb(col))


def _dry_base(F, d, cols):
    """拌好芝麻酱的粗面堆：没汤，从碗口鼓出来一团圆圆的堆。

    面堆由许多根面条组成：每根是一条略微弯曲的短线段，长度方向各不相同，
    互相交错叠在一起；每根下面压一线更深的颜色，看起来有厚度。"""
    top = round(mound_top())
    for y in range(top, F.cy + BOWL_RY):
        half = F.half_at(y) - 1
        if half <= 0:
            continue
        d.line([(round(F.cx - half), y), (round(F.cx + half), y)], fill=rgb(cols["mass"]))
    for i in range(46):                                      # 一根根交错的面条
        a = _hash(i, 71) * 6.28
        x = F.cx + math.cos(a) * BOWL_RX * 0.75 * math.sqrt(_hash(i, 72))
        y = top + 3 + _hash(i, 73) * (F.cy + BOWL_RY - top - 5)
        if not F.in_mound(x, y, 4):
            continue
        ang = (_hash(i, 74) - 0.5) * 1.2                     # 大致水平的方向，各不相同
        ln = 5 + _hash(i, 75) * 6
        col = (cols["mass_hi"], cols["mass"], cols["mass_lo"])[int(_hash(i, 76) * 2.999)]
        bend = 1.5 * math.sin(a)
        for k in range(int(ln) + 1):
            u = k / ln
            xx, yy = x + math.cos(ang) * ln * u, y + math.sin(ang) * ln * u * 0.5 + bend * u * (1 - u) * 4
            xx, yy = round(xx), round(yy)
            if F.in_mound(xx, yy, 2):
                d.point((xx, yy), fill=rgb(col))
                if F.in_mound(xx, yy + 1, 2):
                    d.point((xx, yy + 1), fill=rgb(cols["shade"]))   # 每根下面一线阴影
    for y in range(top, top + 5):                            # 堆顶被灯照到，提亮一截
        half = F.half_at(y) - 2
        if half > 2:
            d.line([(round(F.cx - half), y), (round(F.cx + half), y)], fill=rgb(cols["mass_hi"]))


def _p_slice(d, F, x0, y0, w, h, fill, hi, lo):
    """圆角的肉片：按行收边画出来，行宽裁进碗口里。"""
    for j in range(h):
        half = _ellipse_half(y0 + j - F.cy, BOWL_RX - 3, BOWL_RY - 2)
        if half <= 0:
            continue
        k = 1 if j == 0 or j == h - 1 else 0
        a = max(x0 + k, round(F.cx - half))
        b = min(x0 + w - 1 - k, round(F.cx + half))
        if b >= a:
            col = hi if j == 0 else lo if j == h - 1 else fill
            d.line([(a, y0 + j), (b, y0 + j)], fill=rgb(col))


# ---------- 配料（画在碗底上面，按 FOODS 里列的顺序叠） ----------

def _soup_strand(F, d, x0, x1, yb, cols):
    """一根卧在汤里的面条：波浪线，偶尔断一下，像浸在汤里。"""
    for x in range(x0, x1):
        if _hash(x, yb, 63) < 0.10:
            continue
        y = round(yb + 2.2 * math.sin(x / 6.5 + yb))
        if F.in_bowl(x, y, 2) and F.in_bowl(x, y + 1, 2):
            c = cols["noodle_lo"] if _hash(x, yb, 64) < 0.25 else cols["noodle"]
            d.point((x, y), fill=rgb(c))
            d.point((x, y + 1), fill=rgb(c))


def _scatter(F, n, salt, inset, test, y0, y1):
    """在给定的范围里找 n 个位置：确定性伪随机，找不到的少一粒。"""
    out = []
    for i in range(n):
        for k in range(60):
            x = F.cx + (_hash(i, salt, k) - 0.5) * 2 * BOWL_RX * 0.88
            y = y0 + _hash(i, salt + 1, k) * (y1 - y0)
            if test(x, y, inset):
                out.append((round(x), round(y), i))
                break
    return out


def _soup_scatter(F, n, salt, inset=4):
    return _scatter(F, n, salt, inset, Food.in_bowl, F.cy - BOWL_RY + 5, F.cy + BOWL_RY - 5)


def _mound_scatter(F, n, salt, inset=3):
    return _scatter(F, n, salt, inset, Food.in_mound, mound_top() + 2, F.cy + BOWL_RY - 5)


TOPPINGS = {
    "面条": lambda F, d, n, c: [_soup_strand(F, d, round(F.cx - BOWL_RX * 0.78 + _hash(i, 1) * 12),
                                            round(F.cx + BOWL_RX * 0.78 - _hash(i, 2) * 12),
                                            F.cy - 24 + i * 7 + (_hash(i, 3) - 0.5) * 3, c)
                                for i in range(n)],
    "牛肉片": lambda F, d, n, c: [_p_slice(d, F, round(F.cx + dx + (_hash(i, 11) - 0.5) * 6),
                                          round(F.cy + dy + (_hash(i, 12) - 0.5) * 4), 16, 10,
                                          c["beef"], c["beef_hi"], c["beef_lo"])
                                  for i, (dx, dy) in enumerate(_BEEF_XY[:n])],
    "酸菜": lambda F, d, n, c: [_strip(F, d, x, y, i, c) for x, y, i in
                                _cluster(F, n, centers=((-32, -6), (30, 8)))],
    "葱花": lambda F, d, n, c: [_dots(d, _soup_scatter(F, n, 31), c["green"], c["green_hi"])],
    "辣椒籽": lambda F, d, n, c: [_dots(d, _soup_scatter(F, n, 33, 5), c["seed"], c["seed"])],
    "酱汁": lambda F, d, n, c: [_drizzle(F, d, n, c)],
    "酸豆角丁": lambda F, d, n, c: [_dice(d, _mound_scatter(F, n, 35), c, "dice")],
    "葱花堆": lambda F, d, n, c: [_dice(d, _mound_scatter(F, n, 37), c, "green")],
    "芝麻": lambda F, d, n, c: [_dots(d, _mound_scatter(F, n, 39, 2), c["ses"], c["ses"])],
}

# 牛肉片摆在碗口前半圈：左、中、右三片
_BEEF_XY = ((-36, -4), (-8, 6), (24, -8))


def _cluster(F, n, centers):
    """酸菜：几小堆，每堆里四五根短短的卷。"""
    out, i = [], 0
    for cx0, cy0 in centers:
        for k in range(max(1, n // len(centers))):
            x = F.cx + cx0 + (_hash(i, 21) - 0.5) * 13
            y = F.cy + cy0 + (_hash(i, 22) - 0.5) * 9
            out.append((round(x), round(y), i))
            i += 1
    return out


def _strip(F, d, x, y, i, c):
    """一撮酸菜：短短的一卷，黄绿色。"""
    col = (c["veg"], c["veg_hi"], c["veg_lo"])[i % 3]
    for k in range(4 + int(_hash(i, 23) * 4)):
        xx, yy = x + k, round(y + 1.4 * math.sin(k * 1.3 + i))
        if F.in_bowl(xx, yy, 4):
            d.point((xx, yy), fill=rgb(col))
            if _hash(i, 24, k) < 0.4:
                d.point((xx, yy + 1), fill=rgb(c["veg_lo"]))


def _dots(d, pts, col, hi):
    for x, y, i in pts:
        d.point((x, y), fill=rgb(hi if _hash(i, 34, 7) < 0.4 else col))


def _dice(d, pts, c, key):
    """酸豆角 / 萝卜丁：两像素的小方块。"""
    for x, y, i in pts:
        col = (c[key], c[key + "_hi"], c[key + "_lo"])[i % 3]
        d.rectangle([x, y, x + 1, y + 1], fill=rgb(col))


def _drizzle(F, d, n, c):
    """淋在面堆上的深色酱汁：一道道之字，从堆顶披下来。"""
    for i in range(n):
        x = F.cx - 40 + _hash(i, 45) * 80
        y = mound_top() + 2 + _hash(i, 46) * 18
        for k in range(20):
            xx, yy = round(x + k * 2.0), round(y + 2.4 * math.sin(k * 0.8 + i * 2))
            if F.in_mound(xx, yy, 2):
                d.point((xx, yy), fill=rgb(c["sauce"]))
                d.point((xx + 1, yy), fill=rgb(c["sauce"]))
                d.point((xx, yy + 1), fill=rgb(c["sauce"]))


# ---------- 食物表：加一种新食物就在这里加一项 ----------

FOODS = {
    "酸菜牛肉面": dict(
        label="酸菜牛肉面",
        kind="soup",
        base="#c8501e",
        colors=dict(broth="#b03012", broth_hi="#d84e1e", oil="#e46a2a", oil_hi="#f08a42", deep="#7c1c06",
                    noodle="#f0d88c", noodle_lo="#c8a854",
                    beef="#8a5228", beef_hi="#a8703c", beef_lo="#5e3418",
                    veg="#c0b050", veg_hi="#d8cc6e", veg_lo="#8e8636",
                    green="#58a838", green_hi="#7cc44e", seed="#6e1a06"),
        toppings=[("面条", 8), ("牛肉片", 3), ("酸菜", 8), ("葱花", 6), ("辣椒籽", 8)],
    ),
    "热干面": dict(
        label="热干面",
        kind="dry",
        base="#c99a4e",
        colors=dict(mass="#c99a4e", mass_hi="#dab166", mass_lo="#9a7238", shade="#64441e",
                    sauce="#38260f",
                    green="#4ea832", green_hi="#78c850", green_lo="#2e7a1e",
                    dice="#e09a28", dice_hi="#f0b648", dice_lo="#b06c14",
                    ses="#f2ecd8"),
        toppings=[("酱汁", 5), ("酸豆角丁", 10), ("葱花堆", 30), ("芝麻", 8)],
    ),
}


def paint_food(d, key):
    """把名叫 key 的食物画进碗口。d 是 bowl 画布的 ImageDraw，画布坐标和 BOWL_* 一致。"""
    if key not in FOODS:
        raise ValueError(f"不认识的食物 {key!r}，可选：{sorted(FOODS)}")
    food = FOODS[key]
    F = Food()
    base = _soup_base if food["kind"] == "soup" else _dry_base
    base(F, d, food["colors"])
    for name, n in food["toppings"]:
        if name not in TOPPINGS:
            raise ValueError(f"未知配料 {name!r}，可选：{sorted(TOPPINGS)}")
        TOPPINGS[name](F, d, n, food["colors"])


def paint_food_simple(d, key, cx, cy, rx, ry):
    """远处碗里的食物：只铺主色和几块配料色斑。走近镜头用，停稳后换 paint_food 精画。"""
    if key not in FOODS:
        raise ValueError(f"不认识的食物 {key!r}，可选：{sorted(FOODS)}")
    food = FOODS[key]
    c = food["colors"]
    for y in range(round(cy - ry), round(cy + ry)):
        half = rx * math.sqrt(max(0.0, 1.0 - ((y - cy) / ry) ** 2)) - 1
        if half <= 0:
            continue
        d.line([(round(cx - half), y), (round(cx + half), y)], fill=rgb(food["base"]))
    if food["kind"] == "soup":                               # 红汤：漂几块辣油亮斑和面条色
        for i in range(6):
            a = _hash(i, 81) * 6.28
            rr = 0.4 + _hash(i, 82) * 0.45
            x = cx + math.cos(a) * rr * rx * 0.8
            y = cy + math.sin(a) * rr * ry * 0.8
            col = (c["oil"], c["noodle"], c["beef"])[i % 3]
            d.ellipse([x - 2, y - 1, x + 2, y + 1], fill=rgb(col))
    else:                                                    # 干面：酱汁一道和葱花几粒
        for i in range(3):
            x = cx - rx * 0.4 + _hash(i, 83) * rx * 0.8
            y = cy - ry * 0.5 + _hash(i, 84) * ry
            for k in range(8):
                xx, yy = round(x + k * 1.6), round(y + 1.5 * math.sin(k + i))
                if (xx - cx) / rx < 0.9 and abs(yy - cy) / ry < 0.9:
                    d.point((xx, yy), fill=rgb(c["sauce"]))
        for i in range(8):
            x = cx + (_hash(i, 85) - 0.5) * rx * 1.5
            y = cy + (_hash(i, 86) - 0.5) * ry * 1.5
            d.point((round(x), round(y)), fill=rgb(c["green"] if i % 2 else c["green_hi"]))
