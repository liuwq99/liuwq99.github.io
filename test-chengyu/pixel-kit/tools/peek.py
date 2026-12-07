# -*- coding: utf-8 -*-
"""按时间点抽几帧存成 PNG，用来检查画面（人或模型都可以看）。

  python tools/peek.py 01 1.6 9.6        # 场景 01 的第 1.6 秒、第 9.6 秒
  python tools/peek.py 03 12.0 --scale 2 # 第 12 秒（已经进入卡片镜头），2 倍图

文件存在 out/peek/ 下。"""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import Scene  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    args = sys.argv[1:]
    scale = int(args[args.index("--scale") + 1]) if "--scale" in args else 3
    rest = [a for a in args if not a.startswith("--") and a != str(scale)]
    path = sorted(glob.glob(os.path.join(ROOT, "scenes", rest[0] + "*.json")))[0]
    scene = Scene(path)
    out = os.path.join(ROOT, "out", "peek")
    os.makedirs(out, exist_ok=True)
    for ts in rest[1:]:
        t, acc = float(ts), 0.0
        for shot in scene.shots:
            if t < acc + shot.dur:
                img = shot.render(int(round((t - acc) * scene.fps)), scene.fps, scale)
                name = f"{os.path.basename(path)[:2]}_{ts}s.png"
                img.save(os.path.join(out, name))
                print("已保存", os.path.join("out", "peek", name))
                break
            acc += shot.dur
        else:
            print(f"{ts} 秒超出了视频长度（共 {acc:.1f} 秒）")


if __name__ == "__main__":
    main()
