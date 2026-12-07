# -*- coding: utf-8 -*-
"""素材库：调色板 → 地形瓦片 → 小道具 → 大件道具。

- 地形瓦片：地图里一个字符 = 8x8 像素，见 TILES
- 小道具：字符画，_S("名字", "多行字符画", ...)，'.' 透明，其余字母查 PALETTE
- 大件道具：程序绘制，_P("名字", 宽, 高, 绘制函数)，可以带参数（颜色、状态）

画面里出现的一切都来自这里。加素材 = 在对应位置加一条，不用动渲染器。"""

import math
from PIL import Image, ImageDraw

TILE = 8  # 地图上一个字符 = 8x8 像素

# ---------- 调色板（字符画里的字母、程序绘制里的颜色名都对应这里） ----------
PALETTE = {
    "K": (31, 29, 28),      # 墨（近黑）
    "k": (95, 89, 82),      # 深灰
    "D": (128, 120, 108),   # 灰
    "L": (196, 190, 176),   # 浅灰
    "P": (244, 236, 216),   # 纸（米白）
    "p": (226, 212, 178),   # 纸（暗）
    "W": (255, 255, 255),   # 白
    "R": (207, 74, 58),     # 朱红
    "r": (148, 50, 42),     # 暗红
    "Y": (226, 176, 74),    # 金
    "y": (250, 216, 124),   # 浅金
    "O": (232, 122, 48),    # 橙
    "B": (79, 143, 191),    # 蓝
    "b": (160, 206, 234),   # 浅蓝
    "d": (48, 100, 150),    # 深蓝
    "G": (126, 166, 90),    # 草绿
    "g": (80, 120, 66),     # 深绿
    "N": (169, 131, 90),    # 木头（褐）
    "n": (120, 88, 56),     # 深褐
    "o": (214, 182, 130),   # 浅木色
    "x": (30, 66, 104),     # 深海蓝
    "E": (84, 134, 118),    # 青绿
    "e": (52, 92, 82),      # 深青绿
    "T": (236, 190, 152),   # 肤色
    "V": (128, 96, 176),    # 紫
    "C": (120, 214, 208),   # 青
    # —— 生活场景补充 ——
    "a": (248, 244, 236),   # 近白
    "i": (250, 250, 248),   # 纯白偏冷
    "j": (214, 204, 184),   # 米色（墙）
    "z": (22, 24, 34),      # 屏幕黑
    "u": (44, 48, 64),      # 深灰蓝（界面底）
    "s": (160, 164, 172),   # 不锈钢
    "6": (150, 160, 176),   # 钢青
    "9": (72, 72, 80),      # 炭灰
    "v": (118, 128, 148),   # 地毯蓝灰
    "7": (44, 52, 96),      # 藏青
    "5": (222, 200, 166),   # 米黄
    "8": (204, 162, 112),   # 浅棕木
    "&": (206, 156, 118),   # 肤色暗部
    "@": (14, 16, 26),      # 夜
    "%": (252, 236, 170),   # 灯光黄
    "$": (250, 220, 160),   # 暖光
    "1": (240, 150, 170),   # 粉
    "2": (140, 224, 224),   # 亮青
    "3": (196, 214, 96),    # 黄绿
    "4": (200, 96, 170),    # 玫红
    "<": (96, 176, 236),    # 亮蓝
    ">": (248, 128, 112),   # 珊瑚（肉）
    "(": (142, 100, 70),    # 咖啡/可乐
    "[": (252, 204, 84),    # 蛋黄
    "]": (240, 128, 64),    # 胡萝卜橙
    "{": (232, 96, 84),     # 番茄红
    "}": (124, 184, 112),   # 生菜绿
    "U": (208, 210, 220),   # 亮钢
    "F": (246, 170, 64),    # 火焰黄
    "A": (176, 206, 236),   # 白天天空
    "Q": (24, 34, 72),      # 夜空
    "Z": (78, 86, 150),     # 黄昏紫
    "J": (250, 186, 124),   # 晚霞
    "q": (52, 62, 56),      # 深墨绿（树叶描边）
}


def rgb(c):
    """颜色名 → (r, g, b)。'K' 查调色板，'#RRGGBB' 直接解析。"""
    if isinstance(c, tuple):
        return c
    if c.startswith("#"):
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return PALETTE[c]


def _rgba(c, alpha=255):
    return rgb(c) + (alpha,)


def shade(c, k=0.72):
    """把颜色压暗，k 越小越暗。"""
    return tuple(max(0, min(255, round(v * k))) for v in rgb(c))


def _hash(x, y, s=0):
    """确定性伪随机：同一位置每帧结果一样，画面才不会闪。"""
    n = (int(x) * 374761393 + int(y) * 668265263 + int(s) * 1013904223) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


# ---------- 地形瓦片 ----------
class Tile:
    def __init__(self, base, speck=None, density=0.0, edges=None, marks=None, anim=None, alt=None):
        self.base, self.speck, self.density = base, speck, density
        self.edges = edges or {}   # 某条边画一条线：{"bottom": 色, "left": 色}
        self.marks = marks or []   # 瓦片内部的线段：[(x0, y0, x1, y1, 色), ...]
        self.anim, self.alt = anim, alt   # alt：棋盘格交替的底色


TILES = {
    ".": None,                                                   # 空：透出底色
    "#": Tile("j", "P", 0.04),                                   # 墙（米色）
    "=": Tile("N"),                                              # 踢脚线
    "H": Tile("a", "L", 0.05),                                   # 办公室白墙
    "b": Tile("i", None, edges={"bottom": "b", "left": "b"}),    # 卫生间白瓷砖墙
    "_": Tile("o", "8", 0.14, edges={"bottom": "N"}),            # 木地板
    "-": Tile("n", "N", 0.12, edges={"bottom": "K"}),            # 深色地板
    "t": Tile("a", None, edges={"bottom": "L", "left": "L"}),    # 白瓷砖地
    "O": Tile("v", "6", 0.10),                                   # 办公室地毯
    "c": Tile("D", "L", 0.08),                                   # 水泥地
    "s": Tile("L", None, edges={"bottom": "D", "left": "D"}, alt="j"),  # 人行道砖
    "R": Tile("9", "k", 0.08),                                   # 马路
    "|": Tile("9", "k", 0.08, marks=[(3, 0, 4, 7, "L")]),        # 马路中线
    "+": Tile("9", None, marks=[(0, 0, 7, 3, "L")]),             # 斑马线
    ",": Tile("G", "g", 0.20),                                   # 草地
    "o": Tile("5", "j", 0.15, edges={"bottom": "o"}),            # 小路
    "f": Tile("g", "G", 0.30),                                   # 树篱
    "~": Tile("B", "b", anim="flow"),                            # 水
    ":": Tile("z"),                                              # 黑
}

_tile_cache = {}


def tile_img(ch, tx, ty, frame):
    """取一块 8x8 瓦片图。tx/ty 决定杂点花纹和棋盘格，frame 驱动水流。"""
    spec = TILES.get(ch)
    if spec is None:
        return None
    phase = (frame // 2) % TILE if spec.anim == "flow" else 0
    variant = int(_hash(tx, ty, 7) * 4)
    check = (tx + ty) % 2 if spec.alt else 0
    key = (ch, phase, variant, check)
    im = _tile_cache.get(key)
    if im is None:
        base = spec.alt if check else spec.base
        im = Image.new("RGB", (TILE, TILE), rgb(base))
        px = im.load()
        if spec.speck:
            for i in range(TILE * TILE):
                if _hash(i, variant, 3) < spec.density:
                    px[i % TILE, i // TILE] = rgb(spec.speck)
        d = ImageDraw.Draw(im)
        if "top" in spec.edges:
            d.line([(0, 0), (TILE - 1, 0)], fill=rgb(spec.edges["top"]))
        if "bottom" in spec.edges:
            d.line([(0, TILE - 1), (TILE - 1, TILE - 1)], fill=rgb(spec.edges["bottom"]))
        if "left" in spec.edges:
            d.line([(0, 0), (0, TILE - 1)], fill=rgb(spec.edges["left"]))
        if "right" in spec.edges:
            d.line([(TILE - 1, 0), (TILE - 1, TILE - 1)], fill=rgb(spec.edges["right"]))
        for x0, y0, x1, y1, col in spec.marks:
            d.line([(x0, y0), (x1, y1)], fill=rgb(col))
        if spec.anim:  # 两条会流动的小波纹
            for row, off in ((2, 0), (6, 4)):
                for k in range(3):
                    px[(phase + off + k) % TILE, row] = rgb(spec.speck)
        _tile_cache[key] = im
    return im


# ---------- 绘制小工具（给程序绘制的大件道具用） ----------
def bevel(d, x, y, w, h, fill, outline="K", hi=None, lo=None):
    """像素风方块：描边 + 左上高光 + 右下阴影。所有大件道具都用它，风格才统一。"""
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=_rgba(fill), outline=_rgba(outline))
    if w > 2 and h > 2:
        if hi:
            d.line([(x + 1, y + 1), (x + w - 2, y + 1)], fill=_rgba(hi))
            d.line([(x + 1, y + 1), (x + 1, y + h - 2)], fill=_rgba(hi))
        if lo:
            d.line([(x + 1, y + h - 2), (x + w - 2, y + h - 2)], fill=_rgba(lo))
            d.line([(x + w - 2, y + 1), (x + w - 2, y + h - 2)], fill=_rgba(lo))


TINY = {  # 3x5 像素小字，用在闹钟、手机这类太小的地方
    "0": "111,101,101,101,111", "1": "010,110,010,010,111", "2": "111,001,111,100,111",
    "3": "111,001,111,001,111", "4": "101,101,111,001,001", "5": "111,100,111,001,111",
    "6": "111,100,111,101,111", "7": "111,001,010,010,010", "8": "111,101,111,101,111",
    "9": "111,101,111,001,111", ":": "0,1,0,1,0", " ": "00,00,00,00,00", "-": "000,000,111,000,000",
}


def tiny(d, x, y, text, color):
    """画一排 3x5 像素的小字（数字、冒号），返回画完后的 x。"""
    for ch in text:
        rows = TINY.get(ch, TINY[" "]).split(",")
        for ry, row in enumerate(rows):
            for rx, v in enumerate(row):
                if v == "1":
                    d.point((x + rx, y + ry), fill=_rgba(color))
        x += len(rows[0]) + 1
    return x


def tiny_width(text):
    return sum(len(TINY.get(ch, TINY[" "]).split(",")[0]) + 1 for ch in text) - 1


# ---------- 小道具（字符画） ----------
ASCII = {}


def _S(name, *frames, fps=5):
    """登记一个字符画道具。可以给多帧做循环动画。行宽不一致会直接报错。"""
    out = []
    for fi, f in enumerate(frames):
        lines = f.strip("\n").split("\n")
        for i, ln in enumerate(lines):
            if len(ln) != len(lines[0]):
                raise ValueError(f"道具 {name} 第 {fi + 1} 帧第 {i + 1} 行宽度 {len(ln)} ≠ {len(lines[0])}")
        out.append(lines)
    ASCII[name] = dict(frames=out, fps=fps)


_S("mug", """
.KKKKK..
KWWWWWKK
KWWWWWK.
KRRRRRK.
KWWWWWKK
KWWWWWK.
.KKKKK..
""")

_S("duck", """
.YYY...
YKYYOO.
YYYYY..
.YYYYY.
..YYY..
""")

_S("plant", """
...G.G...
..GGgGG..
.GGGGGGg.
.GgGGGG..
..GGGGg..
...RRR...
..RRRRR..
...RRR...
""")

_S("slippers", """
.RR...bb.
RRR...bbb
.R.....b.
""")

_S("cup", """
..b..R..
..b..R..
..b..R..
.KKKKKK.
KWWWWWWK
KWWWWWWK
.KKKKK..
""")

_S("phone", """
.KKKK.
KbbbbK
KbaabK
KbbbbK
KbaabK
KbbbbK
.KKKK.
""")

_S("phone_off", """
.KKKK.
KzzzzK
KzzzzK
KzzzzK
KzzzzK
KzzzzK
.KKKK.
""")

_S("basket", """
..KKKKKKKKKK..
.KWWRWKGGWKWWK
KWWKRRRWKGGWK.
KWWKRRRWKGGWK.
K............K
.KKKKKKKKKKKK.
""")

_S("books", """
.KKKKKKKKKKK..
KRRRRRKKbbbbbK
KRRRRRKKbbbbbK
KyyyyyKKKKKKKK
""")

_S("sparkle", """
..y..
..Y..
yYYYy
..Y..
..y..
""", """
.....
..y..
.yYy.
..y..
.....
""", """
y...y
.y.y.
..Y..
.y.y.
y...y
""", fps=8)

_S("zzz_small", """
ZZZ
..Z
.Z.
Z..
ZZZ
""")

_S("zzz_big", """
ZZZZZ
...ZZ
..ZZ.
.ZZ..
ZZZZZ
""")

_S("steam", """
.W.
WWW
.W.
""", """
.W.W.
W.W.W
.W.W.
""")

_S("dog", """
.K.......K..
KnK.....KnK.
.KKKKKKKKK..
nKn.nnnnnnK.
.K..n..n.K..
...nn..nn...
""", """
.K.......K..
KnK.....KnK.
.KKKKKKKKK..
nKn.nnnnnnK.
..K.n..n.K..
..nn....nn..
""", fps=5)


# ---------- 大件道具（程序绘制） ----------
PROPS = {}


def _P(name, w, h, draw, frames=1, fps=0):
    """登记一个程序绘制的道具。draw(d, frame, params) 在 w×h 的透明图上画。"""
    PROPS[name] = dict(w=w, h=h, draw=draw, frames=frames, fps=fps)


# —— 门窗 ——
def _window(d, f, p, w, h):
    kind = p.get("kind", "day")
    bevel(d, 0, 0, w, h, "N", "K", "o")
    skies = {"day": ["A", "b", "a"], "dusk": ["J", "O", "Z"], "night": ["Q", "7", "@"]}[kind]
    x0, y0, x1, y1 = 3, 3, w - 4, h - 4
    ph = (y1 - y0 + 1) // 3
    for i, col in enumerate(skies):
        d.rectangle([x0, y0 + i * ph, x1, y0 + (i + 1) * ph - 1 if i < 2 else y1], fill=_rgba(col))
    if kind == "day":
        d.rectangle([6, 6, 12, 8], fill=_rgba("W"))
        d.rectangle([8, 5, 10, 9], fill=_rgba("W"))
    elif kind == "night":
        d.rectangle([w - 16, 6, w - 12, 10], fill=_rgba("y"))
        d.rectangle([w - 18, 7, w - 13, 9], fill=_rgba("Q"))
        d.point((8, 7), fill=_rgba("W"))
        d.point((12, 14), fill=_rgba("W"))
    else:
        d.rectangle([7, 9, 12, 13], fill=_rgba("Y"))
    d.line([(w // 2, 0), (w // 2, h - 1)], fill=_rgba("N"), width=2)
    d.line([(0, h // 2), (w - 1, h // 2)], fill=_rgba("N"), width=2)


_P("window", 32, 24, lambda d, f, p: _window(d, f, p, 32, 24))
_P("window_wide", 56, 24, lambda d, f, p: _window(d, f, p, 56, 24))


def _door(d, f, p, w=20, h=30):
    col = p.get("color", "N")
    bevel(d, 0, 0, w, h, col, "K", "o", "n")
    d.rectangle([3, 3, w - 4, 13], outline=_rgba("n"))
    d.rectangle([3, 17, w - 4, h - 4], outline=_rgba("n"))
    d.rectangle([w - 6, 18, w - 5, 20], fill=_rgba("Y"))


_P("door", 20, 30, _door)
_P("door_glass", 24, 34, lambda d, f, p: _door(d, f, dict(p, color="6"), 24, 34))


def _poster(d, f, p):
    c = p.get("colors", ["B", "G", "Y"])
    bevel(d, 0, 0, 16, 22, "P", "K")
    d.rectangle([2, 2, 13, 9], fill=_rgba(c[0]))
    d.rectangle([2, 11, 13, 15], fill=_rgba(c[1]))
    d.rectangle([2, 17, 8, 19], fill=_rgba(c[2]))


_P("poster", 16, 22, _poster)


# —— 卧室 ——
def _bed(d, f, p):
    col = p.get("blanket", "B")
    occ = p.get("occ", 0)
    bevel(d, 0, 0, 40, 12, "n", "K", "N")            # 床头板
    bevel(d, 1, 10, 38, 49, "W", "K", "a", "L")      # 床垫
    bevel(d, 5, 12, 30, 11, "a", "L")                # 枕头
    top = 25
    bevel(d, 1, top, 38, 58 - top, col, "K", shade(col, 1.18), shade(col, 0.8))   # 被子
    d.line([(2, top + 5), (37, top + 5)], fill=_rgba(shade(col, 1.3)))
    if occ:  # 有人：被子中间鼓起来，frame 交替 = 呼吸
        rise = 2 if f % 2 else 0
        d.rounded_rectangle([6, top + 10 - rise, 34, 54], radius=7, fill=_rgba(shade(col, 0.82)))
        d.rounded_rectangle([7, top + 9 - rise, 33, 52], radius=7, fill=_rgba(col))


_P("bed", 40, 60, _bed)
_P("bed_occ", 40, 60, _bed, frames=2, fps=1)


def _nightstand(d, f, p):
    bevel(d, 0, 0, 16, 22, "N", "K", "o", "n")
    d.line([(2, 9), (13, 9)], fill=_rgba("n"))
    d.point((7, 14), fill=_rgba("K"))


_P("nightstand", 16, 22, _nightstand)


def _wardrobe(d, f, p):
    bevel(d, 0, 0, 32, 52, "N", "K", "o", "n")
    d.line([(16, 1), (16, 50)], fill=_rgba("n"))
    d.rectangle([12, 24, 13, 31], fill=_rgba("Y"))
    d.rectangle([18, 24, 19, 31], fill=_rgba("Y"))


_P("wardrobe", 32, 52, _wardrobe)


def _table(d, f, p, w, h):
    col = p.get("color", "8")
    bevel(d, 0, 0, w, h, col, "K", shade(col, 1.15), shade(col, 0.8))
    d.rectangle([1, h - 6, w - 2, h - 2], fill=_rgba(shade(col, 0.72)))   # 桌子前沿


_P("desk_s", 40, 22, lambda d, f, p: _table(d, f, p, 40, 22))
_P("desk_w", 60, 24, lambda d, f, p: _table(d, f, p, 60, 24))
_P("table_c", 36, 20, lambda d, f, p: _table(d, f, p, 36, 20))
_P("night_desk", 28, 18, lambda d, f, p: _table(d, f, p, 28, 18))


def _chair(d, f, p, back_only):
    col = p.get("color", "7")
    if back_only:  # 只画椅背：挡在坐着的人前面
        bevel(d, 0, 0, 18, 14, col, "K", shade(col, 1.25), shade(col, 0.7))
        d.rectangle([3, 14, 5, 15], fill=_rgba("K"))
        d.rectangle([12, 14, 14, 15], fill=_rgba("K"))
    else:
        bevel(d, 0, 0, 18, 13, col, "K", shade(col, 1.25), shade(col, 0.7))
        bevel(d, 1, 12, 16, 7, shade(col, 0.85), "K")
        d.rectangle([2, 19, 3, 23], fill=_rgba("K"))
        d.rectangle([14, 19, 15, 23], fill=_rgba("K"))


_P("chair", 18, 24, lambda d, f, p: _chair(d, f, p, False))
_P("chair_back", 18, 16, lambda d, f, p: _chair(d, f, p, True))


def _laptop(d, f, p, w=16, h=12):
    on = p.get("on", 0)
    bevel(d, 0, 0, w, h - 4, "9", "K")
    d.rectangle([2, 2, w - 3, h - 6], fill=_rgba("u" if on else "z"))
    if on:
        for i, c in enumerate(("<", "V", "3")):
            d.rectangle([3, 3 + i * 2, 3 + 3 + i * 2, 3 + i * 2], fill=_rgba(c))
    bevel(d, 0, h - 4, w, 4, "6", "K")


_P("laptop", 16, 12, _laptop)


def _monitor(d, f, p):
    mode = p.get("mode", "off")
    bevel(d, 9, 17, 8, 3, "k", "K")
    d.rectangle([11, 14, 14, 17], fill=_rgba("k"))
    bevel(d, 0, 0, 26, 15, "9", "K")
    d.rectangle([2, 2, 23, 12], fill=_rgba({"off": "z", "code": "u", "term": "z", "ai": "u"}[mode]))
    if mode == "code":  # 彩色代码条往上滚
        cols = ["<", "V", "3", "O", "b", ">"]
        for i in range(6):
            y = 2 + (i * 2 - f) % 11
            ln = 3 + int(_hash(i, f // 2, 5) * 14)
            ind = int(_hash(i, f // 6, 9) * 5)
            d.rectangle([3 + ind, y, 3 + ind + ln, y], fill=_rgba(cols[(i + f // 6) % 6]))
    elif mode == "term":  # 终端：短行 + 闪烁光标
        for i in range(5):
            if f % 6 == i:
                continue
            ln = 2 + int(_hash(i, 0, 3) * 13)
            d.rectangle([3, 3 + i * 2, 3 + ln, 3 + i * 2], fill=_rgba("3" if i % 2 else "a"))
        if f % 2:
            d.rectangle([3, 11, 4, 11], fill=_rgba("3"))
    elif mode == "ai":  # 对话：先有我的一句（右，蓝），AI 逐条回复（左，灰），最后打勾
        d.rectangle([16, 11, 22, 12], fill=_rgba("<"))
        for i in range(min(4, max(0, f))):
            full = 6 + int(_hash(i, 1, 2) * 13)
            ln = full if f > i + 1 else 2 + int(_hash(i, f, 4) * full)
            d.rectangle([3, 9 - i * 2, 3 + ln, 10 - i * 2], fill=_rgba("a"))
        if f >= 5:
            d.rectangle([20, 3, 22, 5], fill=_rgba("3"))


_P("mon_off", 26, 20, lambda d, f, p: _monitor(d, f, dict(p, mode="off")))
_P("mon_code", 26, 20, lambda d, f, p: _monitor(d, f, dict(p, mode="code")), frames=24, fps=8)
_P("mon_term", 26, 20, lambda d, f, p: _monitor(d, f, dict(p, mode="term")), frames=12, fps=6)
_P("mon_ai", 26, 20, lambda d, f, p: _monitor(d, f, dict(p, mode="ai")), frames=6, fps=1)


def _keyboard(d, f, p):
    bevel(d, 0, 0, 22, 7, "a", "k")
    for y in (2, 4):
        for x in range(2, 20, 2):
            d.point((x, y), fill=_rgba("D"))


_P("keyboard", 22, 7, _keyboard)
_P("mouse", 6, 8, lambda d, f, p: bevel(d, 0, 0, 6, 8, "9", "K"))


def _sticky(d, f, p):
    col = p.get("color", "y")
    d.rectangle([0, 0, 5, 5], fill=_rgba(col))
    d.line([(1, 2), (4, 2)], fill=_rgba("k"))
    d.line([(1, 4), (3, 4)], fill=_rgba("k"))


_P("sticky", 6, 6, _sticky)


def _tower(d, f, p):
    bevel(d, 0, 0, 14, 28, "9", "K")
    d.rectangle([3, 4, 10, 5], fill=_rgba("k"))
    d.rectangle([3, 7, 10, 8], fill=_rgba("k"))
    d.point((3, 24), fill=_rgba("3") if f % 12 < 9 else _rgba("g"))


_P("tower_pc", 14, 28, _tower, frames=12, fps=6)


def _dispenser(d, f, p):
    bevel(d, 2, 10, 12, 22, "a", "K", "W", "L")
    bevel(d, 3, 0, 10, 11, "b", "K")
    d.rectangle([5, 15, 6, 17], fill=_rgba("<"))
    d.rectangle([9, 15, 10, 17], fill=_rgba("R"))


_P("dispenser", 16, 32, _dispenser)


def _whiteboard(d, f, p):
    bevel(d, 0, 0, 48, 20, "a", "6")
    for (x0, y, x1, c) in ((4, 5, 30, "b"), (4, 9, 22, "R"), (4, 13, 36, "3"), (40, 5, 44, "V"), (40, 9, 44, "V")):
        d.line([(x0, y), (x1, y)], fill=_rgba(c))


_P("whiteboard", 48, 20, _whiteboard)


def _printer(d, f, p):
    bevel(d, 0, 4, 24, 14, "a", "K", "W", "L")
    d.rectangle([5, 7, 18, 9], fill=_rgba("P"))
    d.rectangle([4, 0, 19, 5], fill=_rgba("9"))
    d.point((20, 14), fill=_rgba("3"))


_P("printer", 24, 18, _printer)


def _cabinet(d, f, p):
    bevel(d, 0, 0, 28, 34, "6", "K", "U", "D")
    for y in (11, 22):
        d.line([(2, y), (25, y)], fill=_rgba("D"))
        d.rectangle([12, y - 7, 15, y - 6], fill=_rgba("K"))


_P("cabinet", 28, 34, _cabinet)


def _alarm(d, f, p):
    ring = p.get("ring", 0) and f % 6 < 3
    bevel(d, 0, 0, 22, 11, "9", "K")
    d.rectangle([2, 2, 19, 8], fill=_rgba("r" if ring else "z"))


_P("alarm", 22, 11, _alarm, frames=12, fps=6)


def _rug(d, f, p):
    col = p.get("color", "r")
    d.rounded_rectangle([0, 0, 47, 27], radius=4, fill=_rgba(col), outline=_rgba(shade(col, 0.7)))
    d.rounded_rectangle([4, 4, 43, 23], radius=3, outline=_rgba(shade(col, 1.25)))


_P("rug", 48, 28, _rug)


def _mat(d, f, p):
    col = p.get("color", "5")
    d.rounded_rectangle([0, 0, 23, 11], radius=3, fill=_rgba(col), outline=_rgba(shade(col, 0.75)))


_P("mat", 24, 12, _mat)


def _pillow_seat(d, f, p):
    col = p.get("color", "5")
    bevel(d, 0, 0, 14, 10, col, "K", shade(col, 1.12), shade(col, 0.8))


_P("cushion", 14, 10, _pillow_seat)


def _lamp(d, f, p, floor=False):
    on = p.get("on", 0)
    h = 40 if floor else 24
    d.rectangle([3, 8, 4, h - 3], fill=_rgba("6"))
    d.rectangle([1, h - 3, 6, h - 1], fill=_rgba("K"))
    d.polygon([(0, 8), (7, 8), (6, 1), (1, 1)], fill=_rgba("y" if on else "N"), outline=_rgba("K"))
    if on:
        d.rectangle([1, 7, 6, 7], fill=_rgba("%"))


_P("desk_lamp", 8, 24, lambda d, f, p: _lamp(d, f, p, False))
_P("floor_lamp", 8, 40, lambda d, f, p: _lamp(d, f, p, True))


# —— 卫生间 ——
def _sink(d, f, p):
    run = p.get("run", 0) and f % 4 < 2
    bevel(d, 0, 8, 40, 22, "a", "K", "W", "L")
    d.ellipse([9, 12, 30, 26], fill=_rgba("b"), outline=_rgba("6"))
    d.ellipse([12, 15, 27, 23], fill=_rgba("d" if run else "b"))
    bevel(d, 17, 0, 6, 10, "6", "K", "U")
    if run:
        d.rectangle([19, 8, 20, 15], fill=_rgba("b"))


_P("sink", 40, 30, _sink, frames=4, fps=4)


def _mirror(d, f, p):
    bevel(d, 0, 0, 32, 22, "6", "K")
    d.rectangle([2, 2, 29, 19], fill=_rgba("b"))
    d.line([(5, 17), (15, 3)], fill=_rgba("i"))
    d.line([(7, 18), (18, 3)], fill=_rgba("i"))


_P("mirror", 32, 22, _mirror)


def _toilet(d, f, p):
    bevel(d, 2, 0, 10, 6, "i", "K", "W", "L")
    bevel(d, 0, 8, 14, 11, "i", "K", "W", "L")
    d.ellipse([2, 10, 11, 16], fill=_rgba("b"))
    d.rectangle([4, 19, 9, 21], fill=_rgba("L"))


_P("toilet", 14, 22, _toilet)


def _towel(d, f, p):
    col = p.get("color", "B")
    d.line([(0, 1), (11, 1)], fill=_rgba("6"))
    d.rectangle([1, 2, 10, 15], fill=_rgba(col))
    d.rectangle([1, 12, 10, 13], fill=_rgba(shade(col, 1.3)))


_P("towel", 12, 16, _towel)


def _shower(d, f, p):
    bevel(d, 0, 0, 24, 20, "a", "K", "W", "L")
    d.rectangle([2, 2, 21, 17], fill=_rgba("b"))
    d.rectangle([10, 9, 13, 11], fill=_rgba("6"))


_P("shower_tray", 24, 20, _shower)


def _shower_head(d, f, p):
    d.rectangle([2, 0, 3, 8], fill=_rgba("6"))
    bevel(d, 0, 7, 6, 4, "6", "K")


_P("shower_head", 6, 11, _shower_head)


# —— 食堂 ——
def _counter(d, f, p, w):
    bevel(d, 0, 0, w, 14, "s", "K", "U", "6")
    bevel(d, 0, 13, w, 13, "a", "K", "W", "L")


_P("counter", 200, 26, lambda d, f, p: _counter(d, f, p, 200))
_P("counter_s", 96, 26, lambda d, f, p: _counter(d, f, p, 96))


def _pan(d, f, p):
    food = p.get("food", "[")
    bevel(d, 0, 0, 20, 10, "s", "K", "U", "6")
    d.rectangle([2, 2, 17, 7], fill=_rgba(food))
    if _hash(f // 4, 0, 11) > 0.3:
        d.point((5 + int(_hash(f // 4, 1, 3) * 10), 3 + int(_hash(f // 4, 2, 3) * 3)), fill=_rgba(shade(food, 1.25)))


_P("pan", 20, 10, _pan, frames=8, fps=2)


def _tray(d, f, p):
    dishes = p.get("dishes", [">", "}", "["])
    eaten = p.get("eaten", 0)
    bevel(d, 0, 0, 22, 12, "5", "K", "j", "o")
    d.rectangle([2, 3, 7, 9], fill=_rgba("W" if not eaten else "a"))
    for i, c in enumerate(dishes[:3]):
        d.rectangle([9 + i * 4, 3, 11 + i * 4, 9], fill=_rgba(c if not eaten else shade(c, 0.85)))
    if eaten:
        d.line([(2, 3), (7, 9)], fill=_rgba("L"))


_P("tray", 22, 12, _tray)


def _bowl(d, f, p):
    food = p.get("food", "y")
    d.pieslice([0, 0, 9, 9], 0, 180, fill=_rgba("W"), outline=_rgba("K"))
    d.rectangle([1, 3, 8, 4], fill=_rgba(food))


_P("bowl", 10, 6, _bowl)


def _board(d, f, p, w):
    bevel(d, 0, 0, w, 24, "9", "K", "6")
    d.rectangle([2, 2, w - 3, 21], fill=_rgba("u"))


_P("board", 96, 24, lambda d, f, p: _board(d, f, p, 96))
_P("sign", 56, 18, lambda d, f, p: _board(d, f, p, 56))


def _stool(d, f, p):
    col = p.get("color", "R")
    bevel(d, 0, 0, 12, 10, col, "K", shade(col, 1.2), shade(col, 0.75))
    d.rectangle([1, 10, 2, 12], fill=_rgba("K"))
    d.rectangle([9, 10, 10, 12], fill=_rgba("K"))


_P("stool", 12, 13, _stool)


# —— 室外 ——
def _rack(d, f, p):
    cols = p.get("colors", ("R", "b", "y"))
    for x in (1, 30):  # 两根立柱
        d.rectangle([x, 3, x, 31], fill=_rgba("s"), outline=_rgba("K"))
    d.rectangle([0, 2, 31, 4], fill=_rgba("s"), outline=_rgba("K"))
    d.rectangle([0, 31, 5, 32], fill=_rgba("K"))
    d.rectangle([27, 31, 32, 32], fill=_rgba("K"))
    for i, c in enumerate(cols[:3]):  # 挂着的衣服
        x = 4 + i * 9
        d.rectangle([x - 1, 9, x, 14], fill=_rgba(c))
        d.rectangle([x + 8, 9, x + 9, 14], fill=_rgba(c))
        d.rectangle([x, 6, x + 7, 21], fill=_rgba(c), outline=_rgba("K"))
        d.point((x + 3, 4), fill=_rgba("s"))


_P("rack", 32, 33, _rack)


def _boxes(d, f, p):
    bevel(d, 0, 12, 18, 12, "o", "K", "5", "n")
    bevel(d, 5, 0, 13, 12, "o", "K", "5", "n")
    d.rectangle([9, 4, 13, 5], fill=_rgba("p"))
    d.rectangle([2, 17, 15, 18], fill=_rgba("p"))


_P("boxes", 18, 24, _boxes)


def _building(d, f, p, w, h, glass=False):
    wall, roof = p.get("wall", "j"), p.get("roof", "r")
    lit = p.get("lit", 0.0)          # 亮灯窗户的比例
    bevel(d, 0, 6, w, h - 6, wall, "K", shade(wall, 1.08), shade(wall, 0.85))
    bevel(d, 0, 0, w, 8, roof, "K", shade(roof, 1.2), shade(roof, 0.75))
    cols = max(1, (w - 8) // 16)
    floors = max(1, (h - 34) // 16)
    for fy in range(floors):
        for cx in range(cols):
            x = 6 + cx * 16 + (w - 12 - cols * 16) // 2
            y = 13 + fy * 16
            on = _hash(cx, fy, w + h) < lit
            if glass:
                d.rectangle([x, y, x + 9, y + 10], fill=_rgba("b" if on else p.get("off", "A")), outline=_rgba("K"))
                if on:
                    d.rectangle([x + 1, y + 1, x + 8, y + 9], fill=_rgba("<"))
            else:
                d.rectangle([x, y, x + 7, y + 5], fill=_rgba("y" if on else p.get("off", "A")), outline=_rgba("n"))
    dx = w // 2 - 8
    bevel(d, dx, h - 18, 16, 18, "n", "K")
    d.rectangle([dx + 2, h - 16, dx + 13, h - 10], fill=_rgba("b" if lit < 0.5 else "y"))
    if p.get("sign"):  # 底铺招牌
        d.rectangle([4, h - 30, w - 5, h - 22], fill=_rgba(p["sign"]))


_P("bldg_s", 56, 72, lambda d, f, p: _building(d, f, p, 56, 72))
_P("bldg_m", 72, 104, lambda d, f, p: _building(d, f, p, 72, 104))
_P("bldg_l", 96, 136, lambda d, f, p: _building(d, f, p, 96, 136))
_P("home", 96, 120, lambda d, f, p: _building(d, f, dict(p, wall="5", roof="n"), 96, 120))
_P("tower", 144, 176, lambda d, f, p: _building(d, f, dict(p, wall="6", roof="9", glass=True), 144, 176, glass=True))


def _stall(d, f, p):
    bevel(d, 0, 12, 36, 14, "8", "K", "o", "n")
    for x in range(0, 36, 6):  # 红白条纹雨棚
        d.rectangle([x, 0, x + 5, 9], fill=_rgba("R" if x % 12 == 0 else "W"))
    d.rectangle([0, 9, 35, 9], fill=_rgba("K"))
    d.rectangle([1, 0, 34, 0], fill=_rgba("K"))
    d.rectangle([3, 6, 3, 12], fill=_rgba("K"))
    d.rectangle([32, 6, 32, 12], fill=_rgba("K"))
    bevel(d, 4, 7, 9, 6, "i", "L")   # 蒸笼
    bevel(d, 22, 8, 8, 5, "i", "L")
    d.ellipse([5, 23, 11, 28], fill=_rgba("K"))
    d.ellipse([25, 23, 31, 28], fill=_rgba("K"))


_P("stall", 36, 29, _stall)


def _booth(d, f, p):
    bevel(d, 0, 0, 28, 8, "r", "K", shade("r", 1.2), shade("r", 0.75))
    bevel(d, 1, 7, 26, 23, "a", "K", "W", "L")
    d.rectangle([5, 11, 15, 18], fill=_rgba("b"), outline=_rgba("K"))
    bevel(d, 19, 12, 6, 18, "n", "K")


_P("booth", 28, 30, _booth)


def _lamp(d, f, p, w=8, h=36):
    on = p.get("on", 0)
    d.rectangle([3, 8, 4, h - 3], fill=_rgba("6"))
    d.rectangle([1, h - 3, 6, h - 1], fill=_rgba("K"))
    d.rectangle([3, 4, 7, 6], fill=_rgba("6"))
    d.rectangle([6, 5, 7, 8], fill=_rgba("y" if on else "D"))


_P("street_lamp", 8, 36, _lamp)
_P("park_lamp", 8, 30, lambda d, f, p: _lamp(d, f, p, 8, 30))


def _tree(d, f, p):
    s = p.get("size", 1)
    w, h = 20 * s, 26 * s
    sway = 1 if f % 8 >= 4 else 0
    d.rectangle([w // 2 - s, h - 9 * s, w // 2 + s - 1, h - 1], fill=_rgba("n"), outline=_rgba("K"))
    for (x0, y0, x1, y1, col) in ((2, 2, w - 3, h - 8 * s, "g"), (0, 7, w - 8 + sway, h - 5 * s, "G"), (5, 0, w - 1 + sway, h - 12 * s, "g")):
        d.ellipse([x0, y0, x1, y1], fill=_rgba(col), outline=_rgba("q"))
    d.ellipse([4, 4, w // 2, h // 2 - 2], fill=_rgba(shade("G", 1.12)))


_P("tree", 20, 26, _tree, frames=8, fps=2)
_P("tree_big", 40, 52, lambda d, f, p: _tree(d, f, dict(p, size=2)), frames=8, fps=2)


def _bush(d, f, p):
    d.ellipse([0, 2, 15, 9], fill=_rgba("g"), outline=_rgba("q"))
    d.ellipse([3, 0, 9, 6], fill=_rgba("G"), outline=_rgba("q"))


_P("bush", 16, 10, _bush)


def _bench(d, f, p):
    bevel(d, 0, 0, 26, 5, "N", "K", "o", "n")
    bevel(d, 0, 7, 26, 5, "N", "K", "o", "n")
    d.rectangle([2, 12, 3, 15], fill=_rgba("K"))
    d.rectangle([22, 12, 23, 15], fill=_rgba("K"))


_P("bench", 26, 16, _bench)


_P("bin", 8, 12, lambda d, f, p: bevel(d, 0, 0, 8, 12, "6", "K", "U", "D"))


def _tlight(d, f, p):
    st = p.get("state", "r")
    d.rectangle([3, 10, 4, 23], fill=_rgba("K"))
    bevel(d, 0, 0, 8, 12, "9", "K")
    on = {"r": 3, "y": 6, "g": 9}[st]
    for (y, c) in ((3, "R"), (6, "Y"), (9, "3")):
        d.rectangle([3, y, 4, y], fill=_rgba(c if y == on else "z"))


_P("tlight", 8, 24, _tlight)


def _pillar(d, f, p):
    bevel(d, 0, 0, 10, 34, "j", "K", "a", "8")
    bevel(d, -0, 0, 10, 4, "8", "K")


_P("pillar", 10, 34, _pillar)


def _reader(d, f, p):
    ok = p.get("ok", 0) and f % 4 < 2
    bevel(d, 0, 0, 6, 9, "9", "K")
    d.rectangle([2, 2, 3, 3], fill=_rgba("3" if ok else "R"))


_P("reader", 6, 9, _reader, frames=4, fps=4)


def _bike(d, f, p):
    col = p.get("color", "Y")
    for cx in (3, 13):
        d.ellipse([cx - 3, 5, cx + 3, 11], outline=_rgba("K"))
    d.line([(3, 8), (7, 3), (11, 8), (3, 8)], fill=_rgba(col))
    d.line([(11, 8), (13, 3)], fill=_rgba(col))
    d.line([(12, 2), (14, 2)], fill=_rgba("K"))
    d.line([(6, 2), (8, 2)], fill=_rgba("K"))


_P("bike", 17, 12, _bike)


def _car(d, f, p):
    col = p.get("color", "R")
    bevel(d, 0, 6, 28, 9, col, "K", shade(col, 1.2), shade(col, 0.75))
    bevel(d, 6, 0, 16, 8, col, "K", shade(col, 1.2))
    d.rectangle([8, 2, 12, 6], fill=_rgba("b"))
    d.rectangle([15, 2, 19, 6], fill=_rgba("b"))
    for cx in (6, 21):
        d.ellipse([cx - 3, 10, cx + 3, 16], fill=_rgba("K"), outline=_rgba("z"))
        d.point((cx, 13), fill=_rgba("L"))
    d.rectangle([26, 8, 27, 10], fill=_rgba("y"))


_P("car", 28, 17, _car)


def _puddle(d, f, p):
    d.ellipse([0, 0, 19, 5], fill=(160, 206, 234, 150))


_P("puddle", 20, 6, _puddle)


def _umbrella(d, f, p):
    col = p.get("color", "R")
    d.pieslice([0, 0, 23, 15], 180, 360, fill=_rgba(col), outline=_rgba("K"))
    d.line([(12, 0), (12, 15)], fill=_rgba("K"))
    for x in (6, 18):
        d.line([(x, 3), (x, 7)], fill=_rgba(shade(col, 0.75)))


_P("umbrella", 24, 16, _umbrella)


def _railing(d, f, p):
    d.rectangle([0, 0, 23, 1], fill=_rgba("6"))
    d.rectangle([0, 5, 23, 6], fill=_rgba("6"))
    for x in (2, 20):
        d.rectangle([x, 0, x + 1, 9], fill=_rgba("9"))


_P("railing", 24, 10, _railing)


def _shadow(d, f, p):
    d.ellipse([0, 0, 11, 3], fill=(0, 0, 0, 70))


_P("shadow", 12, 4, _shadow)


def _bubble(d, f, p):
    d.ellipse([0, 0, 9, 7], fill=_rgba("W"), outline=_rgba("K"))
    d.point((2, 8), fill=_rgba("K"))


_P("dot", 2, 2, lambda d, f, p: d.rectangle([0, 0, 1, 1], fill=_rgba(p.get("color", "K"))))


# ---------- 统一取图 ----------
_ascii_cache, _prop_cache = {}, {}


def names():
    return sorted(ASCII) + sorted(PROPS)


def has(name):
    return name in ASCII or name in PROPS


def spec(name):
    return ASCII.get(name) or PROPS[name]


def frame_count(name):
    s = spec(name)
    return len(s["frames"]) if isinstance(s["frames"], list) else s["frames"]


def fps(name):
    return spec(name)["fps"]


def sprite_img(name, frame=0, **params):
    """取道具某一帧的 RGBA 图（锚点：底边中点，由渲染器摆放）。
    程序绘制的道具可以带参数，参数会参与缓存。"""
    if name in ASCII:
        s = ASCII[name]
        fi = frame % len(s["frames"])
        im = _ascii_cache.get((name, fi))
        if im is None:
            rows = s["frames"][fi]
            im = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
            px = im.load()
            for y, ln in enumerate(rows):
                for x, ch in enumerate(ln):
                    if ch != ".":
                        px[x, y] = _rgba(ch)
            _ascii_cache[(name, fi)] = im
        return im
    s = PROPS[name]
    key = (name, tuple(sorted((k, tuple(v) if isinstance(v, list) else v) for k, v in params.items())))
    fi = frame % s["frames"]
    im = _prop_cache.get((key, fi))
    if im is None:
        im = Image.new("RGBA", (s["w"], s["h"]), (0, 0, 0, 0))
        s["draw"](ImageDraw.Draw(im), fi, params)
        _prop_cache[(key, fi)] = im
    return im
