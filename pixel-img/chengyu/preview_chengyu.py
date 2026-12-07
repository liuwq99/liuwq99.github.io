# -*- coding: utf-8 -*-
"""帧预览：从 index.html 提取 PAL_* / FRAMES_* 数据，渲染成对比图，便于调整姿势。
运行：python preview_chengyu.py，输出 帧预览.png
"""
import json, re
from PIL import Image

SRC = "index.html"
OUT = "帧预览.png"
SC = 10        # 放大倍数
BG = (250, 243, 227)   # 宣纸底色
GUTTER = 2     # 帧间距（逻辑像素）

html = open(SRC, encoding="utf-8").read()


def strip_comments(s):
    # 去掉行内 // 注释再按 JSON 解析（帧图字符串里不会出现 //）
    return re.sub(r"//[^\n]*", "", s)


# 与 index.html 中 PAL_* 保持一致（直接从页面提取，免去手动同步）
pals = {}
for m in re.finditer(r"const (PAL_\w+) = (\{.*?\n\s*\});", html, re.S):
    pals[m.group(1)] = json.loads(strip_comments(m.group(2)))

# 帧数组按出现顺序提取；PAL 名 = "PAL_" + FRAMES_ 后缀的第一段（FRAMES_BODA_WHALE → PAL_BODA）
framesets = []
for m in re.finditer(r"const (FRAMES_\w+) = (\[.*?\n\s*\]);", html, re.S):
    name = m.group(1)
    data = json.loads(strip_comments(m.group(2)))
    pal_name = "PAL_" + name[len("FRAMES_"):].split("_")[0]
    assert pal_name in pals, f"找不到 {pal_name}（{name} 对应的调色板）"
    framesets.append((name, data, pals[pal_name]))

assert framesets, "没有从 index.html 提取到任何 FRAMES_*"

# 校验：每帧行数一致、行长一致、字符都在对应调色板里
for name, fs, pal in framesets:
    w, h = len(fs[0][0]), len(fs[0])
    for i, f in enumerate(fs):
        assert len(f) == h, f"{name} 帧 {i + 1} 行数 {len(f)} != {h}"
        for j, row in enumerate(f):
            assert len(row) == w, f"{name} 帧 {i + 1} 第 {j + 1} 行长度 {len(row)} != {w}"
            for ch in row:
                assert ch in pal, f"{name} 帧 {i + 1} 第 {j + 1} 行出现调色板外字符 {ch!r}"


def rgb(hx):
    # "#rrggbb" → (r, g, b)
    return tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5))


# 每个帧数组渲染一行，行内各帧并排
rows_img = []
max_w = 0
for name, fs, pal in framesets:
    fw, fh = len(fs[0][0]), len(fs[0])
    row_w = (fw + GUTTER) * len(fs) - GUTTER
    max_w = max(max_w, row_w)
    rows_img.append((fw, fh, fs, pal))

total_h = sum(fh + GUTTER for _, fh, _, _ in rows_img) - GUTTER
img = Image.new("RGB", (max_w * SC, total_h * SC), BG)

y = 0
for fw, fh, fs, pal in rows_img:
    for i, f in enumerate(fs):
        x0 = i * (fw + GUTTER)
        for ry, row in enumerate(f):
            for rx, ch in enumerate(row):
                col = pal.get(ch)
                if not col:
                    continue
                r, g, b = rgb(col)
                for dy in range(SC):
                    for dx in range(SC):
                        img.putpixel((x0 * SC + rx * SC + dx, y * SC + ry * SC + dy), (r, g, b))
    y += fh + GUTTER

img.save(OUT)
print("saved", OUT, img.size, f"({len(framesets)} 组帧图: {', '.join(name for name, _, _ in framesets)})")
