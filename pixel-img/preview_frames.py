# -*- coding: utf-8 -*-
"""帧预览：从 runner.html 提取 FRAMES 帧图，渲染成对比图，便于调整跑步姿势。
运行：python preview_frames.py，输出 帧预览.png
"""
import json, re
from PIL import Image

SRC = "runner.html"
OUT = "帧预览.png"
SC = 12

# 与 runner.html 中 PAL 保持一致（HEX 转 RGB 元组）
PAL = {
    ".": None,
    "K": (58, 42, 34),   # 描边
    "H": (90, 64, 48),   # 头发
    "S": (240, 200, 160),# 皮肤
    "T": (103, 155, 99), # 上衣·茶青绿
    "t": (86, 127, 83),  # 上衣暗部
    "P": (63, 74, 95),   # 裤子
    "W": (245, 242, 234),# 鞋面
    "w": (201, 194, 180),# 鞋底
}
SKY = (253, 243, 214)
ROAD = (74, 68, 64)
BG = (250, 243, 227)
GROUND_ROWS = 4  # 帧图下方补的路面条，模拟脚踩地面

html = open(SRC, encoding="utf-8").read()
m = re.search(r"const FRAMES = (\[.*?\n\s*\]);", html, re.S)
frames = json.loads(re.sub(r"//[^\n]*", "", m.group(1)))  # 去掉行内注释再按 JSON 解析

fw, fh = len(frames[0][0]), len(frames[0])
for i, f in enumerate(frames):
    assert len(f) == fh, f"帧 {i+1} 行数 {len(f)} != {fh}"
    for y, r in enumerate(f):
        assert len(r) == fw, f"帧 {i+1} 第 {y} 行长度 {len(r)} != {fw}"
        assert all(ch in PAL for ch in r), f"帧 {i+1} 第 {y} 行有未知字符"

img = Image.new("RGB", ((fw + 2) * len(frames) * SC, (fh + GROUND_ROWS + 2) * SC), BG)
px = img.load()
for i, f in enumerate(frames):
    ox = (i * (fw + 2) + 2) * SC
    oy = 2 * SC
    for y in range(fh + GROUND_ROWS):
        for x in range(fw):
            if y >= fh:
                c = ROAD  # 脚下补路面
            else:
                c = PAL[f[y][x]] or SKY
            for dy in range(SC):
                for dx in range(SC):
                    px[ox + x * SC + dx, oy + y * SC + dy] = c
img.save(OUT)
print("saved", OUT, img.size, f"({len(frames)} 帧)")
