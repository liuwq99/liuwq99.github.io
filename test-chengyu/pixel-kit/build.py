# -*- coding: utf-8 -*-
"""批量渲染。用法：
  python build.py              渲染 scenes/ 下全部场景 → out/
  python build.py 01           只渲染文件名以 01 开头的场景
  python build.py --scale 3    导出倍率（默认 2 倍 = 432x768；抖音成片用 5 倍 = 1080x1920）
  python build.py --frames     额外导出 PNG 帧序列（给剪辑 / 配音用）
"""
import os
import sys

from engine import Scene, save_gif, save_sheet

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")


def main():
    args = sys.argv[1:]
    scale = int(args[args.index("--scale") + 1]) if "--scale" in args else 2
    names = [a for a in args if not a.startswith("--") and a != str(scale)]
    files = sorted(f for f in os.listdir(os.path.join(ROOT, "scenes")) if f.endswith(".json"))
    files = [f for f in files if not names or f.startswith(names[0])]
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(OUT, "sheets"), exist_ok=True)
    items = []
    for f in files:
        scene = Scene(os.path.join(ROOT, "scenes", f))
        frames = scene.frames(scale)
        name = f[:-5]
        save_gif(frames, os.path.join(OUT, name + ".gif"), scene.fps)
        save_sheet(frames, os.path.join(OUT, "sheets", name + ".png"), scene.fps)
        if "--frames" in args:
            d = os.path.join(OUT, "frames", name)
            os.makedirs(d, exist_ok=True)
            for i, fr in enumerate(frames):
                fr.save(os.path.join(d, f"{i:04d}.png"))
        secs = len(frames) / scene.fps
        items.append(f'<figure><img src="{name}.gif"><figcaption>{name}　{secs:.0f}s　{len(frames)}帧</figcaption></figure>')
        print(f"{name}: {len(frames)} 帧, {secs:.1f} 秒")
    if items:
        with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as fp:
            fp.write('<!doctype html><meta charset="utf-8"><title>像素成语</title>'
                     '<style>body{margin:0;background:#2b2825;display:flex;flex-wrap:wrap;gap:12px;padding:12px}'
                     'figure{margin:0}img{display:block;height:80vh}figcaption{color:#f4ecd8;font:14px sans-serif;padding:4px}</style>'
                     + "".join(items))


if __name__ == "__main__":
    main()
