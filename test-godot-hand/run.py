# -*- coding: utf-8 -*-
"""一键运行手部测试。用法和 test-godot 相同：

  python run.py         导出视频 out/hand.avi
  python run.py --png   导出 PNG 帧序列到 out/frames/，并统计重复帧
"""
import glob
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.join(ROOT, "project")
OUT = os.path.join(ROOT, "out")
FPS = 24


def engine():
    """引擎不在本文件夹时，借用 test-godot 里已下载的那份。"""
    here = glob.glob(os.path.join(ROOT, "engine", "*console.exe")) or glob.glob(os.path.join(ROOT, "engine", "Godot_v*win64.exe"))
    if here:
        return here[0]
    other = os.path.join(ROOT, "..", "test-godot", "engine")
    exes = glob.glob(os.path.join(other, "*console.exe")) or glob.glob(os.path.join(other, "Godot_v*win64.exe"))
    if not exes:
        sys.exit("没有找到 Godot，请先按 test-godot/README.md 下载引擎。")
    return exes[0]


def run(exe, *args):
    print(">", os.path.basename(exe), "--path", "project", *args, flush=True)
    return subprocess.run([exe, "--path", PROJECT, *args]).returncode


def report(path):
    if path.endswith(".avi"):
        print("视频：%s（%.1f MB）" % (path, os.path.getsize(path) / 1e6))
        return
    from PIL import Image, ImageChops
    frames = sorted(glob.glob(path[:-4] + "*.png"))
    print("帧数：%d，约 %.1f 秒" % (len(frames), len(frames) / FPS))
    same, prev = 0, None
    for f in frames:
        im = Image.open(f).convert("RGB")
        if prev is not None and not ImageChops.difference(prev, im).getbbox():
            same += 1
        prev = im
    print("和前一帧完全相同的帧：%d" % same)


def main():
    exe = engine()
    if run(exe, "--headless", "--import") != 0:
        sys.exit("素材导入失败")
    os.makedirs(OUT, exist_ok=True)
    # 4 秒动画；--quit-after 按帧数在动画结束后退出进程（这是 Godot 文档推荐的做法）
    frames = 4 * FPS + 1
    if "--png" in sys.argv[1:]:
        path = os.path.join(OUT, "frames", "frame.png")
        os.makedirs(os.path.dirname(path), exist_ok=True)
    else:
        path = os.path.join(OUT, "hand.avi")
    code = run(exe, "--fixed-fps", str(FPS), "--quit-after", str(frames), "--write-movie", path)
    print("退出码：%d" % code)
    if code == 0:
        report(path)


if __name__ == "__main__":
    main()
