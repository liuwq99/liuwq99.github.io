# -*- coding: utf-8 -*-
"""画布与剪纸基础件：4 倍绘制再缩小（边缘平滑）、贝塞尔曲线、锯齿纹、月牙纹、投影、纸纹。

- 逻辑坐标 540×960，y 向下。所有图形用逻辑坐标定义，绘制时乘 SCALE=4 画在
  2160×3840 的 RGBA 画布上，最后 LANCZOS 缩小到 1080×1920，边缘平滑无锯齿。
- Paper 画纸片时同步把形状（向右下偏移 (5,9) 逻辑像素，即遮罩坐标系里
  (2.5,4.5)）画到一张 270×480 的遮罩图上；render() 时把遮罩模糊放大，
  作为一层深色、45% 不透明的投影垫在所有纸片的下面（天空先铺好）。
- 纸纹用 Image.effect_noise 生成一张固定的噪点图，整段视频共用同一张，约 8% 强度。
"""

import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SCALE = 4
W, H = 540, 960                       # 逻辑画布（主片）
OUT_W, OUT_H = 1080, 1920             # 输出
SHADOW_OFF = (2.5, 4.5)               # 投影偏移：逻辑 (5,9) 的一半
SHADOW_RGB = (40, 30, 20)
SHADOW_ALPHA = 0.45


def bezier(pts, n=16):
    """把二次（3 点）或三次（4 点）贝塞尔曲线展开成 n 段的点列（首尾都含）。"""
    if len(pts) == 4:
        p0, p1, p2, p3 = pts

        def f(u):
            a = (1 - u) ** 3
            b = 3 * u * (1 - u) ** 2
            c = 3 * u * u * (1 - u)
            e = u ** 3
            return (a * p0[0] + b * p1[0] + c * p2[0] + e * p3[0],
                    a * p0[1] + b * p1[1] + c * p2[1] + e * p3[1])
    elif len(pts) == 3:
        p0, p1, p2 = pts

        def f(u):
            a = (1 - u) ** 2
            b = 2 * u * (1 - u)
            return (a * p0[0] + b * p1[0] + u * u * p2[0],
                    a * p0[1] + b * p1[1] + u * u * p2[1])
    else:
        raise ValueError("贝塞尔曲线需要 3 或 4 个点")
    out = []
    for i in range(n + 1):
        out.append(f(i / n))
    return out


def zigzag_arc(cx, cy, r_in, r_out, n, a0=0.0, a1=math.pi * 2):
    """沿圆弧的锯齿纹：底落在 r_in、尖伸到 r_out，共 n 个齿。"""
    pts = []
    for i in range(n * 2):
        a = a0 + (a1 - a0) * i / (n * 2 - 1 if n * 2 > 1 else 1)
        r = r_in if i % 2 == 0 else r_out
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def zigzag_line(x0, x1, y, depth, n):
    """沿一条水平线的锯齿纹（衣服下摆）：点列从 x0 到 x1，上下交替。"""
    pts = [(x0, y)]
    for i in range(1, n * 2):
        x = x0 + (x1 - x0) * i / (n * 2)
        pts.append((x, y + depth if i % 2 else y))
    pts.append((x1, y))
    return pts


def moon(cx, cy, r, shift=0.3, a0=math.pi * 0.55, a1=math.pi * 1.62, n=12):
    """镂空的小月牙：一段外弧和一段偏心的内弧围成的月牙形点列。"""
    out = [(cx + math.cos(a) * r, cy + math.sin(a) * r)
           for a in (a0 + (a1 - a0) * i / n for i in range(n + 1))]
    r2 = r * 0.72
    cx2, cy2 = cx + r * shift, cy + r * shift * 0.2
    inn = [(cx2 + math.cos(a) * r2, cy2 + math.sin(a) * r2)
           for a in (a1 - (a1 - a0) * i / n for i in range(n + 1))]
    return out + inn


def rrect(x0, y0, x1, y1, r, n=4):
    """圆角矩形（纸片用）：四角各用一小段圆弧，返回点列。"""
    if x0 > x1:
        x0, x1 = x1, x0
    if y0 > y1:
        y0, y1 = y1, y0
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    corners = [(x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)]
    pts = []
    for cx, cy, a0 in corners:
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def make_noise():
    """固定的纸纹噪点图（整段视频共用一张，约 8% 强度，RGB 三通道同值）。"""
    n = Image.effect_noise((OUT_W, OUT_H), 22)
    n = n.point(lambda v: max(0, min(255, round((v - 128) * 0.08) + 128)))
    return Image.merge("RGB", (n, n, n))


class Paper:
    """一层纸的画布：主画布（4 倍、RGBA）+ 投影遮罩。所有形状按逻辑坐标给出。"""

    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * SCALE, h * SCALE), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.mask = Image.new("L", (w // 2, h // 2), 0)   # 投影遮罩：逻辑窗的一半分辨率
        self.md = ImageDraw.Draw(self.mask)

    def _s(self, pts):
        return [(x * SCALE, y * SCALE) for x, y in pts]

    @staticmethod
    def _m(pts):
        return [(x / 2 + SHADOW_OFF[0], y / 2 + SHADOW_OFF[1]) for x, y in pts]

    def poly(self, pts, fill, shadow=True):
        """画一片纸（点列多边形）。shadow=False 的贴纸（五官、铆钉）不投影。"""
        self.d.polygon(self._s(pts), fill=rgb(fill))
        if shadow:
            self.md.polygon(self._m(pts), fill=255)

    def circle(self, c, r, fill, shadow=True):
        b = [round((c[0] - r) * SCALE), round((c[1] - r) * SCALE),
             round((c[0] + r) * SCALE), round((c[1] + r) * SCALE)]
        self.d.ellipse(b, fill=rgb(fill))
        if shadow:
            self.md.ellipse([(c[0] - r) / 2 + SHADOW_OFF[0], (c[1] - r) / 2 + SHADOW_OFF[1],
                             (c[0] + r) / 2 + SHADOW_OFF[0], (c[1] + r) / 2 + SHADOW_OFF[1]], fill=255)

    def line(self, pts, width, fill, shadow=False):
        self.d.line(self._s(pts), fill=rgb(fill), width=max(1, round(width * SCALE)), joint="curve")

    def render(self, sky, noise=None, out=(OUT_W, OUT_H)):
        """缩小（默认到 1080×1920）、垫投影、叠纸纹，输出 RGB 帧。"""
        paper = self.im.resize(out, Image.LANCZOS)
        frame = Image.new("RGB", out, rgb(sky))
        blur = self.mask.filter(ImageFilter.GaussianBlur(3)).resize(out, Image.LANCZOS)
        sh = Image.new("RGBA", out, SHADOW_RGB + (0,))
        sh.putalpha(blur.point(lambda v: int(v * SHADOW_ALPHA)))
        frame = frame.convert("RGBA")
        frame.alpha_composite(sh)
        frame.alpha_composite(paper)
        if noise is not None:
            if noise.size != out:
                noise = noise.resize(out)
            frame = ImageChops.add(frame.convert("RGB"), noise, 1, -128)
        return frame


def rgb(c):
    """颜色 → RGBA 四元组（RGBA 画布上必须给 4 元组，否则 alpha 会被当作 0）。"""
    if isinstance(c, tuple):
        return c if len(c) == 4 else c + (255,)
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
