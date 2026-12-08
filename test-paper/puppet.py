# -*- coding: utf-8 -*-
"""剪纸小人：绕关节旋转的纸片、关节计算、姿势插值、绘制。

- 小人面朝右，由纸片组成，每片挂在父部件上：躯干（髋为原点）→ 头/头发/脸、
  两肩 → 上臂 → 前臂 → 手，两髋 → 大腿 → 小腿 → 脚。
- 局部坐标约定：关节在 (0,0)，角度为 0 时肢体竖直向下、长度沿 +y；
  角度单位是度，正值为向前（朝右）转。小腿只能向后弯（相对角为负），
  手肘只能向前弯（相对角为正）。
- 一个姿势 = 每个关节的角度 + 身体整体的上下偏移（负值降低）。
  表情：眼睛睁开/闭上；嘴平静/微笑（微笑按比例渐变）。
- 铆钉：每个关节处一枚稍深色的小圆点。
"""

import math

from canvas import bezier, rrect

TOP, PANTS, SKIN = "#E63946", "#2A6FDB", "#FBD7A1"
HAIR, SHOE, INK = "#2B2B2B", "#5B3A1E", "#2B2B2B"
RIVET = (40, 30, 20)

HIP_Y = 611            # 站立时髋关节的世界 y（脚底落在 700 上）
HEAD_R, HEAD_C = 24, (4, -102)   # 头：半径、圆心（躯干局部坐标）

def _hem():
    """下摆锯齿纹：从左到右一排小三角。"""
    return [(round(-27 + 54 * i / 14, 2), 2 + (4 if i % 2 else 0)) for i in range(15)]


TRUNK = [(-14, -84), (-24, -40), (-27, 2)] + _hem()[1:-1] + [(27, 2), (24, -40), (14, -84)]
ARM_U = [(-7, 1), (7, 1), (5, 38), (-5, 38)]          # 上臂：上衣的颜色
ARM_F = [(-5, 1), (5, 1), (4, 34), (-4, 34)]          # 前臂：皮肤的颜色
HAND_R = 6
LEG_T = [(-8, 1), (8, 1), (6, 44), (-6, 44)]          # 大腿：裤子的颜色
LEG_S = [(-6, 1), (6, 1), (4, 40), (-4, 40)]          # 小腿
FOOT = rrect(-3, -4, 15, 4, 3)                        # 脚：18×8 的圆角形，鞋的颜色


def _hair():
    """头发：盖住头的上部和后部（面朝右，后面是左侧）。"""
    out = []
    for i in range(17):
        a = math.radians(100 + 235 * i / 16)          # 从左下绕过后脑勺到右上
        out.append((math.cos(a) * 27, math.sin(a) * 27))
    for i in range(17, -1, -1):
        a = math.radians(100 + 235 * i / 16)
        out.append((6 + math.cos(a) * 20, 4 + math.sin(a) * 20))
    return out


HAIR_SHAPE = _hair()


def _mouth(m):
    """嘴：m=0 平静，m=1 微笑。两种嘴形展开成同样的点数后逐点过渡。"""
    calm = bezier([(11, 10), (14.5, 10.4), (18, 10)], 8)
    smile = bezier([(10, 8), (14, 13.5), (18, 8)], 8)
    return [(c[0] * (1 - m) + s[0] * m, c[1] * (1 - m) + s[1] * m) for c, s in zip(calm, smile)]


def _rot(a):
    r = math.radians(a)
    return math.cos(r), math.sin(r)


def _rv(x, y, c, s):
    """局部点按累计角旋转（y 向下坐标系，正角 = 向前/朝右转）。"""
    return (x * c + y * s, -x * s + y * c)


def compute(pose, hip_x=0.0):
    """从躯干开始逐个算出每个部件：原点（世界坐标）、累计角的 cos/sin。"""
    hip = (hip_x, HIP_Y - pose["dy"])
    ct, st = _rot(pose["trunk"])
    out = {"trunk": (hip, ct, st)}
    out["head"] = ((hip[0] + _rv(*HEAD_C, ct, st)[0], hip[1] + _rv(*HEAD_C, ct, st)[1]), ct, st)
    for tag, sx in (("N", 3), ("F", -3)):                 # 近侧 / 远侧手臂
        sh = (hip[0] + _rv(sx, -70, ct, st)[0], hip[1] + _rv(sx, -70, ct, st)[1])
        a1 = pose["trunk"] + pose["arm" + tag]
        c1, s1 = _rot(a1)
        el = (sh[0] + _rv(0, 38, c1, s1)[0], sh[1] + _rv(0, 38, c1, s1)[1])
        a2 = a1 + pose["farm" + tag]
        c2, s2 = _rot(a2)
        wr = (el[0] + _rv(0, 34, c2, s2)[0], el[1] + _rv(0, 34, c2, s2)[1])
        out["armU" + tag], out["armF" + tag] = (sh, c1, s1), (el, c2, s2)
        out["elb" + tag], out["hand" + tag] = el, (wr, c2, s2)
    for tag, hx in (("N", 4), ("F", -4)):                 # 近侧 / 远侧腿
        hp = (hip[0] + _rv(hx, 0, ct, st)[0], hip[1] + _rv(hx, 0, ct, st)[1])
        a1 = pose["trunk"] + pose["leg" + tag]
        c1, s1 = _rot(a1)
        kn = (hp[0] + _rv(0, 44, c1, s1)[0], hp[1] + _rv(0, 44, c1, s1)[1])
        a2 = a1 + pose["shin" + tag]
        c2, s2 = _rot(a2)
        ak = (kn[0] + _rv(0, 40, c2, s2)[0], kn[1] + _rv(0, 40, c2, s2)[1])
        out["legT" + tag], out["legS" + tag] = (hp, c1, s1), (kn, c2, s2)
        out["kne" + tag], out["foot" + tag] = kn, (ak, c2, s2)
    return out


POSES = {
    "站立": dict(legN=4, shinN=-2, legF=-4, shinF=-2, armN=-6, farmN=12, armF=6, farmF=12, trunk=0, dy=0),
    "走路1": dict(legN=30, shinN=-4, legF=-26, shinF=-20, armN=-24, farmN=14, armF=24, farmF=14, trunk=4, dy=-3),
    "走路2": dict(legN=4, shinN=-6, legF=6, shinF=-50, armN=-8, farmN=14, armF=8, farmF=16, trunk=3, dy=2),
    "走路3": dict(legN=-26, shinN=-20, legF=30, shinF=-4, armN=24, farmN=14, armF=-24, farmF=14, trunk=4, dy=-3),
    "走路4": dict(legN=-8, shinN=-50, legF=4, shinF=-6, armN=8, farmN=16, armF=-8, farmF=14, trunk=3, dy=2),
    "举手": dict(legN=4, shinN=-2, legF=-4, shinF=-2, armN=138, farmN=20, armF=6, farmF=12, trunk=-3, dy=0),
}
WALK_CYCLE = ["走路1", "走路2", "走路3", "走路4"]


def lerp_pose(a, b, u):
    return {k: a[k] + (b[k] - a[k]) * u for k in a}


def walk_pose(t):
    """走路循环：四个姿势各 0.2 秒，段内平滑过渡，然后回到走路 1。"""
    phase = (t % 0.8) / 0.2
    k = int(phase)
    u = phase - k
    return lerp_pose(POSES[WALK_CYCLE[k]], POSES[WALK_CYCLE[(k + 1) % 4]], u)


def draw(paper, T, pose, expr=("open", 0.0), hip_x=0.0):
    """画出小人。T 把世界坐标换到屏幕逻辑坐标；expr = (眼睛, 嘴的微笑程度 0~1)。"""
    fk = compute(pose, hip_x)

    def pts(key, shape):
        o, c, s = fk[key]
        return [T((o[0] + x * c + y * s, o[1] - x * s + y * c)) for x, y in shape]

    def dot(pt, r, fill):
        paper.circle(T(pt), r * T.s, fill, shadow=False)

    # 从后到前：远侧手臂、远侧腿、躯干、近侧腿、头、脸、近侧手臂
    paper.poly(pts("armUF", ARM_U), TOP)
    paper.poly(pts("armFF", ARM_F), SKIN)
    paper.circle(T(fk["handF"][0]), HAND_R * T.s, SKIN)
    paper.poly(pts("legTF", LEG_T), PANTS)
    paper.poly(pts("legSF", LEG_S), PANTS)
    paper.poly(pts("footF", FOOT), SHOE)
    paper.poly(pts("trunk", TRUNK), TOP)
    paper.poly(pts("legTN", LEG_T), PANTS)
    paper.poly(pts("legSN", LEG_S), PANTS)
    paper.poly(pts("footN", FOOT), SHOE)
    paper.circle(T(fk["head"][0]), HEAD_R * T.s, SKIN)
    paper.poly(pts("head", HAIR_SHAPE), HAIR, shadow=False)
    # 脸（贴纸：不投影）
    ho, hc, hs = fk["head"]

    def fpts(shape):
        return [T((ho[0] + x * hc + y * hs, ho[1] - x * hs + y * hc)) for x, y in shape]

    paper.line(fpts([(5, -9), (12, -9)]), 1.6, INK, shadow=False)          # 眉毛
    eye, mouth_m = expr
    if eye == "closed":
        paper.line(fpts([(6, -2), (12, -2)]), 1.8, INK, shadow=False)      # 闭眼
    else:
        paper.circle(T((ho[0] + _rv(9, -2, hc, hs)[0], ho[1] - _rv(9, -2, hc, hs)[1])),
                     3 * T.s, INK, shadow=False)                           # 睁眼
    paper.line(fpts(_mouth(mouth_m)), 1.8, INK, shadow=False)              # 嘴
    paper.poly(pts("armUN", ARM_U), TOP)
    paper.poly(pts("armFN", ARM_F), SKIN)
    paper.circle(T(fk["handN"][0]), HAND_R * T.s, SKIN)
    # 关节处的铆钉
    for key in ("elbN", "elbF", "kneN", "kneF"):
        dot(fk[key], 2.5, RIVET)
    o, c, s = fk["trunk"]
    for hx in (4, -4):
        paper.circle(T((o[0] + _rv(hx, 0, c, s)[0], o[1] - _rv(hx, 0, c, s)[1])),
                     2.5 * T.s, RIVET, shadow=False)
    for tag in ("N", "F"):
        paper.circle(T(fk["armU" + tag][0]), 2.5 * T.s, RIVET, shadow=False)
