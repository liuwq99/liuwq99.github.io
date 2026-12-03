# -*- coding: utf-8 -*-
"""像素风插图生成：高山茶园（日出）+ 珍珠奶茶
逐像素绘制在小网格上，再最近邻放大，保持硬边像素感。
配色与 PPT 主题呼应：茶青绿 / 宣纸暖白 / 朱砂（奶茶吸管）。
"""
import math, os
from PIL import Image

OUT = "像素插图"
os.makedirs(OUT, exist_ok=True)
SC = 8  # 放大倍数

def save(img, name):
    img = img.resize((img.width * SC, img.height * SC), Image.NEAREST)
    img.save(os.path.join(OUT, name))
    print("saved", name, img.size)

# ============ 图 1：高山茶园 · 日出（96 x 64） ============
W, H = 96, 64
SKY = [(253, 246, 220), (251, 235, 192), (248, 223, 166), (245, 212, 148)]  # 黎明天空由浅到暖
SUN, SUN_IN, SUN_RIM = (249, 158, 76), (252, 186, 105), (230, 138, 60)
CLOUD, CLOUD_SH = (255, 255, 255), (232, 238, 240)
MIST = (245, 240, 222)
BIRD = (107, 90, 58)
# 山层：(基线y, 振幅, 相位, 主体色, 茶行深色)
LAYERS = [
    (33, 3, 2.2, (183, 205, 168), (163, 188, 148)),   # 远山
    (40, 4, 0.5, (143, 184, 134), (124, 168, 115)),   # 中山
    (48, 4, 3.0, (103, 155, 99), (86, 127, 83)),      # 近山
    (55, 2, 1.2, (78, 127, 82), (62, 107, 69)),       # 前景
]

img = Image.new("RGB", (W, H))
px = img.load()

def sky_color(y):
    bands = [12, 20, 28, 41]
    for i, b in enumerate(bands):
        if y < b:
            return SKY[i]
    return SKY[-1]

def edge(base, amp, ph, x):
    return base + int(round(amp * math.sin(x / 13.0 + ph)))

edges = [[edge(b, a, p, x) for x in range(W)] for (b, a, p, _, _) in LAYERS]

for y in range(H):
    for x in range(W):
        px[x, y] = sky_color(y)

# 太阳（右上）
sx, sy, r = 72, 14, 6
for y in range(H):
    for x in range(W):
        d = math.hypot(x - sx, y - sy)
        if d <= r:
            px[x, y] = SUN if d > r - 1.6 else SUN_IN

# 云（左上/中上）
def cloud(cx, cy, w):
    for dy, ww in [(0, w - 4), (1, w), (2, w - 6)]:
        for dx in range(ww):
            x, y = cx + dx, cy + dy
            if 0 <= x < W and 0 <= y < H:
                px[x, y] = CLOUD if dy < 2 else CLOUD_SH
cloud(8, 8, 14)
cloud(34, 12, 12)
cloud(56, 6, 10)

# 飞鸟
for bx, by in [(22, 10), (27, 13)]:
    px[bx, by] = BIRD; px[bx + 1, by - 1] = BIRD; px[bx + 2, by] = BIRD

# 山层（后层先画，前层覆盖；茶行沿等高线走）
for li, (base, amp, ph, col, rowcol) in enumerate(LAYERS):
    e = edges[li]
    for y in range(H):
        for x in range(W):
            if y >= e[x]:
                if (y - e[x]) % 3 == 1:
                    px[x, y] = rowcol  # 茶行
                else:
                    px[x, y] = col

# 前景茶丛点（暗色散点）
e4 = edges[3]
for y in range(H):
    for x in range(W):
        if y > e4[x] + 1 and (x * 7 + y * 13) % 19 == 0:
            px[x, y] = (53, 96, 60)

save(img, "高山茶园.png")

# ============ 图 2：珍珠奶茶（64 x 64，透明背景） ============
N = 64
img2 = Image.new("RGBA", (N, N), (0, 0, 0, 0))
p2 = img2.load()
CX = 32
OUTL = (58, 42, 34, 255)          # 杯身描边
TEA = [(227, 200, 154, 255), (213, 176, 131, 255), (196, 154, 108, 255), (179, 133, 92, 255)]
FOAM = (236, 217, 180, 255)
RIM = (228, 207, 172, 255)
SHINE = (242, 224, 192, 255)
PEARL, PEARL_HI = (74, 46, 36, 255), (122, 83, 64, 255)
STRAW, STRAW_L, STRAW_D = (217, 108, 108, 255), (246, 227, 218, 255), (180, 74, 74, 255)

def half_w(y):
    t = (y - 14) / 42.0
    return 17 - 5 * t

# 杯身 + 茶体（内芯到 y55，y56 留给底边描边）
for y in range(14, 56):
    hw = half_w(y)
    for x in range(N):
        d = abs(x - CX)
        if d > hw:
            continue
        if d > hw - 1.4:
            p2[x, y] = OUTL
        elif y <= 16:
            p2[x, y] = FOAM
        else:
            band = 0 if y < 26 else 1 if y < 36 else 2 if y < 46 else 3
            p2[x, y] = TEA[band]

# 杯口封膜
for x in range(CX - 19, CX + 20):
    p2[x, 11] = OUTL
    p2[x, 12] = RIM
    p2[x, 13] = OUTL

# 玻璃高光
for y in range(18, 52):
    p2[CX - 12, y] = SHINE
    p2[CX - 11, y] = SHINE

# 珍珠（方块珍珠，三排金字塔，排间留缝隙；先画珍珠再画底边）
pearls = [(21, 52), (29, 52), (37, 52),
          (25, 47), (33, 47),
          (29, 43)]
for (qx, qy) in pearls:
    for dy in range(4):
        for dx in range(4):
            p2[qx + dx, qy + dy] = PEARL
    p2[qx, qy] = PEARL_HI
    p2[qx + 1, qy] = PEARL_HI
    p2[qx, qy + 1] = PEARL_HI

# 杯底描边（封住杯口下沿）
for x in range(N):
    if abs(x - CX) <= half_w(56) + 0.2:
        p2[x, 56] = OUTL

# 吸管（右上，朱砂粉斜插）
for y in range(1, 12):
    xc = 44 - int((11 - y) * 0.5)
    for dx in range(-1, 2):
        x = xc + dx
        c = STRAW_L if (y % 4 >= 2 and dx == -1) else (STRAW if dx == 0 else STRAW_D)
        p2[x, y] = c

save(img2, "珍珠奶茶.png")
print("ALL DONE")
