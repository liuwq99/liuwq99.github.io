# -*- coding: utf-8 -*-
"""按时间点抽几帧存成 PNG，用来检查画面（人或模型都可以看）。

  python tools/peek.py 2026-12-05 1.6 9.6        # 这一期的第 1.6 秒、第 9.6 秒
  python tools/peek.py 2026-12-05 12.0 --scale 5 # 第 12 秒，5 倍图
  python tools/peek.py 2026-12-05 --beat lunch   # 这个片段的每个镜头各抽 6 帧

文件存在 out/peek/ 下。多帧会拼成一张长条图。"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import compose  # noqa: E402
from engine import save_sheet  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PER_ROW = 6


def main():
    args = sys.argv[1:]
    scale = int(args[args.index("--scale") + 1]) if "--scale" in args else 3
    beat = args[args.index("--beat") + 1] if "--beat" in args else None
    rest = [a for a in args if not a.startswith("--") and a not in (str(scale), beat)]
    with open(os.path.join(ROOT, "episodes", rest[0] + ".json"), encoding="utf-8") as fp:
        data = json.load(fp)
    scene, script = compose.episode(data)
    out = os.path.join(ROOT, "out", "peek")
    os.makedirs(out, exist_ok=True)
    if beat:  # 整个片段：每个镜头抽 6 帧拼一行
        pics, acc = [], 0.0
        for k, shot in enumerate(scene.shots):
            if script[k][2] == beat:
                pics += [shot.render(int(round((shot.dur * (i + 0.5) / PER_ROW) * scene.fps)), scene.fps, scale)
                         for i in range(PER_ROW)]
            acc += shot.dur
        if not pics:
            sys.exit(f"这一期没有片段 {beat!r}")
        path = os.path.join(out, f"{rest[0]}_{beat}.png")
        save_sheet(pics, path, scene.fps, n=len(pics))
    else:
        pics = []
        for ts in rest[1:]:
            t, acc = float(ts), 0.0
            for shot in scene.shots:
                if t < acc + shot.dur:
                    pics.append(shot.render(int(round((t - acc) * scene.fps)), scene.fps, scale))
                    break
                acc += shot.dur
            else:
                print(f"{ts} 秒超出了视频长度（共 {acc:.1f} 秒）")
        if not pics:
            sys.exit("没有可渲染的时间点")
        path = os.path.join(out, f"{rest[0]}_" + "_".join(rest[1:]) + ".png")
        save_sheet(pics, path, scene.fps, n=len(pics))
    print("已保存", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    main()
