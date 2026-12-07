# -*- coding: utf-8 -*-
"""第一组里三张"大地图"场景（01 源远流长 / 02 连绵不绝 / 03 博大精深）的生成脚本。

规则的地形（山脉、河道、海底）用代码画比手敲省事，画完存成普通字符画。
注意：运行会覆盖 scenes/ 下的这三个场景文件；如果手改过它们，先别运行。
一般的小场景不需要脚本，直接手写 JSON 即可（参见 04、05）。"""
import json
import math
import os

OUT = r"F:/test-chengyu/pixel-kit/scenes"
os.makedirs(OUT, exist_ok=True)


def dump(name, obj):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as fp:
        json.dump(obj, fp, ensure_ascii=False, indent=1)
    print("wrote", name)


def drift(x0, x1, y0, y1, t0, t1, **kw):
    return [dict(t=t0, x=x0, y=y0, **kw), dict(t=t1, x=x1, y=y1)]


DAY = [{"t": 0, "top": "#7fb6df", "bottom": "#eaf1da"}]

# ================= 01 源远流长：一幅比屏幕长一倍的长卷 =================
COLS, ROWS = 27, 98
g = [["."] * COLS for _ in range(ROWS)]


def layer(peaks, slope, base, fill, outline):
    """一层山：每列最高的瓦片画成描边，下面平涂。peaks: [(峰顶列, 峰顶行, 雪顶行数)]"""
    tops = [math.ceil(min([top + abs(c - pc) / slope for pc, top, _ in peaks] + [base + 1])) for c in range(COLS)]
    for c, r0 in enumerate(tops):
        if r0 <= base:
            for r in range(r0, base + 1):
                g[r][c] = fill
            g[r0][c] = outline
    for pc, top, snow in peaks:
        for c in range(COLS):
            if abs(c - pc) <= snow * slope and tops[c] <= math.ceil(top) + 1:
                for r in range(tops[c], min(tops[c] + 2, base + 1)):
                    g[r][c] = "*"


layer([(1, 13, 0), (10, 12, 0), (21, 11, 0), (26, 13, 0)], 1.0, 23, "A", "a")   # 远山
layer([(5, 17, 1), (16, 10, 3), (25, 15, 1)], 1.5, 23, "^", "v")                 # 近山，中间最高
for r in range(24, ROWS):  # 山脚以下是草地
    for c in range(COLS):
        if g[r][c] == ".":
            g[r][c] = ","
g[20][17] = ":"  # 山腰的洞口（小拱形），水从这里出来
g[21][16:19] = ":::"
g[22][17] = "~"
ctrl = [(23, 17.5), (28, 17.5), (36, 15), (46, 12.5), (56, 12.5), (66, 15), (74, 17), (82, 14), (90, 11), (97, 9)]


def center(row):
    for (r0, c0), (r1, c1) in zip(ctrl, ctrl[1:]):
        if r0 <= row <= r1:
            return c0 + (c1 - c0) * (row - r0) / (r1 - r0)
    return ctrl[-1][1]


for r in range(23, ROWS):  # 河道：越往下游越宽，两岸垫一圈土
    c, hw = center(r), 0.6 + (r - 23) / (97 - 23) * 2.9
    lo, hi = round(c - hw), round(c + hw) - 1
    for x in range(lo, hi + 1):
        g[r][x] = "~"
    for x in (lo - 1, hi + 1):
        if g[r][x] in ",^v":
            g[r][x] = "#"

boat, boater = [], []
for k in range(12):  # 小舟顺流而下：t=2.0 出发，t=8.5 到今天
    row = 24 + 57 * k / 11
    t, x, y = round(2 + 6.5 * k / 11, 2), round(center(row) * 8), round(row * 8)
    boat.append({"t": t, "x": x, "y": y})
    boater.append({"t": t, "x": x + 10, "y": y - 8})
boat.insert(0, {"t": 0, "x": boat[0]["x"], "y": boat[0]["y"], "visible": False})
boater.insert(0, {"t": 0, "x": boat[0]["x"] + 10, "y": boat[0]["y"] - 8, "visible": False})
boat[1]["visible"] = True
boater[1].update(visible=True, pose="sit")

G, B, R = "gold", "blue", "red"
dump("01_源远流长.json", {
    "pinyin": "yuán yuǎn liú cháng",
    "title_parts": [["源", G], ["远", G], ["流", B], ["长", B]],
    "shots": [
        {
            "dur": 10.5, "map": ["".join(r) for r in g], "bg": DAY,
            "camera": [{"t": 2.0, "x": 0, "y": 0}, {"t": 8.5, "x": 0, "y": 400}],
            "entities": [
                {"sprite": "cloud", "keys": drift(40, 190, 26, 26, 0, 10.5)},
                {"sprite": "droplet", "keys": [{"t": 0, "x": 140, "y": 180, "anim": "bob"}]},
                {"sprite": "ding", "scale": 2, "label": "商周·鼎", "keys": [{"t": 0, "x": 68, "y": 272}]},
                {"sprite": "tree", "scale": 2, "keys": [{"t": 0, "x": 28, "y": 232}]},
                {"sprite": "tree", "scale": 2, "keys": [{"t": 0, "x": 188, "y": 296}]},
                {"sprite": "wall", "scale": 2, "label": "秦汉·长城", "keys": [{"t": 0, "x": 184, "y": 400}]},
                {"sprite": "tree", "scale": 2, "keys": [{"t": 0, "x": 20, "y": 360}]},
                {"sprite": "tree", "scale": 2, "keys": [{"t": 0, "x": 196, "y": 448}]},
                {"sprite": "tree", "scale": 2, "keys": [{"t": 0, "x": 176, "y": 560}]},
                {"sprite": "pagoda", "scale": 2, "label": "唐宋·塔", "keys": [{"t": 0, "x": 40, "y": 496}]},
                {"sprite": "tree", "scale": 2, "keys": [{"t": 0, "x": 32, "y": 576}]},
                {"sprite": "tree", "scale": 2, "keys": [{"t": 0, "x": 168, "y": 608}]},
                {"sprite": "boat", "scale": 2, "keys": boat},
                {"actor": "stick", "keys": boater},
                {"sprite": "tower", "scale": 2, "keys": [{"t": 0, "x": 28, "y": 664}]},
                {"sprite": "tower", "scale": 2, "keys": [{"t": 0, "x": 66, "y": 672}]},
                {"sprite": "tower", "scale": 2, "keys": [{"t": 0, "x": 230, "y": 672}]},
                {"sprite": "hall", "scale": 2, "label": "明清·宫殿", "keys": [{"t": 0, "x": 190, "y": 664}]},
                {"sprite": "tree", "scale": 2, "keys": [{"t": 0, "x": 24, "y": 720}]},
                {"actor": "stick", "keys": [{"t": 0, "x": 156, "y": 664, "flip": True}, {"t": 8.4, "anim": "wave"}]},
            ],
            "fx": [
                {"fx": "arrow", "t": [0.4, 2.2], "from": [176, 172], "to": [158, 172], "label": "源头", "at": [198, 172]},
                {"fx": "text", "t": [8.6, 10.5], "xy": [46, 612], "parts": [["流了五千年", B]]},
            ],
            "captions": [
                {"t": [0.2, 2.0], "text": "源头，在很远很远的山里"},
                {"t": [2.0, 4.0], "text": "一条大河，从山里出发"},
                {"t": [4.0, 6.0], "text": "流过商周的鼎、秦汉的长城…"},
                {"t": [6.0, 8.2], "text": "又流过唐宋的塔、明清的宫殿…"},
                {"t": [8.2, 10.5], "text": "一直流到今天——这就叫源远流长"},
            ],
        },
        {
            "type": "card", "dur": 5.5, "pinyin": "yuán yuǎn liú cháng",
            "head": [["源", G], ["远", G], ["流", B], ["长", B]],
            "rows": [{"left": "源远", "right": "源头在很远的地方"}, {"left": "流长", "right": "水流绵延，很长很长"}],
            "meaning": "源头远，水流长。比喻历史悠久。",
            "tip": "辨析：源远流长重在「有源头、历史悠久」；连绵不绝重在「中间不断开」。",
            "example": "中尼两国友好关系的历史源远流长。",
        },
    ],
})

# ================= 02 连绵不绝：一条望不到头的山脉（镜头横向卷动） =================
COLS, ROWS = 120, 48
near = [(6, 18), (15, 16), (23, 19), (32, 16), (41, 18), (49, 16), (58, 19), (66, 16),
        (75, 18), (83, 16), (92, 19), (100, 16), (109, 18), (117, 16)]
far = [(pc + 4, top - 3) for pc, top in near]  # 远山错开半个身位，颜色更淡
rows = []
for r in range(ROWS):
    ln = ""
    for c in range(COLS):
        rf = math.ceil(min([top + abs(c - pc) for pc, top in far] + [32]))
        rn = math.ceil(min([top + abs(c - pc) for pc, top in near] + [32]))  # 山脊线：相邻山峰在谷底相连
        snow = min(abs(c - pc) for pc, top in near if top <= 16) <= 2
        # 近山盖住远山：近山山脊以下一律用近山的字符，保证山脊（v / *）连续不断
        if r < rn:
            ln += "." if r < rf else "a" if r == rf else "A"
        else:
            ln += "*" if r <= rn + 1 and snow else "v" if r == rn else "^" if r <= rn + 3 else "f"
    rows.append(ln)

birds = [{"sprite": "bird", "keys": drift(60 + 190 * i, 30 + 190 * i, 18 + 6 * (i % 3), 14 + 6 * (i % 3), 0, 10.5)}
         for i in range(6)]
clouds = [{"sprite": "cloud", "keys": drift(120 + 230 * i, 100 + 230 * i, 122, 122, 0, 10.5)} for i in range(4)]
dump("02_连绵不绝.json", {
    "pinyin": "lián mián bù jué",
    "title_parts": [["连", G], ["绵", G], ["不", "ink"], ["绝", R]],
    "shots": [
        {
            "dur": 10.5, "map": rows, "bg": DAY, "solid": "v*",
            "camera": [{"t": 0, "x": 0, "y": 0}, {"t": 9.5, "x": 744, "y": 0}],
            "entities": clouds + birds + [
                {"actor": "stick", "ground": True, "auto_flip": True, "keys": [
                    {"t": 0, "x": 70, "y": 0, "anim": "run"},
                    {"t": 9.5, "x": 814, "anim": None, "pose": "point"}]},
            ],
            "captions": [
                {"t": [0.2, 2.2], "text": "翻过一座山…"},
                {"t": [2.2, 4.2], "text": "还有一座！"},
                {"t": [4.2, 6.2], "text": "再翻过去，还有一座！"},
                {"t": [6.2, 9.0], "text": "一座连着一座，望不到头"},
                {"t": [9.0, 10.5], "text": "中间没有断开——连绵不绝"},
            ],
        },
        {
            "type": "card", "dur": 5.5, "pinyin": "lián mián bù jué",
            "head": [["连", G], ["绵", G], ["不", "ink"], ["绝", R]],
            "rows": [{"left": "连绵", "right": "山峰一座连着一座"}, {"left": "不绝", "right": "绝：断。没有中断"}],
            "meaning": "连续而不中断。",
            "tip": "辨析：连绵不绝强调「不断开」，常说山峦、秋雨、战火；源远流长强调「历史悠久」。",
            "example": "连绵不绝的山峦，一眼望不到头。",
        },
    ],
})

# ================= 03 博大精深：先看海面有多宽，再潜下去看有多深 =================
COLS, ROWS = 27, 96
SKY = 20  # 天空占 0-19 行，海平面在第 20 行（刚好露出在标题栏下面）
rows = []
for r in range(ROWS):
    ln = ""
    for c in range(COLS):
        if r < SKY:
            ln += "."
        elif c < 5 and r < SKY + 3:  # 左上角一小块石头岸
            ln += "," if r == SKY else "s"
        else:
            ln += "~" if r < 50 else "=" if r < 76 else "-"
    rows.append(ln)

dump("03_博大精深.json", {
    "pinyin": "bó dà jīng shēn",
    "title_parts": [["博", B], ["大", B], ["精", R], ["深", R]],
    "shots": [
        {
            "dur": 10.0, "map": rows, "bg": DAY,
            "camera": [{"t": 3.4, "x": 0, "y": 0}, {"t": 9.8, "x": 0, "y": 384}],
            "entities": [
                {"sprite": "sun", "scale": 2, "keys": [{"t": 0, "x": 176, "y": 136}]},
                {"sprite": "cloud", "keys": drift(-20, 236, 150, 150, 0, 10)},
                {"actor": "stick", "auto_flip": True, "keys": [
                    {"t": 0, "x": 22, "y": 160, "pose": "point_fwd"},
                    {"t": 2.8, "pose": "stand"},
                    {"t": 3.2, "x": 50, "y": 160, "anim": "run"},
                    {"t": 3.9, "x": 72, "y": 176, "anim": None, "rot": 180, "pose": "stand"},
                    {"t": 4.6, "x": 120, "y": 220, "anim": "run"},
                    {"t": 9.8, "x": 120, "y": 560}]},
                {"sprite": "fish", "auto_flip": True, "keys": drift(260, -30, 270, 278, 0, 9)},
                {"sprite": "fish", "auto_flip": True, "keys": drift(-30, 260, 320, 312, 0.5, 9.5)},
                {"sprite": "fish", "auto_flip": True, "keys": drift(-30, 260, 366, 372, 3, 9.8)},
                {"sprite": "fish", "auto_flip": True, "keys": drift(260, -30, 492, 484, 4, 9.8)},
                {"sprite": "scroll", "label": "学问", "keys": [{"t": 0, "x": 70, "y": 420, "anim": "bob"}]},
                {"sprite": "book", "label": "思想", "keys": [{"t": 0, "x": 168, "y": 496, "anim": "bob"}]},
                {"sprite": "pearl", "label": "智慧", "keys": [{"t": 0, "x": 110, "y": 580, "anim": "bob"}]},
                {"sprite": "pearl_big", "scale": 2, "keys": [{"t": 0, "x": 120, "y": 612}]},
                {"sprite": "bubble", "keys": drift(104, 100, 660, 320, 0, 10)},
                {"sprite": "bubble", "keys": drift(136, 140, 720, 380, 2, 10)},
                {"sprite": "bubble", "keys": drift(160, 156, 640, 300, 4, 10)},
                {"sprite": "bubble", "keys": drift(84, 80, 580, 240, 1, 10)},
            ],
            "fx": [
                {"fx": "arrow", "t": [0.6, 3.3], "from": [64, 178], "to": [208, 178], "both": True, "label": "博 · 大", "at": [136, 198]},
                {"fx": "arrow", "t": [4.6, 10.0], "from": [86, 224], "to": [86, 720], "color": "red", "grow": 1.2},
                {"fx": "text", "t": [4.6, 10.0], "xy": [62, 330], "parts": [["精 · 深", R]], "box": 0},
                {"fx": "text", "t": [4.6, 10.0], "xy": [62, 500], "parts": [["精 · 深", R]], "box": 0},
                {"fx": "text", "t": [3.4, 10.0], "xy": [34, 276], "parts": [["−10 米", "paper"]], "box": 0},
                {"fx": "text", "t": [3.4, 10.0], "xy": [40, 420], "parts": [["−1,000 米", "paper"]], "box": 0},
                {"fx": "text", "t": [3.4, 10.0], "xy": [42, 564], "parts": [["−10,000 米", "paper"]], "box": 0},
                {"fx": "text", "t": [3.4, 10.0], "xy": [130, 724], "parts": [["还在往下……", "paper"]], "box": 0},
            ] + [{"fx": "twinkle", "t": [6.4, 10.0], "xy": [x, y]} for x, y in ((96, 592), (146, 600), (138, 628), (104, 630))],
            "captions": [
                {"t": [0.2, 3.2], "text": "学海——好宽、好大（博）"},
                {"t": [3.4, 5.4], "text": "潜下去看看…"},
                {"t": [5.4, 7.6], "text": "一千米了，还没到底！"},
                {"t": [7.6, 10.0], "text": "又广又深——博大精深"},
            ],
        },
        {
            "type": "card", "dur": 5.5, "pinyin": "bó dà jīng shēn",
            "head": [["博", B], ["大", B], ["精", R], ["深", R]],
            "rows": [{"left": "博大", "right": "又广又宽"}, {"left": "精深", "right": "又精湛、又深刻"}],
            "meaning": "形容学识、思想、理论等广博丰富、精湛深刻。",
            "tip": "常见搭配：中华文化博大精深。说「宽 + 深」两方面都很厉害。",
            "example": "中国茶种类繁多，中国茶文化博大精深。",
        },
    ],
})
