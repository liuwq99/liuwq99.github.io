# -*- coding: utf-8 -*-
"""作品：假如让你获得一百亿，但每天只能吃一种食物（第一人称 · 原型）

  镜头 1  0-1.8 秒   门口：一扇关着的门被推开，房间里的光透出来
  镜头 2  1.8-9.8 秒 连续镜头：从门口出发不断走近桌子（每帧按距离重画房间，
                     一点透视），停在碗的特写位置；接着盖子掀开（升起移出
                     画面）、一大股热气涌出，露出食物，出现"今天吃：××"
                     标签，之后是平常的热气。中间不切镜头。

房间每次完全相同，只有碗里的食物不同（build.py 按 foods.FOODS 里的名字
逐个生成，预览页顶部页签切换）。

抖音界面会挡住画面顶部约 200px、底部 1500px 以下（按 1080x1920 成片算，
逻辑像素是上 40、下 300 之外）：碗和标签都放在这中间的安全区里。
"""

import types

import engine
import foods
import room  # noqa: F401  import 进来把 door / walk_reveal 两个 art 镜头登记好

FPS = 24
DUR_DOOR, DUR_MAIN = 1.8, room.WALK_DUR + room.CLOSE_DUR   # 门口 1.8 秒 + 走近掀盖一镜到底


def make_piece(key):
    """一种食物 = 一个"作品"：预览页一个页签，out/peek 里一份关键帧静图。"""
    label = foods.FOODS[key]["label"]
    return types.SimpleNamespace(
        NAME=f"food_一百亿_{label}",
        STILLS=[("01_门关着", 0.3), ("02_门打开", 1.7), ("03_房间全景", 2.6),
                ("04_走近一半", 3.6), ("05_掀盖瞬间", DUR_DOOR + room.WALK_DUR + 1.45),
                ("06_碗的特写", DUR_DOOR + room.WALK_DUR + 3.4)],
        scene=lambda: engine.Scene(dict(fps=FPS, shots=[
            dict(type="art", art="door", dur=DUR_DOOR,
                 beat="门口 · 推门", line="门被推开，房间里的光透出来"),
            dict(type="art", art="walk_reveal", dur=DUR_MAIN, food=key,
                 beat="走近 · 掀盖 · " + label,
                 line="一直走到碗前：盖子掀开，碗里是今天的食物：" + label)])),
    )
