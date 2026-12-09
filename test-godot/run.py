# -*- coding: utf-8 -*-
"""一键运行 Godot 导出测试。

  python run.py         导出视频 out/test.avi
  python run.py --png   改为导出 PNG 帧序列到 out/frames/，并检查每一帧是否都在变化

Godot 引擎放在 engine/ 目录下，下载方法见 README。
脚本先用无界面模式导入素材，再用导出模式运行项目。
导出结果放在 out/，不在 project/ 里面：项目文件夹里的图片都会被引擎当作素材导入。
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
    """找到引擎程序。优先用带控制台窗口的版本，这样能看到引擎的输出。"""
    exes = (glob.glob(os.path.join(ROOT, "engine", "*console.exe"))
            + glob.glob(os.path.join(ROOT, "engine", "Godot_v*win64.exe")))
    if not exes:
        sys.exit("engine/ 目录下没有找到 Godot，请按 README 的说明下载。")
    return exes[0]


def run(exe, *args):
    print(">", os.path.basename(exe), "--path", "project", *args, flush=True)
    return subprocess.run([exe, "--path", PROJECT, *args]).returncode


def report(path):
    """导出之后数一数结果。"""
    if path.endswith(".avi"):
        print("视频：%s（%.1f MB）" % (path, os.path.getsize(path) / 1e6))
        return
    frames = sorted(glob.glob(path[:-4] + "*.png"))
    print("帧数：%d，约 %.1f 秒" % (len(frames), len(frames) / FPS))
    same, prev = 0, None
    from PIL import Image, ImageChops
    for f in frames:
        im = Image.open(f).convert("RGB")
        if prev is not None and not ImageChops.difference(prev, im).getbbox():
            same += 1
        prev = im
    print("和前一帧完全相同的帧：%d（这个场景一直在动，正常只有最后一帧）" % same)


def main():
    exe = engine()
    if run(exe, "--headless", "--import") != 0:
        sys.exit("素材导入失败")
    os.makedirs(OUT, exist_ok=True)
    if "--png" in sys.argv[1:]:
        path = os.path.join(OUT, "frames", "frame.png")  # PNG 序列：每帧一个文件，文件名带编号
    else:
        path = os.path.join(OUT, "test.avi")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # 命令行导出时，项目文件里的导出帧率不生效，所以在这里显式指定。
    code = run(exe, "--fixed-fps", str(FPS), "--write-movie", path)
    print("退出码：%d" % code)
    if code == 0:
        report(path)


if __name__ == "__main__":
    main()
