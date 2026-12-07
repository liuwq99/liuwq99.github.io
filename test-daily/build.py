# -*- coding: utf-8 -*-
"""把一期日记渲染成视频。用法：
  python build.py                        渲染 episodes/ 下全部 → out/
  python build.py 2026-12-05             只渲染文件名以它开头的
  python build.py --video                额外导出成片：<名字>.avi，1080x1920，无声
  python build.py --only wake_up,wash    只渲染这几个片段（调试用）
  python build.py --frames --scale 5     另导出 PNG 帧序列（5 倍 = 1080x1920）
  python build.py --catalog              列出全部片段、场景、人物、道具

每一期输出：
  out/index.html            逐帧预览页，双击用浏览器打开：播放 / 暂停、拖进度条、逐帧、放大
  out/web/<名字>/           预览页用的每一帧图片，每期十几 MB
  out/<名字>.gif            低清动图，发给别人快速看
  out/<名字>_镜头总览.png    每个镜头取一帧拼成的总览图
  out/<名字>.avi            加 --video 才有。1080x1920 的无声视频，拖进剪映配音、导出
  out/<名字>_配音稿.txt     带时间点的旁白稿，对着它配音
  out/<名字>.srt            同样内容的字幕文件，想加字幕时导入剪辑软件
  out/sheets/<名字>/        抽帧检查图：整期一张，每个镜头一张"""
import json
import os
import shutil
import sys
import time

import compose
import webplayer
from engine import save_avi, save_gif, save_sheet

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")


def load(name):
    with open(os.path.join(ROOT, "episodes", name + ".json"), encoding="utf-8") as fp:
        return json.load(fp)


def arg_value(args, flag, default=None, cast=str):
    if flag in args:
        i = args.index(flag)
        if i + 1 < len(args):
            return cast(args[i + 1])
    return default


def save_overview(picks, path, cols=5):
    """每个镜头取一帧，拼成一张总览图：发之前快速过一遍整期。"""
    from PIL import Image
    from engine import PAPER2
    w, h = picks[0].size
    rows = -(-len(picks) // cols)
    grid = Image.new("RGB", (w * cols, h * rows), PAPER2)
    for i, fr in enumerate(picks):
        grid.paste(fr, ((i % cols) * w, (i // cols) * h))
    grid.save(path)


def clean_web(keep):
    """名字带 _test 的预览帧是 --only 调试留下的。这次不重新生成的就删掉，免得预览页上越积越多。"""
    web = os.path.join(OUT, "web")
    if not os.path.isdir(web):
        return
    keep = {webplayer.episode_id(n) for n in keep}
    for eid in os.listdir(web):
        if eid.endswith("_test") and eid not in keep:
            shutil.rmtree(os.path.join(web, eid))


def build(name, scale=2, frames=False, video=False, only=None):
    t0 = time.time()
    data = load(name)
    if only:  # 只渲染几个片段时另起名字，免得盖掉整期的 gif 和配音稿
        data = dict(data, beats=[b for b in data["beats"] if b["beat"] in only])
        name += "_test"
    scene, script = compose.episode(data)
    bounds, start = [], 0  # 每个镜头从第几帧开始、有几帧。预览页和抽帧图都按它切
    for k, shot in enumerate(scene.shots):
        bounds.append((start, int(round(shot.dur * scene.fps)), script[k][2], script[k][3]))
        start += bounds[-1][1]
    print(f"{name}: {len(scene.shots)} 个镜头, {start} 帧, {start / scene.fps:.1f} 秒")
    compose.write_script(script, data, os.path.join(OUT, name + "_配音稿.txt"), os.path.join(OUT, name + ".srt"))
    pics = scene.frames(2)  # 预览图固定 2 倍；--scale 只影响 PNG 帧序列
    save_gif(pics, os.path.join(OUT, name + ".gif"), scene.fps)
    webplayer.write_episode(name, pics, scene.fps, bounds, data, OUT)
    sheets = os.path.join(OUT, "sheets", name)
    os.makedirs(sheets, exist_ok=True)
    save_sheet(pics, os.path.join(sheets, "all.png"), scene.fps, n=10)
    for k, (s, n, beat, _) in enumerate(bounds):
        if n:
            save_sheet(pics[s:s + n], os.path.join(sheets, f"{k + 1:02d}_{beat}.png"), scene.fps, n=6)
    picks = [pics[s + int(n * 0.6)] for s, n, _, _ in bounds]
    del pics
    save_overview(picks, os.path.join(OUT, name + "_镜头总览.png"))
    if frames:  # PNG 帧序列：边渲边存，5 倍图不用全放在内存里
        d = os.path.join(OUT, "frames", name)
        os.makedirs(d, exist_ok=True)
        for i, fr in enumerate(scene.iter_frames(scale)):
            fr.save(os.path.join(d, f"{i:04d}.png"))
    if video:  # 成片：无声 AVI，1080x1920
        n, size = save_avi(scene.iter_frames(5), os.path.join(OUT, name + ".avi"), scene.fps)
        print(f"  成片 {name}.avi：{n} 帧, {size / 1e6:.0f} MB")
    print(f"  {name} 的预览完成，用时 {time.time() - t0:.0f} 秒")
    return start / scene.fps


def main():
    args = sys.argv[1:]
    if "--catalog" in args:
        print(compose.catalog())
        return
    scale = arg_value(args, "--scale", 2, int)
    only = arg_value(args, "--only")
    only = set(only.split(",")) if only else None
    names = [a for a in args if not a.startswith("--") and a not in (str(scale), arg_value(args, "--only"))]
    files = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, "episodes")) if f.endswith(".json"))
    files = [f for f in files if not names or f.startswith(names[0])]
    if not files:
        sys.exit("episodes/ 下没有找到当期脚本")
    os.makedirs(OUT, exist_ok=True)
    clean_web([name + ("_test" if only else "") for name in files])
    for name in files:
        build(name, scale, "--frames" in args, "--video" in args, only)
    webplayer.write_index(os.path.join(ROOT, "viewer.html"), OUT)  # 单独渲染某一期时，别的期也还列在页面上


if __name__ == "__main__":
    main()
