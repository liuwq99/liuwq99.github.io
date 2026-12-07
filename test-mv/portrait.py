# -*- coding: utf-8 -*-
"""特写：一个方块感的像素人（参考"我的世界"那种），整幅自己画的镜头（镜头类型 "art"）。

画面先画在 54x96 的小画布上，再放大 4 倍到 216x384。所以脸上每个"像素"都是方方正正的大块，
边长是成片里的 20 个像素。人物是四分之三侧面：方脑袋的正面对着我们偏左，仍然朝着左边的月亮。

表情用参数控制，见 pose()：
  eye     眼睛睁开多少 0~1：满的是两行高的眼睛，半睁只剩一行，闭上是一条线
  sad     难过的程度 0~1：眉毛内侧抬起来，嘴角往下
  tear    眼泪：小于 0 是眼眶里的水光，0~1 从眼角滑到下巴，1 之后挂着、掉下去
  ember   烟头的火 0~1
  hand    夹烟的手：0 举在嘴边，1 放下

镜头 3 和镜头 4 是连续的一镜。T 是这一镜开拍以来的秒数，时间线写在 pose() 里。"""

import math

from PIL import Image, ImageDraw

from assets import _hash, rgb
from engine import art, draw_smoke, smoke_points
from night import BAYER, _ramp

W, H = 216, 384
SW, SH, K, DY = 54, 96, 4, 3   # 小画布的宽、高，放大的倍数；画完整体往下挪 DY 行，让头顶离抖音的顶栏远一点
BH = SH + DY                # 画的时候画布比成片高 DY 行
PAL = {
    "H": "#141424", "h": "#2e3054", "R": "#50568a",   # 头发：暗、亮、被月光描的边
    "S": "#b9a2c8", "s": "#8f7ba4", "d": "#6a5a84",   # 肤色：亮、暗、更暗
    "B": "#1a1626", "W": "#e8e6f0", "I": "#34305a", "P": "#f4f4ff",   # 线条、眼白、瞳孔、高光
    "G": "#2a2a44", "g": "#7f8cd0",                   # 眼镜框、镜片的反光
    "M": "#4a3652", "L": "#a07a92", "T": "#bcd4ff",   # 嘴、嘴唇、眼泪
    "o": "#262c52", "O": "#343b6a", "x": "#181c3a",   # 卫衣：本色、亮面、褶子
    "y": "#d9a85e", "w": "#e6e2ea", "f": "#ff8a2a", "F": "#ffd36a",   # 滤嘴、烟身、火星、亮的火星
}
WARM = {"S": "#d8a888", "s": "#ad8074", "O": "#4a4270", "o": "#3a3358"}   # 被火光照到时的颜色
SKY = ["#05071c", "#090d2a", "#0d1336", "#121a46"]   # 身后的夜
BLDG = [(0, 10, 34, "#0b0e26"), (9, 21, 24, "#0a0d24"), (35, 47, 28, "#0b0e26"), (46, 54, 19, "#090c22")]  # 对面的楼：x0, x1, 楼顶, 颜色
WIN_COL = ("#5a4022", "#7a5628", "#24345e", "#2e4070")   # 楼上的小窗：暖的、冷的，都不太亮
FACE = (16, 16)   # 脸的正面在画布上的左上角：22x22
TEAR = [(22, 29), (22, 31), (21, 33), (21, 35), (20, 37), (19, 38)]   # 眼泪从下眼皮到下巴的路线
HAIR_TOP = ["HHHHHHHHHHHHHHHHHHHHHH", "HHhHHHHHHHHHHHHHHhHHHH", "HHHHHHHHhHHHHHHHHHHHHH",
            "HhHHHHHHHHHHHHHHHHHHhH", "HHHHHHHHHHHHHHHHHHHHHH", "HHHHSSSSHHHHSSSSSSHHHH"]   # 头顶 5 行 + 额前的碎发
SIDE = ["HHHHHHHH", "HHHhHHHH", "HHHHHHHH", "HhHHHHHH", "HHHHHHHH", "HHHHHHHH", "HHHhHHHH", "HHHHHHHH",
        "HHHHHHHH", "sHHHHHHH", "GGGGGGGH", "sHsSSssH", "sHsSSssH", "sHsssssH", "ssssHHHH", "ssssHHHH",
        "ssssHHHH", "ssssHHHH", "ssssHHHH", "ssssHHHH", "ddddHHHH", "ddddHHHH"]   # 脑袋侧面 8x22：头发、眼镜腿、耳朵
SHOULDERS = ((12, 46, 49), (6, 49, 53), (2, 52, 53))   # 肩膀一级一级斜下去：x0, y, x1


def pose(T):
    """这一镜第 T 秒时的表情。"""
    p = dict(eye=1.0, sad=0.0, tear=-0.3, ember=0.0, hand=0.0)
    p["ember"] = (0.7 + 0.3 * (1 if math.sin(T * 37) > 0 else 0)) if 0.5 <= T < 1.4 else 0.25   # 吸一口时更亮
    if T < 4.2:   # 吐完烟先把手挪开一点，镜头 4 再完全放下
        p["hand"] = min(1.0, max(0.0, (T - 3.2) / 0.6)) * 0.45
    else:
        p["hand"] = 0.45 + 0.55 * min(1.0, (T - 4.2) / 1.0)
        p["ember"] *= max(0.0, 1 - (T - 4.2) / 0.8)   # 手放下，火星也灭了
    for t0, dur in ((2.0, 0.16), (8.2, 0.5)):  # 眨两次眼：一次快的，一次很慢的
        if t0 <= T < t0 + dur:
            p["eye"] = 1 - math.sin((T - t0) / dur * math.pi)
    down = min(1.0, max(0.0, (T - 2.8) / 1.6))   # 眼神慢慢垂下去
    p["eye"] = min(p["eye"], 1 - 0.6 * down)
    p["sad"] = min(1.0, max(0.0, (T - 3.0) / 2.5))   # 眉头内侧抬起来，嘴角往下
    if T >= 5.6:   # 眼眶里先积起水光，再滑到下巴，挂一下，掉下去
        p["tear"] = (-0.3 + (T - 5.6) / 1.2 * 0.25 if T < 6.8 else min(1.0, (T - 6.8) / 1.8) if T < 9.1
                     else min(1.35, 1 + (T - 9.1) / 0.4 * 0.35))
    return p


def _box(im, x0, y0, x1, y1, ch):
    ImageDraw.Draw(im).rectangle([x0, y0, x1, y1], fill=PAL.get(ch, ch))


def _put(im, x, y, rows):
    """把字符画贴到小画布上，'.' 透明。"""
    px = im.load()
    for j, ln in enumerate(rows):
        for i, ch in enumerate(ln):
            if ch != ".":
                px[x + i, y + j] = rgb(PAL[ch])


def _front(P):
    """脸的正面，22x22 的字符画。眼睛、眉毛、嘴按表情变。"""
    g = [list(r) for r in HAIR_TOP] + [["S"] * 22 for _ in range(16)]
    eye = "open" if P["eye"] > 0.75 else "half" if P["eye"] > 0.25 else "shut"

    def span(y, a, b, ch):
        g[y][a:b + 1] = [ch] * (b - a + 1)

    if P["sad"] >= 0.3:   # 难过时眉毛的内侧先抬起来一行
        span(7, 7, 8, "B"), span(7, 13, 14, "B")
    span(8, 2, 8, "B"), span(8, 13, 19, "B")          # 眉毛
    for y in (10, 14):                               # 眼镜框
        span(y, 2, 19, "G")
    for x in (2, 9, 12, 19):
        for y in range(10, 15):
            g[y][x] = "G"
    rows = {"open": ("PIIWWW", "WIIWWW"), "half": ("BBBBBB", "WIIWWW"), "shut": ("SSSSSS", "BBBBBB")}[eye]
    for x0 in (3, 13):                               # 两只眼睛：瞳孔靠左，是朝着左边看
        for dy, ln in enumerate(rows):
            for dx, ch in enumerate(ln):
                g[11 + dy][x0 + dx] = ch
    for y in range(11, 15):                          # 鼻梁
        span(y, 10, 11, "s")
    span(15, 10, 11, "d")
    if P["sad"] >= 0.6:                              # 过一会儿嘴角再往下
        g[16][7] = g[16][14] = "M"
    span(17, 8, 13, "M"), span(18, 8, 13, "L")
    for y in range(6, 21):                             # 挨着侧面的那一列压暗：脑袋是转过去的
        span(y, 20, 21, "s")
    span(20, 0, 3, "s"), span(21, 0, 21, "s")            # 下巴底下的阴影
    return ["".join(r) for r in g]


def _bg(T):
    """身后虚掉的城市：一段夜色，左上角月亮的方向亮一点，对面是几栋黑的方块楼，楼上零星几扇小窗。"""
    im = Image.new("RGB", (SW, BH), SKY[0])
    px = im.load()
    for y in range(BH):
        for x in range(SW):
            glow = max(0.0, 1 - math.hypot(x + 12, y + 14) / 60)   # 月亮在画外左上方
            px[x, y] = _ramp(0.1 + 0.8 * y / SH + 0.5 * glow * glow, SKY, x, y)
    for x0, x1, top, col in BLDG:
        _box(im, x0, top, x1, BH - 1, col)
        for y in range(top + 2, 52, 5):
            for x in range(x0 + 2, x1 - 1, 5):
                if _hash(x, y, 71) < 0.45:
                    im.putpixel((x, y), rgb(WIN_COL[int(_hash(x, y, 72) * 4)]))
    for i in range(6):   # 最高那几扇窗：远处的飞机或楼顶的灯，慢慢闪
        x, y = BLDG[i % 4][0] + 2 + i % 3 * 4, BLDG[i % 4][2]
        if math.sin(T * 1.5 + i * 2) > -0.2:
            im.putpixel((x, y), rgb("#8a94cc"))
    return im


def _body(im):
    """卫衣：方方的身子，肩膀一级一级斜下去，左边被月光照到。"""
    _box(im, 18, 42, 43, im.height - 1, "o")            # 脖子周围到胸口
    for x0, y0, x1 in SHOULDERS:                        # 三级肩膀
        _box(im, x0, y0, x1, im.height - 1, "o")
        _box(im, x0, y0, 27, im.height - 1, "O")        # 左边被月光照到的一列
        _box(im, x0, y0, 16, y0, "R")                   # 肩膀上面被月光描的一道，一级一级往下
    _box(im, 37, 46, 49, im.height - 1, "x"), _box(im, 37, 49, 53, im.height - 1, "x")   # 右边背光
    _box(im, 18, 42, 43, 45, "x")                       # 帽子堆在脖子后面
    for x, y1 in ((14, 72), (46, 78)):                  # 两道竖褶子，靠边上
        _box(im, x, 50, x, y1, "x")
    _box(im, 41, 46, 41, 57, "g")                       # 帽绳：只留右边一根，左边垂着帽绳的地方被夹烟的手占了
    _box(im, 41, 58, 41, 59, "W")


def _head(im, T, P):
    """方脑袋和脖子：正面、侧面、头顶。"""
    _box(im, 27, 38, 35, 45, "s")                       # 脖子
    _box(im, 27, 38, 35, 39, "d")
    _put(im, FACE[0], FACE[1] - 2, ["R" * 12 + "h" * 18, "h" * 14 + "H" * 16])   # 头顶：靠左被月光照到
    _put(im, *FACE, _front(P))
    _put(im, FACE[0] + 22, FACE[1], SIDE)
    gust = math.sin(T * 1.3) + 0.5 * math.sin(T * 2.9 + 1)   # 风：脑后有一绺头发来回摆
    im.putpixel((FACE[0] + 30, FACE[1] + (6 if gust > 0.4 else 7 if gust > -0.4 else 8)), rgb(PAL["H"]))


def _off(P):
    """手从嘴边挪开了几格。最多往下挪 20 格：再往下就进抖音底部的按钮区了。"""
    return -round(P["hand"] * 5), round(P["hand"] * 20)


def _cig(im, P):
    """烟：从嘴角伸下来，前面一小段是实心的黄滤嘴。
    夹烟的那几行烟正好是竖直的，食指和中指从两侧夹住滤嘴和烟身交接的地方，
    烟身从拳头底下伸出一截，火星在最下面。手放下时跟着手一起挪。返回烟头的位置。"""
    dx, dy = _off(P)
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = 23 + dx, 33 + dy, 20 + dx, 49 + dy   # 嘴角 → 烟头
    n = y1 - y0
    for i in range(n + 1):
        x = round(x0 + (x1 - x0) * i / n)
        d.rectangle([x, y0 + i, x + 1, y0 + i], fill=rgb(PAL["y" if i < n * 0.3 else "w"]))
    return x1, y1


def _hand(im, P, tip):
    """举在嘴角前面的手：两根手指从两侧夹住烟，底下是拳头，袖子从拳头右下一直垂到画面底，
    连成一条手臂。手放下时整条手臂一起往下挪。火星亮的时候画在烟头上。返回火星的位置。"""
    dx, dy = _off(P)
    _box(im, 23 + dx, 45 + dy, 30 + dx, im.height - 1, "o")   # 袖子：接着拳头垂下去，在烟身右边
    _box(im, 23 + dx, 45 + dy, 23 + dx, im.height - 1, "O")   # 袖子左缘被月光照到
    _box(im, 16 + dx, 40 + dy, 24 + dx, 44 + dy, "S")         # 拳头
    _box(im, 16 + dx, 42 + dy, 23 + dx, 42 + dy, "s")         # 指节的一道
    _box(im, 20 + dx, 35 + dy, 21 + dx, 39 + dy, "s")         # 中指，烟左边
    _box(im, 24 + dx, 35 + dy, 25 + dx, 39 + dy, "s")         # 食指，烟右边，两指之间的缝正好是烟身的宽度
    _box(im, 19 + dx, 35 + dy, 19 + dx, 39 + dy, "B")         # 手指外缘的描边
    _box(im, 26 + dx, 35 + dy, 26 + dx, 39 + dy, "B")
    _box(im, 20 + dx, 35 + dy, 21 + dx, 35 + dy, "d")         # 指尖
    _box(im, 24 + dx, 35 + dy, 25 + dx, 35 + dy, "d")
    ex, ey = tip
    if P["ember"] > 0.12:   # 火星快灭的时候就不画了，不是一直拖着一点橙
        im.putpixel((ex, ey), rgb(PAL["F" if P["ember"] > 0.6 else "f"]))
        im.putpixel((ex, ey - 1), rgb(PAL["f"]))
    return (ex, ey) if P["ember"] > 0 else None


def _tear(im, P):
    """眼泪：在头的这一层上，跟着头走。"""
    if P["tear"] < 0:   # 眼眶里的水光
        im.putpixel((23, 29), rgb(PAL["W"]))
        if P["tear"] > -0.15:
            im.putpixel((22, 29), rgb(PAL["T"]))
    elif P["tear"] > 0:   # 眼泪顺着脸颊滑下来，到下巴挂一下，再掉下去
        x, y = TEAR[round(min(1.0, P["tear"]) * (len(TEAR) - 1))]
        im.putpixel((x, y + round(max(0.0, P["tear"] - 1) * 60)), rgb(PAL["T"]))


def _warm(im, c, k):
    """火光：烟头附近两三格的肤色往暖里偏，按抖动一块一块地变。范围小，不然整只手都染橙了。"""
    px = im.load()
    for y in range(max(0, c[1] - 6), min(im.height, c[1] + 7)):
        for x in range(max(0, c[0] - 6), min(SW, c[0] + 7)):
            f = k * (1 - math.hypot(x - c[0], y - c[1]) / 7)
            if f > 0.3 and BAYER[y % 4][x % 4] < f * 16:
                for ch, warm in WARM.items():
                    if px[x, y][:3] == rgb(PAL[ch]):
                        px[x, y] = rgb(warm)


def _ease(u):
    """0~1 之间慢起慢落地走完，两头截平。"""
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _shift(im):
    """这一层整体往下挪 DY 行，让头顶离抖音的顶栏远一点。"""
    out = im.crop((0, 0, SW, im.height))
    out.paste(im.crop((0, 0, SW, im.height - DY)), (0, DY))
    return out


def draw(T, frame):
    """这一镜第 T 秒的画面，216x384。

    背景、身子、头、烟、手、烟各是一层。每一层里面都是方块，放大 4 倍；层与层之间按成片的像素上下挪，
    所以低头和呼吸是顺的，不是整块跳。"""
    P = pose(T)
    nod = round(4 * _ease((T - 3.6) / 0.3) + 4 * _ease((T - 9.7) / 0.3))   # 头低下去：眼神垂下去时低一格，眼泪掉了以后再低一格
    bob = round(1.5 + 1.5 * math.sin(T * 2 * math.pi / 4.4))               # 呼吸：肩膀在 3 个像素里慢慢起伏
    body = Image.new("RGBA", (SW, BH + 2))      # 身子多画两行：往上挪的时候画面底下不露缝
    _body(body)
    cig = Image.new("RGBA", (SW, BH))
    tip = _cig(cig, P)
    hand = Image.new("RGBA", (SW, BH + 2))
    ember = _hand(hand, P, tip)
    if ember:
        for layer in (body, hand):
            _warm(layer, ember, P["ember"])
    head = Image.new("RGBA", (SW, BH))
    _head(head, T, P)
    _tear(head, P)
    smoke = Image.new("RGBA", (SW, BH))
    pts = []
    if T < 5.0 + 1.8:   # 烟头自己冒的烟：火星在第 5 秒灭了，已经冒出来的接着飘完
        pts += smoke_points(T, 0, (tip[0], tip[1] - 1), dict(every=0.7, life=1.8, wind=-4, rise=6, sway=1.5, k=0.7, until=5.0))
    if T >= 1.5:   # 吐出来的一口烟：吐到第 3 秒，已经吐出来的接着飘散
        pts += smoke_points(T, 1.5, (23, 33), dict(every=0.14, life=2.6, wind=-9, rise=3, sway=2, k=1.0, until=3.0))
    draw_smoke(smoke, pts, "#c9cde8", "#7a80a8")
    out = Image.new("RGBA", (W, BH * K + 12))  # 下面多留一截：层往下挪的时候不出界，最后裁掉
    out.paste(_shift(_bg(T)).resize((W, BH * K), Image.NEAREST), (0, 0))
    for layer, dy in ((body, bob), (head, nod), (cig, 0), (hand, 0), (smoke, 0)):
        out.alpha_composite(_shift(layer).resize((W, layer.height * K), Image.NEAREST), (0, dy))
    return out.crop((0, 0, W, H)).convert("RGB")


@art("portrait")
def portrait(t, frame, fps, d):
    """镜头里写 "skip": 4 表示接着上一镜的第 4 秒往下演。"""
    return draw(t + d.get("skip", 0), frame)
