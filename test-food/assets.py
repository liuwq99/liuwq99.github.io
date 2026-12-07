# -*- coding: utf-8 -*-
"""素材库：调色板 → 地形瓦片 → 小道具。

- 地形瓦片：地图里一个字符 = 8x8 像素，见 TILES
- 小道具：字符画，_S("名字", "多行字符画", ...)，'.' 透明，其余字母查 PALETTE
- 大件道具：程序绘制，_P("名字", 宽, 高, 绘制函数)，可以带参数（颜色、状态）

夜景专用的素材（天空、月亮、烟、烟头）在 night.py 里，侧脸特写在 portrait.py 里，
它们也用这里的 _S / _P 登记。本文件是从日记项目复制来的，只留了通用部分。"""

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
    n = (int(x) * 374761393 + int(y) * 668526263 + int(s) * 1013904223) & 0xFFFFFFFF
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

_S("phone_off", """
.KKKK.
KzzzzK
KzzzzK
KzzzzK
KzzzzK
KzzzzK
.KKKK.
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

_S("steam", """
.W.
WWW
.W.
""", """
.W.W.
W.W.W
.W.W.
""")

PROPS = {}


def _P(name, w, h, draw, frames=1, fps=0):
    """登记一个程序绘制的道具。draw(d, frame, params) 在 w×h 的透明图上画。"""
    PROPS[name] = dict(w=w, h=h, draw=draw, frames=frames, fps=fps)


def _shadow(d, f, p):
    d.ellipse([0, 0, 11, 3], fill=(0, 0, 0, 70))


_P("shadow", 12, 4, _shadow)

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
