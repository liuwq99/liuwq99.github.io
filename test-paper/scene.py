# -*- coding: utf-8 -*-
"""场景：剪纸背景、镜头与视差、小人的运动路线和时间线，以及画出一帧的 frame(t)。

- 世界坐标（逻辑像素，y 向下），地面线 y=700；背景在 x 方向从 -320 画到 1020，
  镜头移动时不露空白。
- 镜头 = (cx, cy, z)，在四个关键点之间用 Catmull-Rom 平滑插值。
- 每样东西有深度 d（越小越远），世界点 p 画到屏幕：
      zd = 1 + (z − 1) × d
      屏幕 = (p − (270,480) − ((cx,cy) − (270,480)) × d) × zd + (270,480)
  镜头移动/推近时，远处的太阳几乎不动，近处的树和地面移动、放大得更多。
- 每一帧都按公式重新计算、重新画，不做位图缩放。
"""

import math

from canvas import Paper, bezier, zigzag_arc, moon, make_noise
import puppet

# ---------- 调色板（只用任务给定的颜色） ----------
SKY = "#BDE4F2"
SUN, SUN_IN = "#E8452C", "#F0603A"
CLOUD = "#FFFFFF"
M_BACK, M_FRONT = "#8FB8A8", "#5E9E8C"
TREE, TRUNK = "#3F9A55", "#7A4B2A"
GROUND, GROUND_EDGE, GRASS_FG = "#8CC153", "#6FA33E", "#5C8F2E"
GROUND_Y = 700
FLOWER_WHITE, FLOWER_YELLOW = "#FFFFFF", "#F0603A"   # 调色板里没有黄色，用太阳内圆色代替

DEPTH = dict(sun=0.05, cloud=0.1, hill_back=0.25, hill_front=0.4,
             tree=0.7, ground=1.0, grass=1.35, puppet=1.0)

# ---------- 镜头关键点：(时间, cx, cy, z) ----------
CAM_KEYS = [(0, 230, 480, 1.0), (4, 400, 480, 1.0), (7.5, 333, 610, 1.9), (10, 336, 588, 3.0)]


def _ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def camera(t):
    """镜头关键点之间 Catmull-Rom 平滑插值。"""
    t = min(max(t, CAM_KEYS[0][0]), CAM_KEYS[-1][0])
    i = 0
    while i < len(CAM_KEYS) - 2 and t >= CAM_KEYS[i + 1][0]:
        i += 1
    p0 = CAM_KEYS[max(0, i - 1)]
    p1, p2 = CAM_KEYS[i], CAM_KEYS[i + 1]
    p3 = CAM_KEYS[min(len(CAM_KEYS) - 1, i + 2)]
    u = (t - p1[0]) / (p2[0] - p1[0])

    def cr(a, b, c, d):
        return 0.5 * (2 * b + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u ** 3)

    return (cr(p0[1], p1[1], p2[1], p3[1]), cr(p0[2], p1[2], p2[2], p3[2]), cr(p0[3], p1[3], p2[3], p3[3]))


def make_T(cam, d):
    """深度 d 的视差变换：世界 → 屏幕逻辑。T.s = zd，圆的半径等要乘它。"""
    z = cam[2]
    zd = 1 + (z - 1) * d
    ox = (cam[0] - 270) * d
    oy = (cam[1] - 480) * d

    def T(p):
        return ((p[0] - 270 - ox) * zd + 270, (p[1] - 480 - oy) * zd + 480)

    T.s = zd
    return T, zd


def _poly(paper, T, pts, fill, shadow=True):
    paper.poly([T(p) for p in pts], fill, shadow=shadow)


# ---------- 背景元素 ----------
def draw_sun(paper, T, zd):
    _poly(paper, T, zigzag_arc(430, 150, 56, 84, 12), SUN)     # 12 条锯齿光芒
    paper.circle(T((430, 150)), 46 * zd, SUN_IN)


def draw_clouds(paper, T, zd, t):
    """一朵云 = 两个圆 + 中间连接块，底下一条平边。"""
    for cx, cy in ((120, 210), (330, 120)):
        x, y = cx + 6 * t, cy
        paper.circle(T((x, y)), 22 * zd, CLOUD)
        paper.circle(T((x + 26, y - 10)), 28 * zd, CLOUD)
        paper.poly([T((x - 10, y + 16)), T((x - 10, y - 4)), T((x + 26, y - 8)), T((x + 26, y + 16))], CLOUD)


HILLS_BACK = ((-320, 60, 170), (-40, 380, 235), (300, 1020, 155))
HILLS_FRONT = ((-180, 240, 115), (150, 560, 145), (480, 1020, 90))


def hill_pts(x0, x1, h):
    pts = bezier([(x0, GROUND_Y), ((x0 + x1) / 2, GROUND_Y - 2 * h), (x1, GROUND_Y)], 16)
    return pts + [(x1, GROUND_Y + 20), (x0, GROUND_Y + 20)]


def draw_hills(paper, T, back):
    if back:
        for x0, x1, h in HILLS_BACK:
            _poly(paper, T, hill_pts(x0, x1, h), M_BACK)
    else:
        for x0, x1, h in HILLS_FRONT:
            _poly(paper, T, hill_pts(x0, x1, h), M_FRONT)


def draw_tree(paper, T, zd, x):
    _poly(paper, T, [(x - 7, GROUND_Y), (x + 7, GROUND_Y), (x + 4, 630), (x - 4, 630)], TRUNK)
    for cx, cy, r in ((x, 585, 40), (x - 30, 614, 30), (x + 30, 612, 30)):
        _poly(paper, T, zigzag_arc(cx, cy, r - 5, r + 7, 20), TREE)
    for mx, my, ms in ((x - 12, 578, 0.3), (x + 15, 594, 0.3), (x - 20, 604, 0.26), (x + 6, 570, 0.24)):
        _poly(paper, T, moon(mx, my, 8, ms), SKY, shadow=False)


TREES = (60, 300, 520)


def draw_ground(paper, T, zd):
    _poly(paper, T, [(-320, GROUND_Y), (1020, GROUND_Y), (1020, 960), (-320, 960)], GROUND)
    _poly(paper, T, [(-320, GROUND_Y), (1020, GROUND_Y), (1020, 712), (-320, 712)], GROUND_EDGE)
    for i in range(26):                                  # 深色边上的小草三角
        x = -300 + i * 51 + 8 * math.sin(i * 3.7)
        _poly(paper, T, [(x - 5, GROUND_Y + 10), (x, GROUND_Y - 2), (x + 5, GROUND_Y + 10)], GRASS_FG)
    for i in range(14):                                  # 小花：白与"黄"（太阳内圆色）交替，带细花茎
        x = -280 + i * 95 + 20 * math.sin(i * 2.1)
        col = FLOWER_WHITE if i % 2 else FLOWER_YELLOW
        paper.line([T((x, GROUND_Y + 4)), T((x, GROUND_Y + 26))], 2, GRASS_FG)
        paper.circle(T((x, GROUND_Y + 30)), 4.5 * zd, col)


def draw_grass(paper, T):
    """前景草：沿画面底边几片较大的草叶（深度最近，移动最快）。"""
    for i in range(12):
        x = -300 + i * 118 + 30 * math.sin(i * 1.7)
        h = 150 + 45 * math.sin(i * 2.9)
        pts = bezier([(x, 960), (x - 22, 960 - h * 0.55), (x - 6, 960 - h)], 8)
        pts += bezier([(x - 6, 960 - h), (x + 16, 960 - h * 0.5), (x + 24, 960)], 8)[1:]
        _poly(paper, T, pts, GRASS_FG)


# ---------- 小人的运动和时间线 ----------
STAND = puppet.POSES["站立"]
RAISE = puppet.POSES["举手"]


def puppet_x(t):
    """0 到 4 秒从 x=-60 走到 330，最后稍微减速停下。"""
    if t >= 4:
        return 330.0
    return -60 + 390 * _ease(t / 4)


def puppet_pose(t):
    """姿势：走路循环 → 平滑停住 → 举手挥手 → 放下。眼睛和嘴的时间线在这里。"""
    if t < 4:
        return dict(puppet.walk_pose(t))
    if t < 4.4:
        return puppet.lerp_pose(puppet.walk_pose(4), STAND, (t - 4) / 0.4)
    pose = dict(STAND)
    if 4.6 <= t < 7.3:                                   # 举起 → 挥手 → 放下
        if t < 5.0:
            w = _ease((t - 4.6) / 0.4)
        elif t < 6.8:
            w = 1.0
        else:
            w = 1.0 - _ease((t - 6.8) / 0.5)
        wave = dict(RAISE)
        wave["farmN"] = 20 + (math.sin((t - 5.0) * math.pi * 2 * 1.4) + 1) / 2 * 25
        pose = puppet.lerp_pose(pose, wave, w)
    return pose


def puppet_expr(t):
    """表情：4.6-4.75 和 8.4-8.55 各眨一次眼；5.0 秒起嘴从平静变成微笑。"""
    eye = "closed" if (4.6 <= t < 4.75 or 8.4 <= t < 8.55) else "open"
    m = min(1.0, max(0.0, (t - 5.0) / 0.3))
    return (eye, m)


# ---------- 画出一帧 ----------
def frame(t, noise=None):
    cam = camera(t)
    paper = Paper()
    Td = {name: make_T(cam, d) for name, d in DEPTH.items()}

    T, zd = Td["sun"]
    draw_sun(paper, T, zd)
    T, zd = Td["cloud"]
    draw_clouds(paper, T, zd, t)
    T, zd = Td["hill_back"]
    draw_hills(paper, T, back=True)
    T, zd = Td["hill_front"]
    draw_hills(paper, T, back=False)
    T, zd = Td["tree"]
    for x in TREES:
        draw_tree(paper, T, zd, x)
    T, zd = Td["ground"]
    draw_ground(paper, T, zd)

    T = Td["puppet"][0]                                  # 小人：深度 1
    pose = puppet_pose(t)
    x = puppet_x(t)
    puppet.draw(paper, T, pose, puppet_expr(t), hip_x=x)

    T, zd = Td["grass"]
    draw_grass(paper, T)
    return paper.render(SKY, noise)
