# -*- coding: utf-8 -*-
"""素材库：调色板 → 地形瓦片 → 火柴人 → 道具。

画面里出现的一切都来自这里。渲染器（engine.py）只认本文件定义的名字，
所以加素材 = 在对应字典里加一条，不需要动渲染器。"""

import math
from PIL import Image, ImageDraw

TILE = 8  # 地图上一个字符 = 8x8 像素

# ---------- 调色板（道具字符画里的字母对应这里的颜色） ----------
PALETTE = {
    "K": (31, 29, 28),      # 墨（近黑）
    "k": (95, 89, 82),      # 淡墨
    "D": (128, 120, 108),   # 深灰
    "L": (196, 190, 176),   # 浅灰
    "P": (244, 236, 216),   # 纸（米白）
    "p": (226, 212, 178),   # 纸（暗）
    "W": (255, 255, 255),   # 白
    "R": (207, 74, 58),     # 朱红
    "r": (148, 50, 42),     # 暗红
    "Y": (226, 176, 74),    # 金
    "y": (250, 216, 124),   # 浅金
    "O": (232, 122, 48),    # 橙
    "B": (79, 143, 191),    # 水（靛蓝）
    "b": (160, 206, 234),   # 浅水
    "d": (48, 100, 150),    # 深水
    "G": (126, 166, 90),    # 草绿
    "g": (80, 120, 66),     # 深绿
    "N": (169, 131, 90),    # 土（褐）
    "n": (120, 88, 56),     # 深土
    "o": (214, 182, 130),   # 浅土（高光）
    "x": (30, 66, 104),     # 深海
    "M": (168, 180, 168),   # 远山（平涂）
    "m": (104, 122, 108),   # 近山（平涂）
    "h": (132, 148, 134),   # 远山描边
    "q": (56, 64, 60),      # 近山描边
    "E": (84, 134, 118),    # 青铜
    "e": (52, 92, 82),      # 青铜（暗）
    "T": (236, 190, 152),   # 肤色
    "V": (128, 96, 176),    # 紫
    "C": (120, 214, 208),   # 青
}


def rgb(c):
    """颜色名 → (r, g, b)。'K' 查调色板，'#RRGGBB' 直接解析。"""
    if isinstance(c, tuple):
        return c
    if c.startswith("#"):
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return PALETTE[c]


def _hash(x, y, s=0):
    """确定性伪随机：同一位置每帧结果一样，画面才不会闪。"""
    n = (x * 374761393 + y * 668265263 + s * 1013904223) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


# ---------- 地形瓦片（地图字符画里的字符对应这里的瓦片） ----------
class Tile:
    def __init__(self, base, speck=None, density=0.0, top=None, anim=None):
        self.base, self.speck, self.density = base, speck, density
        self.top, self.anim = top, anim


TILES = {
    ".": None,                          # 空：透出天空渐变
    "^": Tile("m", "M", 0.10),          # 近山（平涂）
    "A": Tile("M", "h", 0.15),          # 远山（平涂，更淡）
    "v": Tile("q"),                     # 近山描边
    "a": Tile("h"),                     # 远山描边
    "*": Tile("W", "L", 0.10),          # 雪
    "~": Tile("B", "b", anim="flow"),   # 水
    "=": Tile("d", "B", anim="slow"),   # 深水
    "-": Tile("x", "d", 0.06, anim="slow"),  # 更深的水
    "#": Tile("N", "n", 0.18),          # 土
    ",": Tile("G", "g", 0.20),           # 草地
    "f": Tile("g", "G", 0.25),          # 树林
    ":": Tile("K"),                     # 洞口 / 黑
    "s": Tile("L", "D", 0.15),          # 石头
    "_": Tile("P", "p", 0.05),          # 纸面
    "H": Tile("p", "P", 0.10),          # 墙面
    "o": Tile("y", "Y", 0.30),          # 沙地
}

_tile_cache = {}


def tile_img(ch, tx, ty, frame):
    """取一块 8x8 瓦片图。tx/ty 只用来决定杂点花纹，frame 驱动水流。"""
    spec = TILES.get(ch)
    if spec is None:
        return None
    phase = 0
    if spec.anim == "flow":
        phase = (frame // 2) % TILE
    elif spec.anim == "slow":
        phase = (frame // 4) % TILE
    variant = int(_hash(tx, ty, 7) * 4)
    key = (ch, phase, variant)
    im = _tile_cache.get(key)
    if im is None:
        im = Image.new("RGB", (TILE, TILE), rgb(spec.base))
        px = im.load()
        for i in range(TILE * TILE):
            if _hash(i, variant, 3) < spec.density:
                px[i % TILE, i // TILE] = rgb(spec.speck)
        if spec.top:
            for x in range(TILE):
                px[x, 0] = rgb(spec.top)
        if spec.anim:  # 两条会流动的小波纹
            for row, off in ((2, 0), (6, 4)):
                for k in range(3):
                    px[(phase + off + k) % TILE, row] = rgb(spec.speck)
        _tile_cache[key] = im
    return im


# ---------- 火柴人（骨架：7 个关节，坐标相对脚底中心） ----------
STAND = dict(head=(0, -23), neck=(0, -18), hip=(0, -9),
             lh=(-5, -13), rh=(5, -13), lf=(-2, 0), rf=(2, 0))

POSES = {
    "stand": {},
    "walk_a": dict(lf=(-4, 0), rf=(3, -2), lh=(3, -12), rh=(-5, -14)),
    "walk_b": dict(lf=(-3, -2), rf=(4, 0), lh=(-5, -14), rh=(3, -12)),
    "run_a": dict(head=(2, -22), neck=(2, -17), hip=(1, -9), lh=(6, -16), rh=(-6, -12), lf=(-5, -3), rf=(5, -1)),
    "run_b": dict(head=(2, -22), neck=(2, -17), hip=(1, -9), lh=(-5, -14), rh=(7, -15), lf=(3, -1), rf=(-4, -4)),
    "point": dict(rh=(9, -20), lh=(-4, -12)),            # 举手斜指
    "point_fwd": dict(rh=(9, -16), lh=(-4, -12)),        # 平举直指
    "cheer": dict(lh=(-4, -26), rh=(4, -26)),            # 欢呼
    "think": dict(head=(1, -23), rh=(2, -20), lh=(-4, -12)),  # 托腮
    "shrug": dict(lh=(-7, -16), rh=(7, -16)),            # 摊手
    "hold": dict(lh=(6, -14), rh=(6, -12)),              # 双手向前捧着
    "hold_up": dict(lh=(-3, -27), rh=(3, -27)),          # 高举
    "wave_a": dict(rh=(6, -26), lh=(-4, -12)),
    "wave_b": dict(rh=(8, -24), lh=(-4, -12)),
    "jump": dict(head=(0, -26), neck=(0, -21), hip=(0, -11), lh=(-6, -18), rh=(6, -18), lf=(-3, -4), rf=(3, -4)),
    "sit": dict(head=(-1, -20), neck=(-1, -15), hip=(0, -5), lh=(2, -10), rh=(3, -12), lf=(5, 0), rf=(3, -1)),
    "sad": dict(head=(0, -21), neck=(0, -17), lh=(-4, -7), rh=(4, -7)),
}

ANIMS = {  # 动作 = 姿势循环；"walk"/"run" 只在位移途中生效，停下自动站直
    "walk": ["walk_a", "stand", "walk_b", "stand"],
    "run": ["run_a", "run_b"],
    "wave": ["wave_a", "stand", "wave_b", "stand"],
}


def draw_stick(img, x, y, pose="stand", frame=0, color="K", flip=False, anim=None, rot=0):
    """在 img 上画一个火柴人，(x, y) 是脚底中心。rot 为整体旋转角度（度）。"""
    if anim in ANIMS:
        pose = ANIMS[anim][(frame // 2) % len(ANIMS[anim])]
    j = dict(STAND)
    j.update(POSES.get(pose, {}))
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)

    def P(dx, dy):
        if flip:
            dx = -dx
        return (round(x + dx * c - dy * s), round(y + dx * s + dy * c))

    d = ImageDraw.Draw(img)
    col = rgb(color)
    for p, q in (("neck", "hip"), ("neck", "lh"), ("neck", "rh"), ("hip", "lf"), ("hip", "rf")):
        d.line([P(*j[p]), P(*j[q])], fill=col)
    hx, hy = P(*j["head"])
    head = sprite_img("head")
    if color != "K":  # 换了火柴人颜色，头也跟着换
        head = head.copy()
        px = head.load()
        for i in range(head.width):
            for k in range(head.height):
                if px[i, k][:3] == rgb("K"):
                    px[i, k] = col + (255,)
    img.paste(head, (hx - 4, hy - 4), head)
    f = -1 if flip else 1  # 眼睛朝向前进方向（偏移量跟着 rot 一起旋转）
    px = img.load()
    for ex in (0, 2):  # 刚好画出画面边缘时不点眼睛
        ex_, ey_ = round(hx + ex * f * c + s), round(hy + ex * f * s - c)
        if 0 <= ex_ < img.width and 0 <= ey_ < img.height:
            px[(ex_, ey_)] = col


# ---------- 道具精灵（字符画，'.' 为透明，其余字母查调色板） ----------
SPRITES = {}


def _S(name, *frames, fps=5):
    """登记一个道具。可以给多帧做循环动画。行宽不一致会直接报错，方便定位。"""
    out = []
    for fi, f in enumerate(frames):
        lines = f.strip("\n").split("\n")
        for i, ln in enumerate(lines):
            if len(ln) != len(lines[0]):
                raise ValueError(f"精灵 {name} 第 {fi + 1} 帧第 {i + 1} 行宽度 {len(ln)} ≠ {len(lines[0])}")
        out.append(lines)
    SPRITES[name] = dict(frames=out, fps=fps)


_S("head", """
...KKK...
..KPPPK..
.KPPPPPK.
.KPPPPPK.
KPPPPPPPK
.KPPPPPK.
.KPPPPPK.
..KPPPK..
...KKK...
""")

_S("boat", """
..K.................
..KKKKK.............
..KPPPPPK...........
.KPPPPPPPK..........
.KPPPPPPPK..........
KPPPPPPPPPK.........
KPPPPPPPPPK.........
KPPPPPPPPK..........
.KPPPPPPK...........
..KKKKK.............
..K.................
..K.................
.KKKKKKKKKKKKKKKKKK.
KNNNNNNNNNNNNNNNNNNK
KNnnnnnnnnnnnnnnnnNK
.KnnnnnnnnnnnnnnnnK.
..KKKKKKKKKKKKKKKK..
""")

_S("droplet", """
..B..
.BbB.
BbBBB
BBBBB
.BBB.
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

_S("bird", """
.K...K.
..K.K..
...K...
""", """
...K...
..K.K..
.K...K.
""", fps=4)

_S("sun", """
....Y....
.Y.yyy.Y.
..yYYYy..
.yYYWYYy.
yyYWWWYyy
.yYYWYYy.
..yYYYy..
.Y.yyy.Y.
....Y....
""")

_S("cloud", """
....WWWWW....
..WWWWWWWWW..
.WWWWWWWWWWW.
WWWWWWWWWWWWW
.ppppppppppp.
""")

_S("tree", """
...ggg...
..gGGGg..
.gGGGGGg.
.gGgGGGg.
.gGGGgGg.
..ggggg..
....n....
....n....
...nnn...
""")

_S("ding", """
.EE.......EE.
.EE.......EE.
.eeeeeeeeeee.
.eEEEEEEEEEE.
eEEEEEEEEEEEe
eEeEEEEEEEeEe
eEEEEEEEEEEEe
eEEEEEEEEEEEe
.eEEEEEEEEEE.
..eeeeeeeee..
...ee...ee...
...ee...ee...
""")

_S("wall", """
k.k.k.k.k.k.k.k
kkkkkkkkkkkkkkk
kLLLLLLLLLLLLLk
kLLLKKLLLKKLLLk
kLLLKKLLLKKLLLk
kLLLLLLLLLLLLLk
kkkkkkkkkkkkkkk
kLLLLLLLLLLLLLk
kLLLLLLLLLLLLLk
kLLLLLLLLLLLLLk
kLLLLLLLLLLLLLk
kkkkkkkkkkkkkkk
""")

_S("pagoda", """
.....K.....
....rrr....
..rrrrrrr..
.rrrrrrrrr.
KKKKKKKKKKK
.P.P.P.P.P.
PPPPPPPPPPP
...KKKKK...
..rrrrrrr..
.rrrrrrrrr.
rrrrrrrrrrr
KKKKKKKKKKK
.P.P.P.P.P.
PPPPPPPPPPP
KKKKKKKKKKK
""")

_S("tower", """
....KKK....
KKKKKKKKKKK
KLYLYLYLYYK
KLLLLLLLLLK
KLYLYLYLYYK
KLLLLLLLLLK
KLYLYLYLYYK
KLLLLLLLLLK
KLYLYLYLYYK
KLLLLLLLLLK
KKKKKKKKKKK
""")

_S("apple", """
...Kg..
...K...
.RRRRR.
RRRRRRR
RRRRRRR
.RRRRR.
..RRR..
""")

_S("rotten", """
...K...
...K...
.nnKnn.
nnnnKnn
nKnnnnn
.nnnnn.
..nnn..
""")

_S("jar", """
....KKKKKKKK....
.....NNNNNN.....
....NNNNNNNN....
..NNNNNNNNNNNN..
.NNNNNNNNNNNNNN.
.NooNNNNNNNNNNN.
.NooNNNNNNNNNNN.
.NNNNNNNNNNNNNN.
..NNNNNNNNNNNN..
...NNNNNNNNNN...
....NNNNNNNN....
....KKKKKKKK....
""")

_S("book", """
.KKKKKKKK
KRRRRRRRW
KRRRRRRRW
KRRRRRRRW
KKKKKKKKW
.WWWWWWWW
""")

_S("scroll", """
.K........K.
nKKKKKKKKKKn
nKPPPPPPPPKn
nKPPPPPPPPKn
nKKKKKKKKKKn
.K........K.
""")

_S("note", """
..VVV.
..VV.V
...V..
...V..
...V..
..VVV.
.VVVV.
..VV..
""")

_S("teapot", """
...KKKK...
..KNNNNK..
.KNNNNNNKK
KNNNNNNNNK
KKNNNNNNK.
.KKKKKKK..
""")

_S("pearl", """
.CCC.
CCWCC
CWWCC
CCCCC
.CCC.
""")

_S("fish", """
...KKKK.
K.KbbbbK
KKbbbbbb
...KKKK.
""", """
...KKKK.
KKKbbbbK
.KKbbbbb
...KKKK.
""", fps=6)

_S("hall", """
......KKKKKKK......
....KKrrrrrrrKK....
..KKrrrrrrrrrrrKK..
.KrrrrrrrrrrrrrrrK.
KKKKKKKKKKKKKKKKKKK
.RPPPPRPPPPPRPPPPR.
.RPPPPRPPPPPRPPPPR.
.RPPPPRPPPPPRPPPPR.
.RRRRRRRRRRRRRRRRR.
""")

_S("pearl_big", """
..CCCC..
.CCCCCC.
CCWWCCCC
CWWCCCCC
CWCCCCCC
CCCCCCCC
.CCCCCC.
..CCCC..
""")

_S("bubble", """
.b.
bWb
.b.
""")

# ---------- 换色变体：同一字符画，换调色板 ----------
VARIANTS = {
    "apple_old": ("apple", {"R": "N", "g": "n"}),
    "ding_shiny": ("ding", {"E": "y", "e": "Y"}),
}

_sprite_cache = {}


def sprite_img(name, frame=0):
    """取道具当前帧的 RGBA 图（锚点：底边中点，由渲染器负责摆放）。"""
    base, pal = VARIANTS.get(name, (name, {}))
    spec = SPRITES[base]
    frame %= len(spec["frames"])
    key = (name, frame)
    im = _sprite_cache.get(key)
    if im is None:
        rows = spec["frames"][frame]
        im = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
        px = im.load()
        for y, ln in enumerate(rows):
            for x, ch in enumerate(ln):
                if ch != ".":
                    px[x, y] = rgb(pal.get(ch, ch)) + (255,)
        _sprite_cache[key] = im
    return im


def draw_clock(img, x, y, t, r=7):
    """时钟：分针 1.5 秒转一圈，用来表示时间飞逝。"""
    d = ImageDraw.Draw(img)
    d.ellipse([x - r, y - r, x + r, y + r], fill=rgb("P"), outline=rgb("K"))
    for dx, dy in ((0, -r + 1), (r - 1, 0), (0, r - 1), (-r + 1, 0)):
        d.point((x + dx, y + dy), fill=rgb("K"))
    for ang, ln, col in ((t * 240, r - 2, "K"), (t * 240 / 12, r - 4, "R")):
        a = math.radians(ang - 90)
        d.line([(x, y), (x + ln * math.cos(a), y + ln * math.sin(a))], fill=rgb(col))
