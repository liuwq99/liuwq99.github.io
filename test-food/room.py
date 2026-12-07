# -*- coding: utf-8 -*-
"""房间与门：第一人称看到的这间房间，和门口推门的那一幕。

- door       ：门口的整幅画面（镜头类型 "art"，216x384）。门被推开，房间里的光透出来。
- walk_reveal：门打开之后的一整段连续镜头（art，每帧按"离桌子多远"重新画一遍房间，
               像素大小始终一致）：从门口出发不断走近桌子，停在碗的特写位置，
               接着盖子掀开、热气涌出、出现标签，中间不切镜头。
               画面用一点透视公式直接画（灭点在画面中央），所有物体落在地面上；
               碗在远处用简化画法，镜头停稳后换精画，位置颜色完全衔接。

房间布局（世界坐标，米）：床靠后墙横放（左半），桌子在中间偏右，椅子在桌边，
后墙正中一扇大窗，窗外蓝天白云绿地，是房间里最亮的部位。
颜色全部低饱和，鲜艳的只有窗外的蓝天绿地和碗里的食物。
"""

import math

from PIL import Image, ImageChops, ImageDraw

import foods
from assets import _hash, rgb
from engine import art, draw_text

# ---------- 房间用色：低饱和，整体明亮 ----------
WALL, WALL_HI, WALL_LO = "#5f5749", "#6d6556", "#4d463c"      # 墙：灰褐
SIDE, SIDE_LO = "#4a443b", "#37322b"                          # 侧墙更暗
CEIL, CEIL_LO = "#3b362f", "#2f2b25"                          # 天花板
FLOOR, FLOOR_HI, FLOOR_LO = "#5a4b3d", "#6b5b4a", "#403427"   # 木地板
WOOD, WOOD_HI, WOOD_LO = "#83684b", "#93795a", "#614c33"      # 桌椅木头
WOOD_TOP = "#7a6442"                                          # 桌面
BED_SHEET, BED_FRAME = "#cfc8b8", "#6e5e48"                   # 床单、床架
QUILT, QUILT_LO = "#6e7c92", "#59677c"                        # 被子：灰蓝
PILLOW, PILLOW_LO = "#ddd6c6", "#b9b1a0"                      # 枕头
# 碗：浅色（米白），衬得食物的颜色更突出
BOWL_BODY, BOWL_HI, BOWL_LO = "#e6dcc3", "#f4ecd8", "#c3b79b"
BOWL_RIM, BOWL_IN, BOWL_FOOT = "#efe6d1", "#c9bda1", "#cfc3a8"
BOWL_LINE, BOWL_LINE2 = "#b3a68a", "#8fa08e"                  # 碗沿装饰线
LID, LID_HI, LID_MID = "#e9e0c9", "#f4ecd8", "#d8ccb0"        # 碗盖
LAMP_SHADE, LAMP_GLOW = "#5a4f44", "#f4dfae"
# 窗外：房间里唯一的大片鲜艳颜色
SKY, CLOUD = "#4fa8e0", "#f2f1e8"
GRASS, GRASS_LO, GRASS_HI = "#58a840", "#3e8a30", "#7cc455"
FRAME_W, FRAME_W_HI = "#4e4238", "#665448"                    # 窗框
# 热气：白色波浪竖线，从下往上渐渐变淡
STEAM_C = ("#fbf7ee", "#e6e1d6", "#cdc8bb", "#b3ae9f")

# ---------- 门口那一幕的用色 ----------
C_WALL, C_WALL_LO = "#3e3933", "#302b25"
C_CEIL, C_FLOOR, C_FLOOR_LO = "#2c2822", "#221d17", "#161210"
FRAME, FRAME_HI, FRAME_SH = "#584a3d", "#6e5f4e", "#2a251f"
DOOR, DOOR_HI, DOOR_LO = "#6e5838", "#82704c", "#544327"
DOOR_LINE = "#3f301d"
HANDLE = "#c9b98a"
R_WALL, R_WAIN, R_FLOOR, R_FLOOR_LO = "#c9b28e", "#b09268", "#a8845c", "#8e6c48"
LAMP_HALO, SPILL, SPILL_HI = "#f4e2b0", "#caa264", "#e2c48c"

BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def _ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _dither(d, x, y, k, col):
    if BAYER[int(y) % 4][int(x) % 4] < k * 16:
        d.point((round(x), round(y)), fill=rgb(col))


def _glow(d, cx, cy, rx, ry, k, col):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        for x in range(int(cx - rx), int(cx + rx) + 1):
            g = 1 - math.hypot((x - cx) / rx, (y - cy) / ry)
            if g > 0.08:
                _dither(d, x, y, g * k, col)


# ---------- 门（art 镜头） ----------
def door_draw(T):
    im = Image.new("RGB", (216, 384))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 215, 87], fill=rgb(C_CEIL))
    d.rectangle([0, 88, 215, 321], fill=rgb(C_WALL))
    d.rectangle([0, 322, 215, 383], fill=rgb(C_FLOOR))
    for y in range(0, 88, 21):
        d.line([(0, y), (215, y)], fill=rgb(C_WALL_LO))
    for x in range(18, 216, 42):
        d.line([(x, 88), (x, 321)], fill=rgb(C_WALL_LO))
    for y in range(322, 384, 18):
        d.line([(0, y), (215, y)], fill=rgb(C_FLOOR_LO))
    for i in range(90):
        _dither(d, _hash(i, 1, 3) * 216, 90 + _hash(i, 2, 3) * 228, 0.5, C_WALL_LO)
    for i in range(120):
        _dither(d, _hash(i, 3, 3) * 216, 324 + _hash(i, 4, 3) * 57, 0.6, C_FLOOR_LO)
    d.rectangle([51, 78, 165, 330], outline=rgb(FRAME), width=9)
    d.rectangle([57, 84, 162, 327], outline=rgb(FRAME_HI))
    d.rectangle([60, 87, 156, 321], fill=rgb(FRAME_SH))
    e = _ease((T - 0.35) / 1.05)
    w = max(6, round(96 * (1 - 0.94 * e)))
    top = 87 + round(6 * e)
    x1 = 60 + w
    if 63 < x1 < 156:
        d.rectangle([x1, top, 156, 234], fill=rgb(R_WALL))
        d.rectangle([x1, 237, 156, 276], fill=rgb(R_WAIN))
        d.rectangle([x1, 279, 156, 321], fill=rgb(R_FLOOR))
        gcx = (x1 + 156) / 2
        _glow(d, gcx, 156, min(42, (156 - x1) / 2 + 6), 27, 0.85, LAMP_HALO)
        for xx in range(x1 + 6, 156, 27):
            d.line([(xx, 237), (xx, 276)], fill=rgb(R_WAIN))
            d.line([(xx, 279), (xx, 321)], fill=rgb(R_FLOOR_LO))
        d.line([(x1, 321), (156, 321)], fill=rgb(SPILL_HI))
    if w >= 12:
        d.rectangle([60, top, x1, 321], fill=rgb(DOOR))
        d.line([(60, top), (x1, top)], fill=rgb(DOOR_HI))
        d.line([(60, top), (60, 321)], fill=rgb(DOOR_LO))
        if w >= 42:
            d.rectangle([72, top + 21, x1 - 12, 186], outline=rgb(DOOR_LINE), width=3)
            d.rectangle([72, 216, x1 - 12, 300], outline=rgb(DOOR_LINE), width=3)
        if w >= 24:
            d.rectangle([x1 - 12, 192, x1 - 6, 207], fill=rgb(HANDLE))
        if e > 0.15:
            d.line([(x1 - 2, top), (x1 - 2, 321)], fill=rgb("#e8d2a0"), width=2)
    if e > 0.2:
        kk = min(1.0, (e - 0.2) / 0.5)
        for y in range(322, 384):
            spread = (y - 322) * 1.65 + 6
            k = max(0.0, 1 - (y - 322) / 66) * kk
            for x in range(max(3, round(x1 - spread * 0.4)), min(215, round(159 + spread))):
                _dither(d, x, y, k * 0.9, SPILL_HI if y < 339 else SPILL)
    if e > 0.3:
        for i in range(90):
            _dither(d, 168 + _hash(i, 6, 3) * 24, 108 + _hash(i, 7, 3) * 210,
                    0.55 * min(1.0, (e - 0.3) / 0.6), "#8a744e")
    return im


@art("door")
def door(t, frame, fps, d):
    im = door_draw(t)
    if t > 1.35:
        ramp = min(1.0, (t - 1.35) / 0.25)
        dy = round(4 * ramp * math.sin((t - 1.35) * 13))
        out = Image.new("RGB", (216, 392))
        out.paste(im, (0, dy))
        return out.crop((0, 0, 216, 384))
    return im


# ---------- 房间：一点透视，每帧按离桌子的远近重画 ----------
FOCAL, H_CAM = 170.0, 1.49            # 焦距、视高（米）
Z_WALL, ROOM_HW = 4.4, 2.0            # 后墙的深度、房间半宽
Z_CAM0, Z_CAM1 = 0.3, 2.465           # 相机：从门口走到碗前
HOR0, HOR1 = 150.0, -9.6              # 地平线（灭点）：走近时视线逐渐向下
WIN = dict(x=0.75, y0=0.95, y1=2.35)  # 窗：后墙正中，2x2 四格
BED = dict(x0=-2.0, x1=-0.3, z0=3.3, z1=4.3, h=0.45)     # 床：靠后墙横放，占左半
DESK = dict(x0=0.15, x1=1.1, z0=2.9, z1=3.7, h=0.75)     # 桌：中间偏右
BOWL_W = dict(x=0.65, z=3.2, y=0.80, r=0.32)             # 碗：桌中央
CHAIR = dict(x0=1.4, x1=1.75, z0=3.15, z1=3.4, seat=0.45, back=0.95)   # 椅：桌边
X_CAM1 = 0.65                        # 相机最后对准碗（碗的世界 x）


def _cam(p):
    """相机参数：p 0=门口 1=碗前。horizon（地平线）随低头从 150 移到 -9.6。"""
    e = _ease(p)
    return dict(hor=HOR0 + (HOR1 - HOR0) * e, zc=Z_CAM0 + (Z_CAM1 - Z_CAM0) * e,
                xc=X_CAM1 * e, e=e)


def _proj(cam, x, y, z):
    """世界一点 → 画面像素。所有物体都从这里落位，脚踩在地面上。"""
    dist = max(0.12, z - cam["zc"])
    k = FOCAL / dist
    return 108 + (x - cam["xc"]) * k, cam["hor"] + (H_CAM - y) * k


def _quad(d, pts, fill):
    d.polygon([(round(x), round(y)) for x, y in pts], fill=rgb(fill))


def _wall_shell(d, cam):
    """天花板、后墙、窗、侧墙、地板、地板缝：走近和特写两段共用，衔接才不会跳。"""
    hor, zc = cam["hor"], cam["zc"]
    d.rectangle([0, 0, 215, 383], fill=rgb(WALL))
    # 后墙
    wx0, _ = _proj(cam, -ROOM_HW, 0, Z_WALL)
    wx1, wy_foot = _proj(cam, ROOM_HW, 0, Z_WALL)
    _, wy_top = _proj(cam, 0, 2.8, Z_WALL)
    d.rectangle([round(wx0), round(wy_top), round(wx1), round(wy_foot)], fill=rgb(WALL))
    d.line([(round(wx0), round(wy_top)), (round(wx1), round(wy_top))], fill=rgb(WALL_HI))
    for x in range(round(wx0) + 4, round(wx1) - 3, 18):   # 后墙的暗纹
        for y in range(round(wy_top) + 4, round(wy_foot) - 3, 5):
            _dither(d, x + (y // 5 % 2) * 3, y, 0.12, WALL_LO)
    _window(d, cam)
    # 侧墙：从后墙两角摊到镜头两侧
    nlx = 108 + (-ROOM_HW - cam["xc"]) * FOCAL / 0.35
    nrx = 108 + (ROOM_HW - cam["xc"]) * FOCAL / 0.35
    _quad(d, [(wx0, wy_top), (wx0, wy_foot), (nlx, 384), (nlx, 0)], SIDE)
    _quad(d, [(wx1, wy_top), (wx1, wy_foot), (nrx, 384), (nrx, 0)], SIDE)
    for xx0, xx1 in ((nlx, wx0), (wx1, nrx)):
        d.line([(round(xx0), 0), (round(xx1), round(wy_top))], fill=rgb(SIDE_LO))
        d.line([(round(xx0), 384), (round(xx1), round(wy_foot))], fill=rgb(SIDE_LO))
    # 天花板：从画面顶延到后墙顶，越走近越少
    _quad(d, [(nlx, 0), (nrx, 0), (wx1, wy_top), (wx0, wy_top)], CEIL)
    for y in range(max(0, int(wy_top) - 40), max(1, int(wy_top)), 10):
        t = (y - 0) / max(1, wy_top)
        xa, xb = nlx * (1 - t) + wx0 * t, nrx * (1 - t) + wx1 * t
        d.line([(round(xa), y), (round(xb), y)], fill=rgb(CEIL_LO))
    # 地板：墙脚以下一大片
    _quad(d, [(nlx, 384), (nrx, 384), (wx1, wy_foot), (wx0, wy_foot)], FLOOR)
    for i in range(-3, 4):                               # 顺着的板缝：往灭点收
        a = _proj(cam, i * 0.5 + cam["xc"] * 0, 0, Z_WALL)
        b = _proj(cam, i * 0.5, 0, max(zc + 0.32, 1.1))
        d.line([(round(a[0]), round(a[1])), (round(b[0]), round(b[1]))], fill=rgb(FLOOR_LO))
    for zz in (4.0, 3.6, 3.2, 2.8, 2.4, 2.0, 1.6, 1.2):  # 横着的板缝：越近越疏
        if zz <= zc + 0.3:
            continue
        a = _proj(cam, -ROOM_HW, 0, zz)
        b = _proj(cam, ROOM_HW, 0, zz)
        d.line([(round(a[0]), round(a[1])), (round(b[0]), round(b[1]))], fill=rgb(FLOOR_LO))
    for i in range(140):                                 # 地板的杂点
        zz = zc + 0.4 + _hash(i, 11, 4) * (Z_WALL - zc)
        x, y = _proj(cam, (_hash(i, 12, 4) - 0.5) * 4, 0, zz)
        if 0 <= y < 384:
            _dither(d, x, y, 0.25, FLOOR_HI if i % 3 else FLOOR_LO)
    d.line([(round(wx0), round(wy_foot)), (round(wx1), round(wy_foot))], fill=rgb(WOOD_LO))  # 踢脚线
    # 窗光洒进房间：地板上一摊亮
    gx, gy = _proj(cam, 0.1 - cam["xc"] * 0.4, 0, max(zc + 0.9, 1.9))
    _glow(d, gx, gy, 60, 18, 0.28, "#e8dcb8")


def _window(d, cam):
    """后墙正中的大窗：2x2 四格，外面蓝天白云绿地，是房间里最亮的部位。"""
    x0, _ = _proj(cam, -WIN["x"], WIN["y0"], Z_WALL - 0.02)
    x1, y1 = _proj(cam, WIN["x"], WIN["y0"], Z_WALL - 0.02)
    _, y0 = _proj(cam, 0, WIN["y1"], Z_WALL - 0.02)
    x0, x1, y0, y1 = round(x0), round(x1), round(y0), round(y1)
    if x1 - x0 < 8 or y1 - y0 < 6:
        return
    d.rectangle([x0 - 3, y0 - 3, x1 + 3, y1 + 3], fill=rgb(FRAME_W))
    mid_x, mid_y = (x0 + x1) // 2, (y0 + y1) // 2
    # 上面两格：蓝天和云
    d.rectangle([x0, y0, x1, mid_y], fill=rgb(SKY))
    for i in range(3):                                   # 一两朵白云
        cx = x0 + 8 + _hash(i, 31) * (x1 - x0 - 22)
        cy = y0 + 4 + _hash(i, 32) * (mid_y - y0 - 10)
        for dx, dy, r in ((0, 0, 5), (4, 1, 4), (-4, 1, 3)):
            cw = max(2, int(r * (x1 - x0) / 64))
            d.ellipse([cx + dx * cw // 2 - cw, cy + dy - cw // 2,
                       cx + dx * cw // 2 + cw, cy + dy + cw // 2], fill=rgb(CLOUD))
    # 下面两格：草地和田垄
    d.rectangle([x0, mid_y, x1, y1], fill=rgb(GRASS))
    d.line([(x0, mid_y + 1), (x1, mid_y + 1)], fill=rgb(GRASS_HI))
    for i, yy in enumerate(range(mid_y + 4, y1, 4)):
        d.line([(x0 + (i % 2) * 3, yy), (x1 - (i % 2) * 2, yy)], fill=rgb(GRASS_LO))
    # 中梃和窗框
    d.line([(mid_x, y0), (mid_x, y1)], fill=rgb(FRAME_W), width=2)
    d.line([(x0, mid_y), (x1, mid_y)], fill=rgb(FRAME_W), width=2)
    d.rectangle([x0 - 2, y0 - 2, x1 + 2, y1 + 2], outline=rgb(FRAME_W_HI))
    d.line([(x0 - 3, y1 + 3), (x1 + 3, y1 + 3)], fill=rgb("#8a744e"))   # 窗台被阳光照亮


def _bed(d, cam):
    """床：靠后墙横放，占房间左半。床单、被子、枕头、床架都在。"""
    b = BED
    fy0, fy1 = b["z0"], b["z1"]
    # 床架前立面
    a0, a1 = _proj(cam, b["x0"], 0, fy0), _proj(cam, b["x1"], 0, fy0)
    c0, c1 = _proj(cam, b["x0"], b["h"], fy0), _proj(cam, b["x1"], b["h"], fy0)
    _quad(d, [a0, a1, c1, c0], BED_FRAME)
    # 床面（床单）
    t0, t1 = _proj(cam, b["x0"], b["h"], fy1), _proj(cam, b["x1"], b["h"], fy1)
    _quad(d, [c0, c1, t1, t0], BED_SHEET)
    d.line([(round(c0[0]), round(c0[1])), (round(c1[0]), round(c1[1]))], fill=rgb("#bab2a0"))
    # 被子：盖住床的右半段，鼓起来一块
    qx0, qx1 = b["x1"] - 1.35, b["x1"] - 0.05
    qh = b["h"] + 0.09
    q0, q1 = _proj(cam, qx0, qh, fy0 + 0.05), _proj(cam, qx1, qh, fy0 + 0.05)
    q2, q3 = _proj(cam, qx1, qh, fy1 - 0.15), _proj(cam, qx0, qh, fy1 - 0.15)
    _quad(d, [q0, q1, q2, q3], QUILT)
    u0, u1 = _proj(cam, qx0, b["h"], fy0 + 0.05), _proj(cam, qx1, b["h"], fy0 + 0.05)
    _quad(d, [u0, u1, q1, q0], QUILT_LO)
    for i in range(3):                                   # 被子的褶
        a = _proj(cam, qx0 + 0.3 + i * 0.35, qh, fy0 + 0.05)
        b2 = _proj(cam, qx0 + 0.2 + i * 0.35, qh, fy1 - 0.15)
        d.line([(round(a[0]), round(a[1])), (round(b2[0]), round(b2[1]))], fill=rgb(QUILT_LO))
    # 枕头：床头（靠左墙那头）
    p0, p1 = _proj(cam, b["x0"] + 0.12, b["h"] + 0.13, fy1 - 0.12), _proj(cam, b["x0"] + 0.72, b["h"] + 0.13, fy1 - 0.12)
    p2, p3 = _proj(cam, b["x0"] + 0.72, b["h"] + 0.02, fy1 - 0.4), _proj(cam, b["x0"] + 0.12, b["h"] + 0.02, fy1 - 0.4)
    _quad(d, [p0, p1, p2, p3], PILLOW)
    d.line([(round(p0[0]), round(p0[1])), (round(p1[0]), round(p1[1]))], fill=rgb(PILLOW_LO))
    # 床脚下的影子
    s0, s1 = _proj(cam, b["x0"] + 0.2, 0.01, fy0 - 0.06), _proj(cam, b["x1"], 0.01, fy0 - 0.06)
    d.line([(round(s0[0]), round(s0[1])), (round(s1[0]), round(s1[1]))], fill=rgb("#332c24"), width=3)


def _desk(d, cam):
    """桌子：中间偏右，桌上一只盖着盖的大碗（碗由调用方画）。"""
    k = DESK
    t0, t1 = _proj(cam, k["x0"], k["h"], k["z1"]), _proj(cam, k["x1"], k["h"], k["z1"])
    b0, b1 = _proj(cam, k["x0"], k["h"], k["z0"]), _proj(cam, k["x1"], k["h"], k["z0"])
    _quad(d, [t0, t1, b1, b0], WOOD_TOP)                 # 桌面
    d.line([(round(t0[0]), round(t0[1])), (round(t1[0]), round(t1[1]))], fill=rgb(WOOD_HI))
    # 桌沿的厚度
    u0, u1 = _proj(cam, k["x0"], k["h"] - 0.05, k["z0"]), _proj(cam, k["x1"], k["h"] - 0.05, k["z0"])
    _quad(d, [b0, b1, u1, u0], WOOD)
    d.line([(round(b0[0]), round(b0[1])), (round(b1[0]), round(b1[1]))], fill=rgb(WOOD_HI))
    # 两条前桌腿
    for lx in (k["x0"] + 0.08, k["x1"] - 0.08):
        a, b2 = _proj(cam, lx, k["h"] - 0.05, k["z0"] + 0.03), _proj(cam, lx, 0, k["z0"] + 0.03)
        xa, xb = round(a[0] - 2), round(a[0] + 3)
        d.polygon([(xa, round(a[1])), (xb, round(a[1])), (xb, round(b2[1])), (xa, round(b2[1]))],
                  fill=rgb(WOOD_LO))
        d.line([(xa, round(a[1])), (xa, round(b2[1]))], fill=rgb(WOOD))
    # 桌面木纹
    for i in range(3):
        y0 = k["z0"] + 0.18 + i * 0.22
        a, b2 = _proj(cam, k["x0"] + 0.05, k["h"], y0), _proj(cam, k["x1"] - 0.05, k["h"], y0)
        d.line([(round(a[0]), round(a[1])), (round(b2[0]), round(b2[1]))], fill=rgb(WOOD_LO))


def _chair(d, cam):
    """椅子：桌右边一把，背对着我们，完整地落在地上。镂空的椅背、有厚度的座面。"""
    c = CHAIR
    # 椅背：顶上一根横档 + 两根竖柱（镂空，看得出是椅子）
    t0, t1 = _proj(cam, c["x0"], c["back"], c["z1"]), _proj(cam, c["x1"], c["back"], c["z1"])
    u0, u1 = _proj(cam, c["x0"], c["seat"] + 0.08, c["z1"]), _proj(cam, c["x1"], c["seat"] + 0.08, c["z1"])
    _quad(d, [t0, t1, (t1[0], t1[1] + max(3, (t1[1] - u1[1]) * 0.16)),
              (t0[0], t0[1] + max(3, (t0[1] - u0[1]) * 0.16))], WOOD_HI)
    mid_y = (t0[1] + u0[1]) / 2
    for lx in (c["x0"] + 0.03, c["x1"] - 0.09):
        a, b2 = _proj(cam, lx, c["back"], c["z1"]), _proj(cam, lx, c["seat"] + 0.08, c["z1"])
        d.polygon([(round(a[0]) - 2, round(a[1])), (round(a[0]) + 3, round(a[1])),
                   (round(b2[0]) + 3, round(b2[1])), (round(b2[0]) - 2, round(b2[1]))], fill=rgb(WOOD))
    # 座面：加一点厚度
    s0, s1 = _proj(cam, c["x0"], c["seat"], c["z0"]), _proj(cam, c["x1"], c["seat"], c["z0"])
    _quad(d, [u0, u1, s1, s0], WOOD_TOP)
    v0, v1 = _proj(cam, c["x0"], c["seat"] - 0.05, c["z0"]), _proj(cam, c["x1"], c["seat"] - 0.05, c["z0"])
    _quad(d, [s0, s1, v1, v0], WOOD_LO)
    d.line([(round(s0[0]), round(s0[1])), (round(s1[0]), round(s1[1]))], fill=rgb(WOOD_HI))
    # 两条前腿
    for lx in (c["x0"] + 0.04, c["x1"] - 0.07):
        a, b2 = _proj(cam, lx, c["seat"] - 0.05, c["z0"]), _proj(cam, lx, 0, c["z0"])
        d.polygon([(round(a[0]) - 2, round(a[1])), (round(a[0]) + 2, round(a[1])),
                   (round(b2[0]) + 2, round(b2[1])), (round(b2[0]) - 2, round(b2[1]))], fill=rgb(WOOD_LO))


# ---------- 碗：精画（特写）与简化（远处），几何完全一致 ----------
def _bowl_geom(cam, detail):
    """碗在画面里的位置和大小：由相机距离算出来，两段用同一套公式。"""
    bw = BOWL_W
    dist = bw["z"] - cam["zc"]
    k = FOCAL / dist
    rx = bw["r"] * k                                     # 特写时正好 74
    cx = 108 + (bw["x"] - cam["xc"]) * k
    cy = cam["hor"] + (H_CAM - bw["y"]) * k              # 特写时正好 150
    ry_ratio = 0.25 + 0.36 * cam["e"]                    # 碗口椭圆从很扁变饱满
    ry = rx * ry_ratio
    if detail:
        body = 69.0                                      # 精画：口前缘以下到碗足 69 行
    else:
        z_front = bw["z"] - bw["r"] * 0.8
        foot_y = cam["hor"] + (H_CAM - 0.75) * FOCAL / max(0.2, z_front - cam["zc"])
        proj = max(2.0, foot_y - (cy + ry))              # 真实透视里口沿到碗底的视觉高度
        w = _ease(max(0.0, (cam["e"] - 0.6) / 0.4))
        body = proj * (1 - w) + 69.0 * w                 # 慢慢过渡到精画的比例
    return dict(cx=cx, cy=cy, rx=rx, ry=ry, body=body)


def _bowl_body(d, cx, y_top, rx, body, hi, lo, fill):
    """碗身：碗沿中线以下沿椭圆弧平滑收拢，左侧亮、右侧稍暗，底部接小碗足。"""
    H = body * 0.66                                      # 弧收拢的部分
    for j in range(max(1, int(H))):
        dy = j / H
        half = rx * math.sqrt(max(0.0, 1.0 - (0.93 * dy) ** 2))
        if half < 1:
            break
        x0, x1 = round(cx - half), round(cx + half)
        d.line([(x0, round(y_top + j)), (x1, round(y_top + j))], fill=rgb(fill))
        d.line([(x0 + 1, round(y_top + j)), (x0 + max(2, int(rx * 0.08)), round(y_top + j))], fill=rgb(hi))
        d.line([(x1 - max(2, int(rx * 0.07)), round(y_top + j)), (x1 - 1, round(y_top + j))], fill=rgb(lo))
    # 小碗足：垂直的小矩形圈，底部微微收一点
    fh = body * 0.34
    fr = rx * 0.33
    fy = y_top + body
    for j in range(max(1, int(fh))):
        dy = j / fh
        half = fr * (1 - 0.12 * dy)
        y = round(fy - fh + j)
        d.line([(round(cx - half), y), (round(cx + half), y)],
               fill=rgb(BOWL_FOOT if dy < 0.75 else BOWL_LO))
    d.line([(round(cx - fr + 1), round(fy)), (round(cx + fr - 1), round(fy))], fill=rgb("#a89c80"))
    return fy                                            # 碗足底


def draw_lid(d, cx, front_y, rx, ry, detail):
    """盖在碗口上的盖子：底缘搭在碗口前缘 front_y 上。走近和特写共用一套几何。"""
    lrx, lry = rx * 1.08, ry * 0.95 + 2
    cy = front_y - lry
    d.ellipse([round(cx - lrx), round(cy - lry), round(cx + lrx), round(cy + lry)], fill=rgb(LID))
    arx, ary = lrx * 0.62, lry * 0.6
    acy = cy - lry * 0.42
    d.ellipse([round(cx - arx), round(acy - ary), round(cx + arx), round(acy + ary)], fill=rgb(LID_HI))
    nw, nh = max(2, int(lrx * 0.16)), max(2, int(lry * 0.34))
    d.ellipse([round(cx - nw), round(acy - ary - nh), round(cx + nw), round(acy - ary + 1)], fill=rgb(LID_MID))
    if detail:
        d.ellipse([round(cx - lrx * 0.82), round(cy - lry * 0.72), round(cx + lrx * 0.82), round(cy + lry * 0.72)],
                  outline=rgb(BOWL_LINE2))
        d.ellipse([round(cx - lrx), round(cy - lry), round(cx + lrx), round(cy + lry)], outline=rgb(BOWL_LINE), width=2)
        d.ellipse([round(cx - arx + 3), round(acy - ary + 2), round(cx + arx - 6), round(acy + 1)],
                  outline=rgb("#eee6cf"))


def _bowl_close(d, key):
    """特写的精画碗：浅色、宽口、沿口装饰线、椭圆弧碗身、小碗足，食物画进碗口。"""
    d.ellipse([44, 250, 172, 272], fill=rgb("#3a2d1e"))          # 影子
    g = _bowl_geom(dict(hor=-9.6, zc=Z_CAM1, xc=X_CAM1, e=1.0), True)
    foot = _bowl_body(d, 108, g["cy"] + g["ry"], g["rx"], g["body"], BOWL_HI, BOWL_LO, BOWL_BODY)
    d.ellipse([34, 105, 182, 195], fill=rgb(BOWL_RIM))           # 宽宽的沿口
    d.ellipse([40, 111, 176, 189], fill=rgb(BOWL_IN))
    d.ellipse([34, 105, 182, 195], outline=rgb(BOWL_LINE), width=2)
    d.arc([34, 152, 182, 224], 205, 335, fill=rgb(BOWL_LINE2), width=1)
    d.arc([34, 105, 182, 195], 30, 150, fill=rgb("#f8f2e2"), width=1)
    foods.paint_food(d, key)
    return foot


# ---------- 热气：几条白色波浪竖线，向上移动、渐渐变淡、循环 ----------
def _steam(d, cx, y0, n, span, h, t, seed, bright=False):
    for i in range(n):
        x0 = cx - span / 2 + span * (i + 0.5) / n + (_hash(i, seed) - 0.5) * 4
        cyc = 1.4 + 0.4 * _hash(i, seed + 1)
        ph = (t / cyc + i * 0.37) % 1                    # 几条线均匀错开相位
        y_head = y0 - h * min(1.0, ph / 0.55)            # 头先升上去
        y_tail = y0 - h * max(0.0, (ph - 0.5) / 0.5)     # 尾巴再跟上来，整条向上走
        amp = 2.0 + _hash(i, seed + 3) * 1.8
        phw = _hash(i, seed + 4) * 6.28
        pale = ph > 0.8 and not bright                   # 快消散时整条变淡
        for y in range(int(math.ceil(y_head)), int(y_tail) + 1):
            if y < 0:
                continue
            frac = (y0 - y) / max(1.0, h)
            if pale:
                col = STEAM_C[3]
            elif bright and frac < 0.7:
                col = STEAM_C[0]                         # 短线大部分用白
            elif frac < 0.3:
                col = STEAM_C[0]
            elif frac < 0.6:
                col = STEAM_C[1]
            elif frac < 0.85:
                col = STEAM_C[2]
            else:
                col = STEAM_C[3]
            x = x0 + amp * math.sin(y * 0.5 + phw)
            d.point((round(x), y), fill=rgb(col))


# ---------- 走近 + 掀盖的连续镜头 ----------
WALK_DUR, CLOSE_DUR = 3.5, 4.5        # 走近 3.5 秒；停稳接着掀盖到结束 4.5 秒
LIFT0, LIFT1, LABEL_T = 0.9, 2.0, 2.3  # 掀盖的时间点（停稳后的秒数）


def _room_frame(d, T, key):
    """从门口不断走近：每帧按当前距离把房间重新画一遍。"""
    cam = _cam(min(1.0, T / WALK_DUR))
    _wall_shell(d, cam)
    _bed(d, cam)
    _chair(d, cam)
    _desk(d, cam)
    # 吊灯：走近时它很快移出画面上方
    lx, ly = _proj(cam, BOWL_W["x"], 2.2, BOWL_W["z"])
    if ly > 6:
        d.line([(round(lx), 0), (round(lx), round(ly))], fill=rgb("#2a251f"))
        d.polygon([(round(lx - 5), round(ly)), (round(lx + 5), round(ly)),
                   (round(lx + 8), round(ly + 12)), (round(lx - 8), round(ly + 12))], fill=rgb(LAMP_SHADE))
        d.rectangle([round(lx - 2), round(ly + 12), round(lx + 2), round(ly + 15)], fill=rgb(LAMP_GLOW))
    # 碗（盖着盖）：远处用简化画法，主色 + 轮廓；停稳前一直是简化
    g = _bowl_geom(cam, False)
    d.ellipse([round(g["cx"] - g["rx"]), round(g["cy"] - g["ry"]),
               round(g["cx"] + g["rx"]), round(g["cy"] + g["ry"])], fill=rgb(BOWL_RIM))
    foods.paint_food_simple(d, key, g["cx"], g["cy"], g["rx"] * 0.92, g["ry"] * 0.9)
    draw_lid(d, g["cx"], g["cy"] + g["ry"], g["rx"], g["ry"], False)
    # 盖子边缘的几条短热气
    _steam(d, g["cx"], g["cy"] - g["ry"] * 1.5 - 2, 3, g["rx"] * 1.3, 16, T, 7, bright=True)


def _closeup_frame(d, dt, key):
    """停稳之后：精画碗，接着掀盖、大股热气、标签，中间不切镜头。"""
    cam = dict(hor=HOR1, zc=Z_CAM1, xc=X_CAM1, e=1.0)
    _wall_shell(d, cam)
    _bed(d, cam)
    _chair(d, cam)
    _desk(d, cam)
    _glow(d, 108, 240, 70, 55, 0.22, "#e8dcb8")          # 窗光和灯光一起照着桌面
    _bowl_close(d, key)
    lift = _ease((dt - LIFT0) / (LIFT1 - LIFT0))
    # 热气：盖着时盖边两三条短的；掀盖那一刻五六条又高又密；之后回到平常。
    # 主线画在盖子之前，升起来的盖子会自然挡住穿过它的那几条。
    if dt < LIFT0 + 0.05:
        _steam(d, 108, 118, 2, 56, 55, dt + WALK_DUR, 11)
    elif dt < 2.6:
        n = 6 if dt < 2.2 else 5
        _steam(d, 108, 112, n, 104, 135, dt, 13)
    else:
        _steam(d, 108, 112, 3, 72, 95, dt, 11)
    if dt < LIFT1 + 0.15 and lift < 1:                   # 盖子：升起移出画面
        dx = 16 * lift
        draw_lid(d, 108 + dx, 195 - 258 * lift, 80, 45, True)
        if LIFT0 <= dt < 2.6:                            # 盖子带走的那两道
            _steam(d, 108 + 16 * lift, 195 - 258 * lift - 4, 2, 46, 60, dt, 17)
    # 食物名称标签：盖子掀开、食物露出来之后
    if dt >= LABEL_T:
        draw_text(d, [108, 74], [["今天吃：", "gray"], [foods.FOODS[key]["label"], "ink"]],
                  8, 1, bold=True, box=2)


@art("walk_reveal")
def walk_reveal(t, frame, fps, d):
    key = d.get("food")
    im = Image.new("RGB", (216, 384))
    dd = ImageDraw.Draw(im)
    if t < WALK_DUR:
        _room_frame(dd, t, key)
        dy = round(2.5 * min(1.0, t / 0.4) * math.sin(t * math.pi * 4))      # 每秒两步的起伏
    else:
        dt = t - WALK_DUR
        _closeup_frame(dd, dt, key)
        dy = round(1.5 * math.exp(-dt / 0.8) * math.sin(dt * math.pi * 4))
    if dy:
        im = ImageChops.offset(im, 0, dy)                # 画面整体上下移一两点像素
    return im
