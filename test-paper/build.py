# -*- coding: utf-8 -*-
"""入口：渲染剪纸小人动画。用法和 test-food 一致：
  python build.py            每帧出预览帧（缩小到 540×960），生成 out/index.html
  python build.py --stills   关键帧静图 out/peek/
  python build.py --video    另外导出 1080×1920 无声成片 out/剪纸小人.avi
纸纹噪点整段共用一张；每帧渲染耗时会在最后汇报。
"""

import os
import sys
import time

from PIL import Image

import webplayer
from avi import save_avi
from canvas import make_noise
import scene

NAME = "paper_剪纸小人"
FPS = 24
FRAMES = 240                       # 10 秒
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")

STILLS = [("01_全景走路", 1.0), ("03_停下挥手", 5.8), ("04_特写", 9.0)]


def frame_at(t, noise):
    return scene.frame(t, noise)


def small(im):
    return im.resize((540, 960), Image.LANCZOS)


def build():
    os.makedirs(OUT, exist_ok=True)
    noise = make_noise()
    total0 = time.perf_counter()
    worst, times = 0.0, []

    def pics():
        nonlocal worst
        for i in range(FRAMES):
            f0 = time.perf_counter()
            im = frame_at(i / FPS, noise)
            dt = time.perf_counter() - f0
            times.append(dt)
            worst = max(worst, dt)
            yield small(im)

    webplayer.write_episode(NAME, pics(), FPS,
                            [(0, FRAMES, "剪纸小人", "太阳草地，剪纸小人走来、停下挥手")], OUT)
    webplayer.write_index(os.path.join(ROOT, "viewer.html"), OUT)
    print("整段 %d 帧，用时 %.0f 秒；单帧平均 %.2f 秒、最慢 %.2f 秒"
          % (FRAMES, time.perf_counter() - total0, sum(times) / len(times), worst))


def stills():
    os.makedirs(OUT, exist_ok=True)
    noise = make_noise()
    d = os.path.join(OUT, "peek")
    os.makedirs(d, exist_ok=True)
    # 01 / 03 / 04：整帧
    marks = {name: t for name, t in STILLS}
    for name, t in STILLS:
        frame_at(t, noise).save(os.path.join(d, f"{name}.png"))
        print(f"{name}（第 {t} 秒）")
    # 02：走路四个姿势并排（只画小人，放大 2.5 倍）
    import puppet
    from canvas import Paper
    paper = Paper(600, 240)
    for i, name in enumerate(puppet.WALK_CYCLE):
        T = lambda q, i=i: (q[0] + 75 + i * 150, q[1] - 460); T.s = 1.0
        puppet.draw(paper, T, puppet.POSES[name], ("open", 0.0))
    paper.render("#BDE4F2", noise, out=(1500, 600)).save(os.path.join(d, "02_走路四个姿势.png"))
    print("02_走路四个姿势")
    # 05：站立大图（纯色背景，放大 2.5 倍）
    paper = Paper(210, 240)
    T = lambda q: (q[0] + 105, q[1] - 470 + 10); T.s = 1.0
    puppet.draw(paper, T, puppet.POSES["站立"], ("open", 0.0))
    paper.render("#BDE4F2", noise, out=(525, 600)).save(os.path.join(d, "05_小人站立大图.png"))
    print("05_小人站立大图")


def video():
    os.makedirs(OUT, exist_ok=True)
    noise = make_noise()

    def frames():
        for i in range(FRAMES):
            yield frame_at(i / FPS, noise)

    n, size = save_avi(frames(), os.path.join(OUT, NAME + ".avi"), FPS)
    print(f"成片 {NAME}.avi：{n} 帧, {size / 1e6:.0f} MB")


def main():
    args = sys.argv[1:]
    if "--stills" in args:
        stills()
    else:
        build()
        if "--video" in args:
            video()


if __name__ == "__main__":
    main()
