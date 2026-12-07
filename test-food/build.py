# -*- coding: utf-8 -*-
"""把每种食物各渲染一版。用法：
  python build.py            每种食物出预览帧，生成 out/index.html（页签切换食物，双击打开）
  python build.py --stills   只出关键帧静图，存在 out/peek/<食物版>/
  python build.py --video    另外出成片：<食物版>.avi，1080x1920，无声
  python build.py 热干面     只处理这一种食物（名字见 foods.FOODS）

一版就是一个"作品"：名字、关键帧和 scene() 由 story.make_piece(食物名) 生成。
"""
import os
import sys
import time

from PIL import Image

import webplayer
from engine import save_avi
import foods
import story

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
PIECES = [story.make_piece(k) for k in foods.FOODS]


def stills(piece, scale=5):
    """关键帧静图，5 倍图（和成片一样的清晰度）。"""
    scene = piece.scene()
    d = os.path.join(OUT, "peek", webplayer.episode_id(piece.NAME))
    os.makedirs(d, exist_ok=True)
    pics = []
    for name, t in piece.STILLS:
        im = scene.frame_at(t, scale)
        im.save(os.path.join(d, f"{name}.png"))
        pics.append((name, im.resize((216, 216 * im.height // im.width), Image.LANCZOS)))
    rows = sorted({name[:2] for name, _ in pics})  # 再拼一张总览图：一行一个镜头
    cols = max(sum(1 for name, _ in pics if name.startswith(r)) for r in rows)
    sheet = Image.new("RGB", (222 * cols, 390 * len(rows)), (60, 60, 60))
    used = {}
    for name, im in pics:
        k = used.get(name[:2], 0)
        sheet.paste(im, (k * 222, rows.index(name[:2]) * 390))
        used[name[:2]] = k + 1
    sheet.save(os.path.join(d, "00_总览.png"))
    print(f"{piece.NAME}：{len(piece.STILLS)} 张关键帧静图 → {d}")


def build(piece, video):
    t0 = time.time()
    scene = piece.scene()
    total = sum(n for _, n, _, _ in scene.bounds())
    print(f"{piece.NAME}: {len(scene.shots)} 个镜头, {total} 帧, {total / scene.fps:.1f} 秒")
    webplayer.write_episode(piece.NAME, scene.iter_frames(2), scene.fps, scene.bounds(), OUT)
    if video:
        n, size = save_avi(scene.iter_frames(5), os.path.join(OUT, piece.NAME + ".avi"), scene.fps)
        print(f"  成片 {piece.NAME}.avi：{n} 帧, {size / 1e6:.0f} MB")
    print(f"  用时 {time.time() - t0:.0f} 秒")


def main():
    args = sys.argv[1:]
    names = [a for a in args if not a.startswith("--")]
    # 名字可以是完整的作品名（food_一百亿_热干面），也可以就写食物名（热干面）
    pieces = [p for p in PIECES if not names
              or any(n == p.NAME or (n in foods.FOODS and f"_{n}" in p.NAME) or p.NAME.endswith(n)
                     for n in names)]
    if not pieces:
        sys.exit(f"没有叫 {names} 的食物版本，可选：{[p.NAME for p in PIECES]}")
    os.makedirs(OUT, exist_ok=True)
    if "--stills" in args:
        for p in pieces:
            stills(p)
        return
    for p in pieces:
        build(p, "--video" in args)
    webplayer.write_index(os.path.join(ROOT, "viewer.html"), OUT)


if __name__ == "__main__":
    main()
