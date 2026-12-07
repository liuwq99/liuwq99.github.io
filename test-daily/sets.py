# -*- coding: utf-8 -*-
"""场景库：每个场景 = 地图 + 固定道具 + 锚点 + 光源。

- map      地图字符画（"N:x" 表示重复 N 行），一个字符 = 8x8 像素
- props    固定摆放的道具。带 id 的可以被情节片段临时替换（比如床换成"有人睡"的那张）
- anchors  锚点：床边、门口、工位、队尾这些坐标。情节片段用名字引用，不用记数字
- lights   具名光源
- walk     可走的瓦片；solids 挡路的家具矩形，走路路线会自动检查有没有撞上

运行 `python sets.py` 会把每个场景渲成一张预览图 out/sets.png。"""


def E(sprite, x, y, **kw):
    """固定道具。(x, y) 是底边中点。"""
    return dict(sprite=sprite, x=x, y=y, **kw)


def P(who, x, y, pose="stand", view="down", **kw):
    """固定站着 / 坐着的人。"""
    return dict(actor="person", who=who, x=x, y=y, pose=pose, view=view, **kw)


# ---------- 卧室 ----------
BEDROOM = dict(
    map=["7:###########################", "===========================", "40:___________________________"],
    bg="#0c0c10",
    props=[
        E("window", 60, 54, id="window", params={"kind": "day"}),
        E("poster", 150, 52),
        E("door", 196, 56), E("mat", 196, 70),
        E("bed", 30, 136, id="bed"),
        E("nightstand", 62, 88),
        E("alarm", 62, 74, id="alarm", params={"ring": 0}, ys=88.2),
        E("phone_off", 66, 83, id="phone", ys=88.3),
        E("wardrobe", 110, 100),
        E("desk_s", 150, 112), E("laptop", 150, 106, params={"on": 0}, ys=112.2),
        E("chair", 150, 140), E("books", 138, 105, ys=112.3), E("mug", 163, 105, ys=112.4),
        E("rug", 96, 200, z=-1), E("slippers", 62, 152), E("plant", 136, 70), E("basket", 84, 118),
        E("floor_lamp", 182, 132, params={"on": 0}), E("cushion", 150, 236, params={"color": "B"}),
        E("rack", 176, 284, params={"colors": ["R", "b", "y"]}), E("boxes", 28, 264),
    ],
    anchors={
        "bed_head": (30, 100),     # 枕头：睡觉时头放在这
        "bed_edge": (36, 158),     # 床沿：坐着刷手机
        "center": (92, 210),
        "door": (196, 76),         # 门口
        "desk": (150, 152),
    },
    walk="_",
    solids=[("bed", 10, 76, 50, 136), ("nightstand", 54, 66, 70, 88), ("wardrobe", 94, 48, 126, 100),
            ("desk", 130, 90, 170, 112), ("chair", 141, 114, 159, 140),
            ("lamp", 177, 100, 187, 132), ("rack", 160, 252, 192, 284), ("boxes", 19, 240, 37, 264)],
    lights={
        "ceiling": {"xy": [108, 185], "r": 170, "squash": 0.8, "int": 0.95},
        "window": {"xy": [60, 50], "r": 34, "cool": True, "int": 0.6},
    },
)

# ---------- 卫生间 ----------
BATHROOM = dict(
    map=["7:bbbbbbbbbbbbbbbbbbbbbbbbbbb", "41:ttttttttttttttttttttttttttt"],
    bg="#0c0c10",
    props=[
        E("mirror", 70, 52), E("sink", 70, 86),
        E("cup", 50, 72, ys=86.2), E("towel", 116, 54, params={"color": "B"}),
        E("toilet", 172, 82), E("shower_tray", 22, 78), E("shower_head", 22, 52),
        E("mat", 70, 100, z=-1),
    ],
    anchors={"sink": (70, 102), "door": (196, 300)},
    walk="t",
    solids=[("sink", 50, 54, 90, 84), ("toilet", 165, 58, 179, 80), ("shower_tray", 10, 56, 34, 76)],
    lights={"ceiling": {"xy": [100, 130], "r": 150, "squash": 0.8, "int": 1.0, "cool": True}},
)

# ---------- 办公室 ----------
OFFICE = dict(
    map=["7:HHHHHHHHHHHHHHHHHHHHHHHHHHH", "41:OOOOOOOOOOOOOOOOOOOOOOOOOOO"],
    bg="#0c0c10",
    props=[
        E("window_wide", 60, 50, id="win1", params={"kind": "day"}),
        E("window_wide", 160, 50, id="win2", params={"kind": "day"}),
        E("whiteboard", 110, 50),
        E("cabinet", 30, 74), E("printer", 30, 62, ys=74.2),
        E("dispenser", 198, 64), E("plant", 10, 104),
        # 靠镜头这一排的空工位
        E("desk_w", 70, 318), E("mon_off", 70, 306, ys=318.2), E("chair_back", 70, 342),
        E("desk_w", 170, 318), E("mon_off", 170, 306, ys=318.2), E("chair_back", 170, 342),
        # 左边同事的工位
        E("desk_w", 48, 140), E("mon_code", 48, 128, ys=140.2, params={"mode": "code"}),
        P("c1", 48, 146, pose="sit_back", view="up", id="c1"), E("chair_back", 48, 158),
        # 右边同事的工位
        E("desk_w", 176, 140), E("mon_term", 176, 128, ys=140.2, params={"mode": "term"}),
        P("c2", 176, 146, pose="sit_back", view="up", id="c2"), E("chair_back", 176, 158),
        # 我的工位：两块屏幕
        E("desk_w", 108, 208, id="mydesk"),
        E("mon_code", 94, 202, id="mon1", ys=208.2, params={"mode": "code"}),
        E("mon_ai", 122, 202, id="mon2", ys=208.3, params={"mode": "ai"}),
        E("keyboard", 108, 207, ys=208.4), E("mouse", 131, 206, ys=208.5), E("mug", 84, 206, id="mug", ys=208.6),
        E("tower_pc", 70, 226),
        E("cabinet", 164, 212), E("plant", 158, 190, ys=212.2), E("duck", 170, 190, ys=212.3),
        E("chair_back", 108, 232, id="mychair"),
    ],
    anchors={
        "seat": (108, 220),        # 我的椅子
        "stand": (108, 252),       # 工位旁边
        "dispenser": (192, 90),
        "door": (24, 360),
    },
    walk="O",
    solids=[("desk", 18, 116, 78, 140), ("desk", 146, 116, 206, 140), ("mydesk", 78, 190, 138, 208),
            ("cabinet", 150, 178, 178, 212), ("tower_pc", 63, 198, 77, 226), ("dispenser", 190, 32, 206, 64),
            ("cabinet", 16, 40, 44, 74), ("desk", 40, 298, 100, 318), ("desk", 140, 298, 200, 318)],
    lights={
        "ceiling": {"xy": [60, 120], "r": 140, "squash": 0.8, "int": 0.9},
        "ceiling2": {"xy": [160, 120], "r": 140, "squash": 0.8, "int": 0.9},
        "ceiling3": {"xy": [108, 240], "r": 140, "squash": 0.8, "int": 0.9},
        "mon1": {"xy": [94, 198], "r": 28, "cool": True, "int": 0.8, "flicker": 0.25},
        "mon2": {"xy": [122, 198], "r": 28, "cool": True, "int": 0.8, "flicker": 0.25},
        "win1": {"xy": [60, 58], "r": 60, "cool": True, "int": 0.5},
        "win2": {"xy": [160, 58], "r": 60, "cool": True, "int": 0.5},
    },
)

# ---------- 食堂 ----------
PAN_X = (36, 60, 84, 108, 132, 156, 180)
BOARD_Y = 40            # 菜单牌上写字的高度
CAFETERIA = dict(
    map=["7:HHHHHHHHHHHHHHHHHHHHHHHHHHH", "41:ccccccccccccccccccccccccccc"],
    bg="#0c0c10",
    props=[
        E("board", 108, 50, id="board"),   # 今日菜单牌（字由情节片段写在上面）
        E("counter", 108, 92),
        P("auntie", 72, 74), P("auntie", 144, 74),
        E("table_c", 60, 172), E("stool", 60, 146), E("stool", 60, 194),
        E("table_c", 156, 172), E("stool", 156, 146), E("stool", 156, 194),
        E("table_c", 60, 256), E("stool", 60, 278),
        E("table_c", 156, 256), E("stool", 156, 278),
    ],
    anchors={
        "tail": (198, 114),         # 队尾
        "line": [(198, 114), (172, 114), (146, 114), (120, 114), (94, 114)],   # 排队的几个位置，从队尾到窗口
        "seat": (60, 198),          # 桌子下沿，背对镜头坐
        "seat_across": (60, 150),   # 桌子上沿，正对镜头坐
        "seat2": (156, 198), "seat2_across": (156, 150),
        "tray_spot": (60, 166), "tray_spot2": (156, 166),
        "door": (108, 340),
    },
    walk="c",
    solids=[("counter", 8, 66, 208, 92), ("table", 42, 152, 78, 172), ("table", 138, 152, 174, 172),
            ("table", 42, 236, 78, 256), ("table", 138, 236, 174, 256)],
    lights={
        "ceiling": {"xy": [60, 120], "r": 140, "squash": 0.8, "int": 0.9},
        "ceiling2": {"xy": [160, 120], "r": 140, "squash": 0.8, "int": 0.9},
        "ceiling3": {"xy": [108, 250], "r": 140, "squash": 0.8, "int": 0.9},
    },
)


# ---------- 上班路（竖向长街，分三段：小区门口 → 红绿灯路口 → 写字楼） ----------
def _street():
    rows = []
    rows += ["f" * 27] * 8      # 0-7    写字楼身后
    rows += ["," * 27] * 22     # 8-29   楼两侧草地
    rows += ["c" * 27] * 10     # 30-39  楼前广场
    rows += ["s" * 27] * 12     # 40-51  人行道（路口北侧）
    rows += ["R" * 27] * 5      # 52-56  马路
    rows += ["R" * 10 + "|" * 7 + "R" * 10]   # 57 中线
    rows += ["R" * 27] * 5      # 58-62
    rows += ["s" * 27] * 6      # 63-68  人行道（路口南侧）
    rows += ["," * 27] * 10     # 69-78  草地
    rows += ["s" * 27] * 41     # 79-119 小区楼下
    for r in range(52, 63):     # 斑马线：第 10-16 列
        rows[r] = rows[r][:10] + "+" * 7 + rows[r][17:]
    return rows


STREET = dict(
    map=_street(),
    bg="#0c0c10",
    props=[
        # 写字楼
        E("tower", 108, 240, params={"lit": 0.0}, id="tower"),
        E("reader", 128, 244, params={"ok": 0}, id="reader"),
        E("tree", 22, 240), E("tree", 196, 240), E("bush", 22, 256), E("bush", 196, 256),
        # 路口北侧
        E("bldg_s", 40, 400, params={"lit": 0.0, "sign": "B"}, id="shop1"),
        E("bldg_s", 184, 400, params={"lit": 0.0, "sign": "R"}, id="shop2"),
        E("tlight", 74, 414, params={"state": "r"}, id="tl1"),
        E("street_lamp", 146, 410, params={"on": 0}, id="lamp1"),
        # 路口南侧
        E("bldg_m", 44, 530, params={"lit": 0.0}, id="shop3"),
        E("bldg_s", 182, 530, params={"lit": 0.0, "sign": "Y"}, id="shop4"),
        E("tlight", 142, 546, params={"state": "r"}, id="tl2"),
        E("street_lamp", 70, 542, params={"on": 0}, id="lamp2"),
        # 小区门口
        E("home", 108, 880, params={"lit": 0.0}, id="home"),
        E("booth", 184, 892), E("pillar", 40, 892),
        E("tree_big", 22, 830), E("bin", 170, 836),
        E("bike", 22, 948, params={"color": "Y"}), E("bike", 42, 952, params={"color": "b"}),
        E("bike", 190, 950, params={"color": "G"}),
        E("stall", 64, 956, id="stall"), E("tree", 196, 700), E("bush", 20, 690),
    ],
    anchors={
        "home_door": (108, 906),   # 出楼门
        "road_wait": (108, 546),   # 路口南边等红灯（斑马线头上）
        "road_end": (108, 404),    # 过完马路
        "plaza": (108, 330),       # 写字楼前广场
        "tower_door": (108, 252),
    },
    walk="sc+",
    solids=[("tree_big", 18, 820, 26, 830), ("booth", 170, 862, 198, 892), ("pillar", 35, 858, 45, 892),
            ("stall", 46, 927, 82, 956), ("bin", 166, 824, 174, 836), ("bldg", 12, 328, 68, 400),
            ("bldg", 156, 328, 212, 400), ("bldg", 8, 426, 80, 530), ("bldg", 154, 458, 210, 530),
            ("tlight", 70, 390, 78, 414), ("tlight", 138, 522, 146, 546)],
    lights={},
)


# ---------- 夜里的河边步道（横向长卷） ----------
def _riverside():
    rows = ["f" * 80] * 4 + ["~" * 80] * 13 + ["c" * 80] + ["o" * 80] * 9 + ["," * 80] * 14 + ["f" * 80] * 7
    return rows


RIVERSIDE = dict(
    map=_riverside(),
    bg="#0c0c10",
    props=[E("railing", x, 142) for x in range(12, 80 * 8, 24)]
    + [E("park_lamp", x, 226, params={"on": 1}, id=f"lamp{k}") for k, x in enumerate(range(60, 640, 80))]
    + [E("tree_big", 112, 318), E("tree", 262, 322), E("tree_big", 428, 316), E("tree", 586, 324),
       E("bench", 186, 276), E("bench", 470, 276),
       E("bush", 40, 306), E("bush", 346, 312), E("bush", 630, 300)],
    anchors={"path": (20, 208), "path_y": 208},
    walk="o",
    solids=[("bench", 173, 268, 199, 276), ("bench", 457, 268, 483, 276)]
    + [("tree", x - 4, y - 10, x + 4, y) for x, y in ((112, 318), (262, 322), (428, 316), (586, 324))]
    + [("lamp", x + 1, 218, x + 7, 226) for x in range(60, 640, 80)],
    lights={f"lamp{k}": {"xy": [x + 6, 218], "r": 46, "squash": 0.55, "int": 1.0, "flicker": 0.04}
            for k, x in enumerate(range(60, 640, 80))},
)

SETS = {"bedroom": BEDROOM, "bathroom": BATHROOM, "office": OFFICE, "cafeteria": CAFETERIA, "street": STREET,
        "riverside": RIVERSIDE}


def preview(path="out/sets.png", scale=2):
    """每个场景渲一张白天、一张夜晚，拼成预览图。"""
    import compose
    from PIL import Image
    from engine import Scene
    import os
    views = [("bedroom", {}), ("bedroom", dict(dark=0.78, lights=["window"])),
             ("bathroom", dict(dark=0.7, lights=["ceiling"])),
             ("office", {}), ("cafeteria", {}),
             ("street", dict(camera=[{"t": 0, "x": 0, "y": 576}])),
             ("street", dict(camera=[{"t": 0, "x": 0, "y": 288}])),
             ("street", dict(camera=[{"t": 0, "x": 0, "y": 0}])),
             ("riverside", dict(dark=0.55, tint="#1a1430", lights="all"))]
    frames = []
    for name, extra in views:
        scene = compose.make_scene({"shots": [dict(set=name, dur=1, **extra)]})
        frames.append(scene.shots[0].render(0, 12, scale))
    w, h = frames[0].size
    cols = 5
    sheet = Image.new("RGB", (w * cols, h * 2), (244, 236, 216))
    for i, f in enumerate(frames):
        sheet.paste(f, ((i % cols) * w, (i // cols) * h))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    sheet.save(path)
    return path


if __name__ == "__main__":
    print("已生成", preview())
