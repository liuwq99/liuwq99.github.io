# -*- coding: utf-8 -*-
"""作品：深夜阳台。

  镜头 1  0-7 秒    全景，背影：点烟，吸一口，吐烟，弹灰，再吸一口，烟头掉在脚边
  镜头 2  7-9 秒    近景，地面：脚下七八个烟头，刚掉的那根落地溅出火星，两秒就切走
  镜头 3  9-13 秒   特写，侧脸：吸一口，吐烟，眼神垂下去
  镜头 4  13-19 秒  特写：火星灭了，眼泪滑下来

  python build.py                出预览页 out/index.html
  python build.py --stills       出关键帧静图
  python build.py --video        另外出成片 out/mood_深夜阳台.avi
"""

import math

import engine
import night
import portrait  # noqa: F401  import 进来就把特写镜头登记好
from night import win_xy

NAME = "mood_深夜阳台"
FPS = 24
ME_X, ME_Y = 166, 296   # 人站在护栏边，脚底的位置。手正好搭在扶手上
NIGHT = dict(skin="#a894c0", top="#4e5a88", pants="#1e2540", shoes="#0d0f20", hair_color="#07080f")  # 夜里的配色
BLANK = ["." * 27] * 48  # 不要地形：整幅背景是一张画好的图


def wide():
    """镜头 1：全景。"""
    ents = [dict(sprite="balcony_view", x=108, y=384, z=-10), dict(sprite="beacon", x=181, y=142, z=-9)]
    lights = []  # 月亮的光晕画在天空里了，这里不用再给光
    for lx, ly in ((177, 249), (206, 237)):  # 楼下的路灯，一盏在人身后，给背影衬一点光
        lights.append({"xy": [lx, ly], "r": 28, "glow": "#f0b060", "g": 0.32, "squash": 1.0})
    for (c, r), kind in night.LIT.items():
        x, y = win_xy(c, r)
        off = {"t": [0, 4.0]} if (c, r) == (1, 5) else {}
        ents.append(dict(sprite="win_tv" if kind == "tv" else "win_lit", x=x, y=y + 6, z=-9, id=f"win{c}{r}",
                         keys=[{"t": 0, "x": x, "y": y + 6}] + ([{"t": 4.0, "visible": False}] if off else [])))
        lights.append(dict({"xy": [x, y], "r": 18, "glow": "#6f9fe8" if kind == "tv" else night.WARM, "g": 0.35},
                           flicker=0.3 if kind == "tv" else 0, **off))
    sky_stars = [(x, y) for x, y in night.STARS if 46 < y < 112
                 and math.hypot(x - 54, y - 92) > 52]  # 露在天空里的：避开楼顶以下和月亮边上
    for i, (x, y) in enumerate(sky_stars[1::3]):  # 天上露出来的星星，几颗轮流闪一下（不挑月亮边上的）
        keys = [{"t": 0, "x": round(x) + 1, "y": round(y) + 2, "visible": False}]
        for k in range(2):
            keys += [{"t": round(0.5 + i * 0.7 + k * 4.6, 2), "visible": True},
                     {"t": round(0.85 + i * 0.7 + k * 4.6, 2), "visible": False}]
        ents.append(dict(sprite="twinkle_star", z=-8, keys=keys))
    ents += [  # 护栏上的东西
        dict(sprite="plant_night", x=24, y=293), dict(sprite="phone_off", x=108, y=293), dict(sprite="cig_pack", x=128, y=293),
        dict(sprite="lighter", id="lighter", keys=[{"t": 0, "x": 175, "y": 289}, {"t": 1.3, "x": 175, "y": 289},
                                                   {"t": 1.5, "x": 163, "y": 284}, {"t": 1.7, "x": 150, "y": 293}]),  # 点完放回护栏上
        dict(sprite="flame", keys=[{"t": 0, "x": 175, "y": 283}, {"t": 1.25, "visible": False}]),
    ]
    ents += [
        dict(actor="person", who="me", id="me", view="up", over=NIGHT,
             keys=[{"t": 0, "x": ME_X, "y": ME_Y, "pose": "lean_light"}, {"t": 1.3, "pose": "lean"},
                   {"t": 4.4, "pose": "lean_smoke"}, {"t": 5.6, "pose": "lean"}]),
        dict(sprite="cig", id="cig", keys=[{"t": 0, "x": 174, "y": 285, "visible": False}, {"t": 1.3, "visible": True},
                                          {"t": 4.39, "x": 174, "y": 285}, {"t": 4.4, "x": 175, "y": 282},
                                          {"t": 5.5, "visible": False}]),
        dict(sprite="cig_butt_s", keys=[{"t": 0, "x": 176, "y": 284, "visible": False}, {"t": 5.5, "visible": True},
                                        {"t": 5.78, "x": 177, "y": 299}, {"t": 6.6, "sprite": "cig_butt_s_off"}]),
        dict(sprite="fleck", keys=[{"t": 0, "x": 176, "y": 282, "visible": False}, {"t": 3.85, "visible": True},
                                   {"t": 4.2, "x": 173, "y": 295}]),
        dict(sprite="fleck", keys=[{"t": 0, "x": 177, "y": 282, "visible": False}, {"t": 4.0, "visible": True},
                                   {"t": 4.35, "x": 175, "y": 296}]),
    ]
    fx = [
        # t 是这段烟画到什么时候，until 是从什么时候起不再冒：吐完、烟头没了以后，已经出来的烟接着飘完
        dict(fx="smoke", follow="cig", off=[3, -3], t=[1.3, 7.0], until=5.5, every=0.7, life=2.0, k=0.7),  # 烟头自己冒的烟
        dict(fx="smoke", xy=[174, 281], t=[2.6, 5.9], until=3.5, every=0.16, life=2.4, wind=-30, rise=9),  # 吐出的烟
        dict(fx="smoke", xy=[176, 280], t=[5.3, 7.0], until=5.9, every=0.16, life=2.0, wind=-30, rise=9),
        dict(fx="smoke", xy=[174, 297], t=[5.9, 7.0], every=0.8, life=1.4, k=0.6, size=0.8, grow=1.2),  # 落地的烟头还在冒
    ]
    lights += [
        {"follow": "lighter", "off": [0, -5], "r": 7, "glow": "#ffb04a", "g": 0.3, "flicker": 0.35, "t": [0, 1.25]},   # 只亮火苗周围一小圈
        {"follow": "cig", "off": [2, -3], "r": 6, "glow": "#ff9a3c", "g": 0.35, "t": [1.3, 5.5]},
    ]
    for a, b in ((1.5, 2.6), (4.5, 5.5)):  # 吸气时火星更亮
        lights.append({"follow": "cig", "off": [2, -3], "r": 8, "glow": "#ff9a3c", "g": 0.5, "flicker": 0.25, "t": [a, b]})
    return dict(dur=7, beat="全景 · 背影", line="点烟，吸一口，吐烟，弹灰，再吸一口，烟头掉在脚边",
                map=BLANK, bg="#04061a", entities=ents, fx=fx, lights=lights)


def floor():
    """镜头 2：近景，脚下。刚掉下来的那根烟头落在地上，溅出火星；地上早就有七八个了。"""
    live = [(84, 232), (216, 250)]   # 还在冒烟的两个
    ents = [dict(sprite="floor_view", x=130, y=384, z=-10), dict(sprite="feet", x=128, y=192)]
    for x, y, ang, flip in [(46, 200, 0, False), (176, 196, 1, False), (206, 282, 0, True), (238, 232, 2, False),
                            (96, 300, 1, False), (160, 304, 0, True), (152, 222, 2, True)] + [(a, b, 0, False) for a, b in live]:
        ents.append(dict(sprite="cig_live" if (x, y) in live else "cig_butt", x=x, y=y, flip=flip, frame=ang))
    ents += [
        dict(sprite="ash_pile", x=152, y=256),
        dict(sprite="cig_butt", frame=0, keys=[{"t": 0, "x": 126, "y": -10}, {"t": 0.42, "x": 122, "y": 240},
                                              {"t": 0.58, "x": 121, "y": 231}, {"t": 0.72, "x": 120, "y": 241},
                                              {"t": 0.8, "sprite": "cig_live"}]),  # 掉下来，弹一下
    ]
    for dx, dy in ((8, 3), (-7, 5), (3, -6), (-5, -5), (10, -1), (-10, 0), (1, 7)):  # 溅出来的火星
        ents.append(dict(sprite="fleck", params={"color": night.EMBER_HI}, keys=[
            {"t": 0, "x": 122, "y": 238, "visible": False}, {"t": 0.42, "visible": True},
            {"t": 0.64, "x": 122 + dx, "y": 238 + dy}, {"t": 0.72, "visible": False}]))
    for i in range(34):  # 地上的烟灰渣
        x, y = 60 + int(night._hash(i, 51) * 180), 176 + int(night._hash(i, 52) * 136)
        ents.append(dict(sprite="fleck", params={"color": "#6a6f8c" if i % 3 else "#9aa0bc"}, x=x, y=y))
    fx, lights = [], [{"xy": [70, 200], "r": 190, "cool": True, "g": 0.12, "squash": 1.15}]
    for x, y in live + [(121, 238)]:
        on = [0.8, 2] if x == 121 else [0, 2]
        fx.append(dict(fx="smoke", xy=[x, y - 2], every=0.9, life=1.9, k=0.6, wind=-10, sway=2.5, rise=13, t=on))
        lights.append({"xy": [x, y - 2], "r": 8, "glow": "#ff9a3c", "g": 0.45, "flicker": 0.3, "t": on})
    for a, b, g in ((0.42, 0.52, 0.5), (0.52, 0.62, 0.34), (0.62, 0.72, 0.22), (0.72, 0.8, 0.14)):  # 落地那一下的闪光，一级一级暗下去
        lights.append({"xy": [122, 238], "r": 18, "glow": "#ff9a3c", "g": g, "t": [a, b]})
    return dict(dur=2, beat="近景 · 脚下", line="七八个烟头，刚掉的那根落地溅出火星，两秒就切走",
                map=["." * 33] * 48, bg="#07091c", entities=ents, fx=fx, lights=lights)


STILLS = [("01a_全景_点烟", 0.6), ("01b_全景_吸气", 2.0), ("01c_全景_吐烟", 3.4), ("01d_全景_吸第二口", 5.0),
          ("01e_全景_烟头落地", 6.2), ("02a_近景_烟头落下前", 7.2), ("02b_近景_落地溅火星", 7.5), ("02c_近景_满地烟头", 8.8),
          ("03a_特写_吸烟", 9.9), ("03b_特写_吐烟", 11.3), ("03c_特写_忧郁", 12.8),
          ("04a_特写_含泪", 15.7), ("04b_特写_落泪", 16.9), ("04c_特写_挂在下巴", 18.1)]


def close(dur, skip, beat, line):
    """特写镜头。skip 是接着这一镜的第几秒往下演：镜头 3 和镜头 4 是连续的一镜。"""
    return dict(type="art", art="portrait", dur=dur, skip=skip, beat=beat, line=line)


def scene():
    return engine.Scene(dict(fps=FPS, shots=[
        wide(), floor(),
        close(4, 0, "特写 · 侧脸", "吸一口，吐烟，眼神慢慢垂下去"),
        close(6, 4, "特写 · 眼泪", "火星灭了，眼泪滑下来，从下巴落下去")]))
