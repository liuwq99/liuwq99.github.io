# -*- coding: utf-8 -*-
"""情节片段库：每个片段是一个带默认变量的函数，返回若干镜头和一句建议旁白。

    @beat("wake_up", clock="07:00")          # 片段名 + 默认变量
    def wake_up(v, ep):                      # v 是合并后的变量，ep 是整期信息（日期、天气）
        \"\"\"一句话说明这个片段\"\"\"
        return dict(shots=[dict(set="bedroom", dur=4, ...)], line="建议旁白")

镜头（shot）= 引用一个场景（set），加上这个镜头自己的人物、道具替换、特效、灯光。
多镜头的片段用 lines=[每个镜头一句] 代替 line。
写新片段照着现成的抄就行。`python build.py --catalog` 列出全部片段和变量。"""

import math

import engine
from engine import walk_keys
from sets import SETS, PAN_X, BOARD_Y

BEATS = {}
PACE = 1.0  # 走路和等待的倍速，由一期脚本的 pace 决定


def set_pace(p):
    global PACE
    PACE = p


def beat(name, **defaults):
    def deco(fn):
        fn.defaults = defaults
        BEATS[name] = fn
        return fn
    return deco


def get(name):
    if name not in BEATS:
        raise ValueError(f"未知片段 {name!r}，可选：{sorted(BEATS)}")
    return BEATS[name]


# ---------- 小工具 ----------
def A(set_, key):
    """取场景锚点。"""
    return SETS[set_]["anchors"][key]


def L(set_, name, **extra):
    """取场景里的具名光源，可以加时间范围等参数。"""
    return dict(SETS[set_]["lights"][name], **extra)


def person(who, x, y, id=None, **kw):
    e = {"actor": "person", "who": who, "keys": [{"t": 0, "x": x, "y": y, **kw}]}
    if id:
        e["id"] = id
    return e


def prop(sprite, x, y, params=None, ys=None, z=None, flip=False, visible=None, id=None):
    first = {"t": 0, "x": x, "y": y}
    if params:
        first["params"] = params
    if flip:
        first["flip"] = True
    e = {"sprite": sprite, "keys": [first]}
    for k, v in (("ys", ys), ("z", z), ("visible", visible), ("id", id)):
        if v is not None:
            e[k] = v
    return e


def at(e, t, **kw):
    """在 t 时刻改一个属性（姿势、可见、位置…），之后一直保持。
    blink=True 表示瞬移（起床、从椅子上站起来）：先在原地停到前一瞬，再跳过去。"""
    t = round(max(0, t), 3)
    if kw.get("blink") and ("x" in kw or "y" in kw):
        px, py = _pos(e)
        e["keys"].append(dict(t=round(max(0, t - 0.01), 3), x=px, y=py))
    e["keys"].append(dict(t=t, **kw))
    e["keys"].sort(key=lambda k: k["t"])  # 稳定排序：同一时刻的保持书写顺序
    return t


def arrive(e):
    return e["keys"][-1]["t"]


def _last(e, field, default=None):
    for k in reversed(e["keys"]):
        if field in k:
            return k[field]
    return default


def _pos(e):
    for k in reversed(e["keys"]):
        if "x" in k:
            return k["x"], k["y"]
    return 0, 0


def travel(pts, speed):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])) / (speed * PACE)


def walk(e, pts, t0, speed=60, **props):
    """让实体从 t0 起沿路点走过去，返回到达时间。
    已经是走路姿势（背包、插兜）就保持，否则用普通走路；方向交给渲染器随移动自动转。"""
    cur = _last(e, "pose", "walk")
    props.setdefault("pose", cur if cur in engine.people.WALK_POSES else "walk")
    props.setdefault("view", "auto")
    props.setdefault("flip", False)
    pts = [_pos(e)] + [tuple(p) for p in pts]
    e["keys"] += walk_keys(pts, speed * PACE, t0, **props)
    return t0 + travel(pts, speed)


def W(sec):
    """等待一段时间（受 pace 影响）。"""
    return sec / PACE


def follow(e, dx=0, dy=0, t0=0.0, t1=None, **props):
    """生成一份跟着实体 e 移动的关键帧（伞、手里端着的餐盘），只在 t0~t1 之间出现。
    props 写进第一帧，比如 flip=True。"""
    t1 = e["keys"][-1]["t"] + 1 if t1 is None else t1
    x0, y0 = engine.state(e["keys"], t0)[1:3]
    ks = [dict(t=round(t0, 3), x=round(x0, 1), y=round(y0, 1), ys=round(y0 + dy + 0.2, 1), visible=True, **props)]
    for k in e["keys"]:
        if "x" in k and t0 < k["t"] <= t1:
            ks.append(dict(t=k["t"], x=k["x"] + dx, y=k["y"] + dy, ys=k["y"] + dy + 0.2))
    ks.append(dict(t=round(t1, 3), visible=False))
    return ks


def carried(sprite, e, dx=0, dy=0, t0=0.0, t1=None, params=None, z=None):
    """一个跟着人走的道具。"""
    k = {"sprite": sprite, "keys": follow(e, dx, dy, t0, t1)}
    if params:
        k["params"] = params
    if z is not None:
        k["z"] = z
    return k


def meal_pans(foods):
    """柜台上的七个菜盆。foods 是七个颜色字母（见 assets.PALETTE）。"""
    return [dict(sprite="pan", x=x, y=86, ys=92.1 + i * 0.01, params={"food": c},
                 keys=[{"t": 0, "x": x, "y": 86, "params": {"food": c}}]) for i, (x, c) in enumerate(zip(PAN_X, foods))]


def steam_row(xs=(44, 92, 140, 188), y=84):
    return [dict(fx="steam", xy=[x, y], n=1) for x in xs]


def board(text, size=7):
    """写在菜单牌上的今日菜。"""
    return dict(fx="text", xy=[108, BOARD_Y], parts=[[text, "paper"]], box=0, size=size)


CANTEEN_LIGHTS = ["ceiling", "ceiling2", "ceiling3"]


# ---------- 卧室 ----------
ALARM_DIGITS = (54, 67)   # 小闹钟显示屏的左上角
ALARM_LIGHT = {"xy": [62, 68], "r": 16, "cool": True, "int": 0.9}   # 闹钟自己的微光


@beat("sleep", clock="06:50")
def sleep(v, ep):
    """睡觉：黑着的房间，被子随呼吸起伏，手机亮一下又灭。"""
    me = person("me_home", *A("bedroom", "bed_head"), pose="sleep", view="side", ys=136.1)
    phone = prop("phone", 66, 83, ys=88.3, visible=False)
    at(phone, W(0.8), visible=True)
    at(phone, W(1.6), visible=False)
    return dict(shots=[dict(
        set="bedroom", dur=W(3.5), fade_in=W(0.6), dark=0.8,
        props={"bed": {"sprite": "bed_occ", "params": {"blanket": "B"}}, "phone": {"visible": False},
               "window": {"params": {"kind": "night"}}},
        entities=[me, phone],
        fx=[{"fx": "zzz", "xy": [36, 92]}, {"fx": "tinytext", "xy": ALARM_DIGITS, "text": v["clock"], "color": "R"}],
        lights=["window", ALARM_LIGHT,
                {"xy": [66, 80], "r": 22, "cool": True, "int": 0.95, "t": [W(0.8), W(1.6)]}],
    )], line=f"凌晨 {v['clock']}，手机亮了一下，又暗下去。")


@beat("wake_up", clock="07:00")
def wake_up(v, ep):
    """起床：闹钟响，坐起来呆一会儿，打个哈欠伸个懒腰。"""
    t_ring = W(1.3)
    me = person("me_home", *A("bedroom", "bed_head"), pose="sleep", view="side", ys=136.1)
    at(me, t_ring, visible=False)
    at(me, t_ring, x=36, y=154, pose="sit_front", view="down", hair="messy", eyes="closed", ys=154, visible=True, blink=True)
    at(me, t_ring + W(1.1), pose="yawn")
    at(me, t_ring + W(1.8), pose="stretch")
    t = walk(me, [A("bedroom", "center")], t_ring + W(3.0), 60, hair="short")
    at(me, t, pose="stand", view="down")
    bed = prop("bed_occ", 30, 136)
    at(bed, t_ring, sprite="bed")
    alarm = prop("alarm", 62, 74, ys=88.2, params={"ring": 1})
    at(alarm, t_ring, params={"ring": 0})
    return dict(shots=[dict(
        set="bedroom", dur=t + 0.2,
        props={"bed": {"visible": False}, "alarm": {"visible": False}, "window": {"params": {"kind": "dusk"}}},
        entities=[me, bed, alarm],
        fx=[{"fx": "pulse", "xy": [62, 70], "t": [0, t_ring], "color": "red"},
            {"fx": "tinytext", "xy": ALARM_DIGITS, "text": v["clock"], "color": "R"}],
        lights=[L("bedroom", "window", t=[0, t_ring]), ALARM_LIGHT, L("bedroom", "ceiling", t=[t_ring, 999])],
        dark=[{"t": 0, "v": 0.8}, {"t": t_ring, "v": 0.8}, {"t": t_ring + W(0.4), "v": 0.42}],
    )], line=f"{v['clock']}，闹钟响了。赖了一会儿，还是起来了。")


@beat("wash")
def wash(v, ep):
    """洗漱：背对镜头刷牙，镜子里露出半张脸。"""
    me = person("me_home", *A("bathroom", "sink"), pose="brush", view="up")
    face = person("me_home", 70, 42, pose="lie_phone", view="down", eyes="down", shadow=False, ys=52.2, nocheck=True)
    return dict(shots=[dict(
        set="bathroom", dur=W(4.0), props={"sink": {"params": {"run": 1}}},
        entities=[me, face], lights=["ceiling"], dark=0.7,
    )], line="刷牙，洗脸。镜子里的人，有点没睡醒。")


@beat("leave_home", pack="R")
def leave_home(v, ep):
    """出门：背上包，走到门口，关灯。"""
    me = person("me", *A("bedroom", "center"), pose="stand", view="down", over={"pack": v["pack"]})
    t1 = walk(me, [(196, 206)], W(0.3), 62, pose="pack")
    t2 = walk(me, [(196, 80)], t1, 62)
    at(me, t2, pose="stand", view="up")
    at(me, t2 + W(0.3), visible=False)
    return dict(shots=[dict(
        set="bedroom", dur=t2 + W(0.8), fade_out=W(0.3),
        entities=[me], lights=[L("bedroom", "ceiling", t=[0, t2])],
        dark=[{"t": 0, "v": 0.42}, {"t": t2, "v": 0.42}, {"t": t2 + W(0.4), "v": 0.84}],
    )], line="背上包，出门，关灯。")


# ---------- 通勤 ----------
def _rain(me, t_end, dark=0.35, fx=None):
    """雨天：返回 (要加进镜头的实体, 镜头设置)。me 是这个镜头里的主人公，伞跟着走。
    fx 是这个镜头原有的特效（比如早餐摊的热气），会跟雨一起保留。"""
    return ([carried("umbrella", me, 0, -18, 0, t_end, {"color": "B"})],
            dict(fx=list(fx or []) + [{"fx": "rain", "n": 70, "space": "screen", "color": "light"}],
                 dark=dark, tint="#2c3038"))


def rain_on(s, me, t_end, dark=0.35):
    """给镜头 s 加上雨：追加实体，合并设置。"""
    extra, look = _rain(me, t_end, dark, s.get("fx"))
    s.update(look)
    s["entities"] = list(s.get("entities", [])) + extra
    return s


@beat("commute_am", rain=False)
def commute_am(v, ep):
    """上班路：出小区，路过早餐摊，等红灯过马路，到公司刷工卡。"""
    out = []
    # ① 出楼门，往左绕过楼，路过早餐摊
    me = person("me", *A("street", "home_door"), pose="pack", view="down", over={"pack": "R"})
    t = walk(me, [(50, 906)], W(0.3), 70)
    t = walk(me, [(50, 772)], t, 70)
    at(me, t, pose="stand", view="up")
    p1 = person("p1", 150, 790, pose="walk", view="down")
    walk(p1, [(150, 930)], 0, 50)
    s = dict(set="street", dur=t + 0.2, camera=[{"t": 0, "x": 0, "y": 576}], entities=[me, p1],
             fx=steam_row((54, 71), 930), date=True)
    if v["rain"]:
        s = rain_on(s, me, t)
    out.append(s)
    # ② 路口：等红灯，车开过去，变绿灯，过马路
    t_green = W(1.3)
    me = person("me", *A("street", "road_wait"), pose="pack", view="up", over={"pack": "R"})
    t = walk(me, [A("street", "road_end")], t_green, 66)
    at(me, t, pose="stand", view="up")
    c3 = person("c3", 124, 404, pose="walk", view="down")
    walk(c3, [(124, 548)], t_green + W(0.25), 60)
    tl1 = prop("tlight", 74, 414, params={"state": "r"})
    tl2 = prop("tlight", 142, 546, params={"state": "r"})
    at(tl1, t_green, params={"state": "g"})
    at(tl2, t_green, params={"state": "g"})
    car1 = prop("car", -30, 446, params={"color": "R"})
    at(car1, W(1.2), x=246, y=446, visible=False)
    car2 = prop("car", 60, 446, params={"color": "W"})
    at(car2, W(1.5), x=246, y=446, visible=False)
    car3 = prop("car", 246, 492, params={"color": "b"}, flip=True)
    at(car3, W(1.1), x=-30, y=492, visible=False)
    s = dict(set="street", dur=t + 0.1, camera=[{"t": 0, "x": 0, "y": 240}],
             entities=[me, c3, tl1, tl2, car1, car2, car3], props={"tl1": {"visible": False}, "tl2": {"visible": False}})
    if v["rain"]:
        s = rain_on(s, me, t)
        s["entities"] += [prop("puddle", 80, 560, z=-1), prop("puddle", 150, 440, z=-1)]
    out.append(s)
    # ③ 写字楼门前刷工卡
    me = person("me", *A("street", "plaza"), pose="pack", view="up", over={"pack": "R"})
    t = walk(me, [A("street", "tower_door")], W(0.2), 66)
    at(me, t, pose="stand", view="up")
    at(me, t + W(0.5), visible=False)
    reader = prop("reader", 128, 244, params={"ok": 0})
    at(reader, t, params={"ok": 1})
    s = dict(set="street", dur=t + W(0.9), camera=[{"t": 0, "x": 0, "y": 0}], fade_out=W(0.2),
             entities=[me, reader], props={"reader": {"visible": False}})
    if v["rain"]:
        s = rain_on(s, me, t + W(0.5))
    out.append(s)
    return dict(shots=out, lines=["走出小区，路过早餐摊。", "等红灯，过马路。", "到公司，刷工卡。"])


NIGHT_PROPS = {  # 天黑了：楼里的窗亮了一部分，路灯打开
    "home": {"params": {"lit": 0.55, "off": "7"}}, "tower": {"params": {"lit": 0.6, "off": "7"}},
    "shop1": {"params": {"lit": 0.4, "off": "7"}}, "shop2": {"params": {"lit": 0.4, "off": "7"}},
    "shop3": {"params": {"lit": 0.4, "off": "7"}}, "shop4": {"params": {"lit": 0.4, "off": "7"}},
    "lamp1": {"params": {"on": 1}}, "lamp2": {"params": {"on": 1}},
}
NIGHT_LOOK = dict(dark=0.5, tint="#141830")
STREET_LAMPS = [{"xy": [149, 382], "r": 56, "squash": 0.8, "int": 1.0}, {"xy": [73, 511], "r": 56, "squash": 0.8, "int": 1.0}]


@beat("commute_pm", rain=False)
def commute_pm(v, ep):
    """下班路：天黑了，楼里的灯亮着；原路过马路，走回小区。rain=True 就是雨夜。"""
    out = []
    # ① 出写字楼，身后玻璃楼亮着一半
    me = person("me", *A("street", "tower_door"), pose="pack", view="down", over=PACK)
    t = walk(me, [A("street", "plaza")], W(0.2), 66)
    at(me, t, pose="stand", view="down")
    s = dict(set="street", dur=t + 0.1, camera=[{"t": 0, "x": 0, "y": 0}], fade_in=W(0.2), entities=[me],
             props=NIGHT_PROPS, lights=[{"xy": [108, 232], "r": 70, "squash": 0.7, "int": 1.0}], **NIGHT_LOOK)
    if v["rain"]:
        s = rain_on(s, me, t + 0.2, dark=0.45)
    out.append(s)
    # ② 过马路
    t_green = W(1.0)
    me = person("me", *A("street", "road_end"), pose="pack", view="down", over=PACK)
    t = walk(me, [A("street", "road_wait")], t_green, 66)
    at(me, t, pose="stand", view="down")
    tl1 = prop("tlight", 74, 414, params={"state": "r"})
    tl2 = prop("tlight", 142, 546, params={"state": "r"})
    at(tl1, t_green, params={"state": "g"})
    at(tl2, t_green, params={"state": "g"})
    car = prop("car", 246, 492, params={"color": "y"}, flip=True)
    at(car, W(0.9), x=-30, y=492, visible=False)
    s = dict(set="street", dur=t + 0.1, camera=[{"t": 0, "x": 0, "y": 240}], entities=[me, tl1, tl2, car],
             props=dict(NIGHT_PROPS, tl1={"visible": False}, tl2={"visible": False}), lights=STREET_LAMPS, **NIGHT_LOOK)
    if v["rain"]:
        s = rain_on(s, me, t, dark=0.45)
        s["entities"].append(prop("puddle", 80, 560, z=-1))
    out.append(s)
    # ③ 走回小区楼下
    me = person("me", 50, 772, pose="pack", view="down", over=PACK)
    t = walk(me, [(50, 906)], W(0.2), 66)
    t = walk(me, [A("street", "home_door")], t, 66)
    at(me, t + W(0.2), visible=False)
    s = dict(set="street", dur=t + W(0.6), camera=[{"t": 0, "x": 0, "y": 576}], fade_out=W(0.3), entities=[me],
             props=NIGHT_PROPS, lights=[{"xy": [108, 872], "r": 60, "squash": 0.7, "int": 1.0}], **NIGHT_LOOK)
    if v["rain"]:
        s = rain_on(s, me, t + W(0.2), dark=0.45)
    out.append(s)
    return dict(shots=out, lines=["下班。天已经黑了，楼里的灯还亮着一半。", "过马路，往回走。", "到小区门口了。"])


# ---------- 办公室 ----------
DESK_LIGHTS = ["ceiling", "ceiling2", "ceiling3", "mon1", "mon2"]
PACK = {"pack": "R"}


@beat("desk_morning")
def desk_morning(v, ep):
    """工位·上午：走到工位坐下，两个屏幕亮起来，开始敲键盘。"""
    me = person("me", *A("office", "door"), pose="pack", view="up", over=PACK, id="me")
    t = walk(me, [(24, 256)], W(0.2), 80)
    t = walk(me, [(104, 256), A("office", "seat")], t, 80)
    at(me, t, pose="sit_back", view="up")
    at(me, t + W(0.4), pose="type")
    return dict(shots=[dict(
        set="office", dur=t + W(2.0), entities=[me], dark=0.12, lights=DESK_LIGHTS,
    )], line="到工位了。两个屏幕亮起来，一天开始。")


@beat("ai_work", task="把登录接口改成异步的")
def ai_work(v, ep):
    """用 AI 干活：把活儿扔给 AI，它一行行回复；屏幕特写；看完靠回椅背点头。"""
    me = person("me", *A("office", "seat"), pose="type", view="up", id="me")
    desk = dict(set="office", dark=0.12, lights=DESK_LIGHTS)
    chat = {"type": "chat", "dur": W(5.2), "bg": "#12141c", "fx": [dict(
        fx="chat", xy=[10, 60], w=196, h=230, cps=18, lines=[
            {"who": "me", "text": v["task"]},
            {"who": "ai", "text": "好的，已经改好了：动了 3 个文件，顺便补了两个测试。"},
            {"who": "ai", "text": "需要我再写一下提交说明吗？"}])]}
    nod = person("me", *A("office", "seat"), pose="sit_back", view="up", id="me")
    at(nod, W(0.5), bob=1)
    at(nod, W(1.3), bob=0)
    return dict(shots=[dict(desk, dur=W(1.8), entities=[me]), chat,
                        dict(desk, dur=W(2.4), entities=[nod],
                             fx=[{"fx": "say", "xy": [108, 174], "text": "不用，提交了。", "t": [W(0.5), W(2.0)]},
                                 {"fx": "twinkle", "xy": [122, 184], "color": "white"}])],
                lines=["打开 AI，把活儿扔给它。", "", "看一眼，没问题，提交。"])


@beat("desk_afternoon", overtime=False)
def desk_afternoon(v, ep):
    """工位·下午：窗外的光变黄，同事陆续走了，起身伸个懒腰下班。overtime=True 就走不了。"""
    t_dusk = W(2.2)
    me = person("me", *A("office", "seat"), pose="type", view="up", id="me")
    c1 = person("c1", 48, 146, pose="sit_back", view="up")
    at(c1, W(1.0), pose="stand", view="down", blink=True, x=48, y=172)
    walk(c1, [(24, 200), (24, 360)], W(1.2), 84)
    at(c1, arrive(c1), visible=False)
    c2 = person("c2", 176, 146, pose="sit_back", view="up")
    at(c2, W(2.0), pose="stand", view="down", blink=True, x=176, y=174)
    walk(c2, [(196, 174), (208, 360)], W(2.2), 84)
    at(c2, arrive(c2), visible=False)
    wins = [prop("window_wide", 60, 50, params={"kind": "day"}), prop("window_wide", 160, 50, params={"kind": "day"})]
    for w in wins:
        at(w, t_dusk, params={"kind": "dusk"})
    base = dict(set="office", tint="#2a2038", entities=[me, c1, c2] + wins, lights=DESK_LIGHTS,
                props={"c1": {"visible": False}, "c2": {"visible": False}, "win1": {"visible": False}, "win2": {"visible": False}})
    if v["overtime"]:
        for w in wins:
            at(w, W(5.0), params={"kind": "night"})
        return dict(shots=[dict(base, dur=W(7.0),
                                dark=[{"t": 0, "v": 0.12}, {"t": t_dusk, "v": 0.12}, {"t": W(5.6), "v": 0.5}])],
                    line="同事都走了。窗外的光变黄，又变黑。我还在。")
    t_up = W(2.8)
    at(me, t_up, x=108, y=230, pose="stretch", view="down", blink=True)
    t = walk(me, [(108, 256), (24, 256), (24, 360)], t_up + W(0.9), 84, pose="pack", over=PACK)
    at(me, t, visible=False)
    return dict(shots=[dict(base, dur=t + 0.1,
                            dark=[{"t": 0, "v": 0.12}, {"t": t_dusk, "v": 0.12}, {"t": t_dusk + W(1.2), "v": 0.36}])],
                line="下午，窗外的光慢慢变黄。同事一个个走了。")


# ---------- 食堂 ----------
def _to_table(seat):
    """从窗口下方绕到座位：先往下走到两排桌子中间的过道。"""
    return [(104, 136), (104, 226), (seat[0], 226), tuple(seat)]


def _leave(e, x, t, speed=60):
    """打完饭的路人：往下一拐，走出画面。"""
    walk(e, [(x, 142)], t, speed)
    at(e, arrive(e), visible=False)


def _sit_eat(me, t):
    """坐下，稍等一下开始吃（头一点一点）。"""
    at(me, t, pose="sit_back", view="up")
    at(me, t + W(0.4), pose="type")


def _table_tray(x, dishes, t):
    """桌子上的餐盘，在人坐下的时候出现。"""
    e = prop("tray", x, 166, ys=172.2, params={"dishes": dishes}, visible=False)
    at(e, t, visible=True)
    return e


def _bowl(t):
    """桌上的一碗面，坐下时出现。"""
    e = prop("bowl", 60, 166, ys=172.2, params={"food": "y"}, visible=False)
    at(e, t, visible=True)
    return e


@beat("breakfast", meal="包子 · 白粥")
def breakfast(v, ep):
    """早餐：食堂排队，阿姨打饭，端着餐盘找位子坐下吃。"""
    line = A("cafeteria", "line")
    me = person("me", *line[0], pose="stand", view="side", flip=True, id="me")
    c2 = person("c2", *line[3], pose="stand", view="side", flip=True)
    walk(c2, [line[4]], 0, 44)
    _leave(c2, line[4][0], W(0.65))
    c3 = person("c3", *line[2], pose="stand", view="side", flip=True)
    walk(c3, [line[3]], W(0.6), 44)
    walk(c3, [line[4]], W(1.2), 44)
    _leave(c3, line[4][0], W(1.85))
    t = walk(me, [line[1]], W(0.6), 44)
    t = walk(me, [line[2]], t, 44)
    t_get = walk(me, [line[3]], t, 44)
    at(me, t_get, pose="stand", view="up")
    t = walk(me, _to_table(A("cafeteria", "seat")), t_get + W(0.7), 92)
    _sit_eat(me, t)
    dishes = ["[", "y", "W"]
    return dict(shots=[dict(
        set="cafeteria", dur=t + W(1.6),
        entities=[me, c2, c3, carried("tray", me, 0, 4, t_get + W(0.3), t, {"dishes": dishes}),
                  _table_tray(60, dishes, t)] + meal_pans("[[yWno["),
        fx=[board(f"早餐：{v['meal']}")] + steam_row(),
        lights=CANTEEN_LIGHTS, dark=0.06, props={"board": {"params": {}}},
    )], line=f"食堂排队打早餐。{v['meal']}。")


@beat("lunch", dishes="番茄炒蛋 · 青菜 · 红烧肉", together=True)
def lunch(v, ep):
    """午饭：队排得更长；一个人坐，或者和同事拼桌。"""
    line = A("cafeteria", "line")
    me = person("me", *line[0], pose="stand", view="side", flip=True, id="me")
    npcs, c1_tray = [], []
    for who, start in (("c1", 1), ("c2", 2), ("c3", 3), ("p2", 4)):
        e = person(who, *line[start], pose="stand", view="side", flip=True)
        t = 0.0
        for k in range(4 - start):  # 一步步挪到窗口
            t = walk(e, [line[start + 1 + k]], t + W(0.05), 44)
        if who == "c1" and v["together"]:
            at(e, t, pose="stand", view="down")
            t0 = t
            t = walk(e, [(line[4][0], 128), (156, 128), A("cafeteria", "seat2_across")], t + W(0.3), 92)
            at(e, t, pose="eat", view="down")
            c1_tray = [carried("tray", e, 0, 4, t0 + W(0.2), t, {"dishes": ["}", ">"]}),
                       _table_tray(166, ["}", ">"], t)]
        else:
            _leave(e, line[4][0], t + W(0.05))
        npcs.append(e)
    t = 0.0
    for k in range(4):
        t = walk(me, [line[1 + k]], t + W(0.02), 44)
    t_get = t
    at(me, t_get, pose="stand", view="up")
    t = walk(me, _to_table(A("cafeteria", "seat2")), t_get + W(0.5), 92)
    _sit_eat(me, t)
    dishes = ["{", "}", "["]
    on_table = [carried("tray", me, 0, 4, t_get + W(0.3), t, {"dishes": dishes}), _table_tray(146, dishes, t)]
    on_table += c1_tray
    return dict(shots=[dict(
        set="cafeteria", dur=t + W(1.6),
        entities=[me] + npcs + on_table + meal_pans("{}[yyno["),
        fx=[board(f"午餐：{v['dishes']}", 6.4)] + steam_row(),
        lights=CANTEEN_LIGHTS, dark=0.06, props={"board": {"params": {}}},
    )], line="食堂排队。" + ("今天和同事拼桌。" if v["together"] else "今天还是一个人吃。"))


@beat("dinner", food="一碗面")
def dinner(v, ep):
    """晚饭：食堂人少了，吃面。"""
    line = A("cafeteria", "line")
    me = person("me", *line[4], pose="stand", view="up", id="me")
    t = walk(me, _to_table(A("cafeteria", "seat")), W(0.5), 92)
    _sit_eat(me, t)
    p4 = person("p4", *A("cafeteria", "seat2_across"), pose="eat", view="down")
    return dict(shots=[dict(
        set="cafeteria", dur=t + W(1.8), entities=[me, p4,
            _bowl(t),
            prop("tray", 156, 166, ys=172.2, params={"dishes": ["}", ">"]})] + meal_pans("{}[yyno["),
        fx=[board("晚餐：面条 · 饺子 · 盖浇饭", 6.4), dict(fx="steam", xy=[60, 158], n=1)] + steam_row((60, 108, 156)),
        lights=CANTEEN_LIGHTS, dark=0.06, props={"board": {"params": {}}},
    )], line=f"晚饭还在食堂解决，{v['food']}。")


# ---------- 夜里 ----------
@beat("walk_pm", speed=30)
def walk_pm(v, ep):
    """散步：夜里的河边步道，路灯亮着，走得比上班慢。speed 是步速（像素/秒）。"""
    dur = W(6.0)
    y = A("riverside", "path_y")
    me = person("me", 20, y + 2, pose="pocket", view="side")
    walk(me, [(20 + v["speed"] * 6, y + 2)], 0, v["speed"])
    jogger = person("jogger", 4, y - 4, pose="walk", view="side", nocheck=True)
    walk(jogger, [(460, y - 4)], 0, 110)
    walker = person("p3", 420, y - 12, pose="walk", view="side")
    walk(walker, [(60, y - 12)], 0, 50)
    dancers = [person("dancer", x, 292 - (i % 2) * 4, pose="stand", view="up", bob=1)  # 草地上跳广场舞的
               for i, x in enumerate((236, 252, 268))]
    return dict(shots=[dict(
        set="riverside", dur=dur, camera=[{"t": 0, "x": 0, "y": 0}, {"t": dur, "x": 120, "y": 0}],
        entities=[me, jogger, walker, carried("dog", walker, 14, 0)] + dancers,
        lights=list(SETS["riverside"]["lights"].values()) + [{"xy": [252, 290], "r": 46, "squash": 0.7, "int": 0.9}],
        dark=0.5, tint="#1a1430",
    )], line="下了班，去河边走走。走得比上班慢多了。")


@beat("phone_night", t0="22:00", t1="01:00")
def phone_night(v, ep):
    """刷手机：黑掉的房间，坐在床沿刷，不知不觉就躺下了。闹钟从 t0 走到 t1。"""
    t_lie = W(2.8)
    me = person("me_home", *A("bedroom", "bed_edge"), pose="sit_phone", view="down", id="me")
    at(me, t_lie, visible=False)
    head = person("me_home", *A("bedroom", "bed_head"), pose="lie_phone", view="down", visible=False, ys=136.1)
    at(head, t_lie, visible=True)
    bed = prop("bed", 30, 136)
    at(bed, t_lie, sprite="bed_occ")
    phone = prop("phone", 43, 96, ys=136.3, visible=False)
    at(phone, t_lie, visible=True)
    glow = {"cool": True, "int": 0.95, "flicker": 0.12}
    return dict(shots=[dict(
        set="bedroom", dur=W(6.0), dark=0.82,
        props={"bed": {"visible": False}, "window": {"params": {"kind": "night"}}, "phone": {"visible": False}},
        entities=[me, head, bed, phone],
        fx=[{"fx": "tinytext", "xy": ALARM_DIGITS, "t0": v["t0"], "t1": v["t1"], "color": "R"}],
        lights=[L("bedroom", "window"), ALARM_LIGHT,
                dict(glow, follow="me", off=[0, -12], r=38, t=[0, t_lie]),
                dict(glow, xy=[44, 94], r=34, t=[t_lie, 999])],
    )], line=f"回到房间，往床沿一坐，刷手机。再抬头，已经 {v['t1']} 了。")


@beat("late_sleep", clock="01:30")
def late_sleep(v, ep):
    """晚睡：放下手机去洗漱，回来躺下，关灯。clock 是躺下的时间。"""
    me = person("me_home", *A("bathroom", "sink"), pose="brush", view="up")
    s1 = dict(set="bathroom", dur=W(1.4), entities=[me], lights=["ceiling"], dark=0.7)
    me = person("me_home", *A("bedroom", "door"), pose="walk", view="down")
    t = walk(me, [(196, 206), A("bedroom", "center"), A("bedroom", "bed_edge")], 0, 104)
    at(me, t, visible=False)
    head = person("me_home", *A("bedroom", "bed_head"), pose="sleep", view="side", visible=False, ys=136.1)
    at(head, t, visible=True)
    bed = prop("bed", 30, 136)
    at(bed, t, sprite="bed_occ")
    return dict(shots=[s1, dict(
        set="bedroom", dur=t + W(2.0), fade_out=W(0.6),
        props={"bed": {"visible": False}, "window": {"params": {"kind": "night"}}},
        entities=[me, head, bed],
        fx=[{"fx": "zzz", "xy": [36, 92], "t": [t + W(0.5), 999]},
            {"fx": "tinytext", "xy": ALARM_DIGITS, "text": v["clock"], "color": "R"}],
        lights=[L("bedroom", "ceiling", t=[0, t + W(0.4)]), L("bedroom", "window"), ALARM_LIGHT],
        dark=[{"t": 0, "v": 0.42}, {"t": t + W(0.4), "v": 0.42}, {"t": t + W(1.0), "v": 0.84}],
    )], lines=["终于放下手机，去洗漱。", "躺下。明天还要上班。"])


@beat("end", motto="明天也要上班")
def end(v, ep):
    """片尾：黑屏上写着日期和一句话。"""
    return dict(shots=[{"type": "text", "dur": 2.5, "lines": [ep.get("date", ""), v["motto"]]}], line="")
