# -*- coding: utf-8 -*-
"""渲染器：把镜头描述画成像素动画。做日常视频不需要改本文件，情节写在 sets.py / beats.py 里。

一期视频 = 若干镜头（shot）按顺序播放。

── 镜头类型 "map"（舞台镜头）──────────────────────────────────────
  dur        时长（秒）
  map        地图字符画：一个字符 = 8x8 像素的地形瓦片（见 assets.TILES）
             行可写成 "34:x" 表示重复 34 次；每行不必等长（自动补齐）；地图可比屏幕大
  bg         底色渐变 [{"t":0,"top":"#色","bottom":"#色"}, ...]，地图里 "." 的地方透出它
  camera     [{"t":0,"x":0,"y":0}, ...] 镜头左上角在世界里的位置，自动限制在地图内
  entities   人物 / 道具的关键帧（见下）。默认按脚底高度排前后，"ysort": false 可关闭
  fx         特效：ring / pulse / burst / twinkle / arrow / text / tinytext / rain / steam / zzz / say / chat
  lights     [{"xy":[x,y],"r":半径,"int":0~1,"t":[起,止],"follow":"实体id","off":[dx,dy],
               "flicker":0.1,"squash":0.6,"cool":true}]，光是"在压暗的画面上挖亮一块"
  dark       压暗程度 0~1，可写成 [{"t":0,"v":0.8},{"t":1,"v":0}] 随时间变化（关灯 / 开灯）
  tint       压暗时偏的颜色，默认夜蓝
  fade_in / fade_out   淡入淡出秒数
  date       true 时左上角显示日期标签（内容取整期的 date / weather）
  captions   可选字幕 [{"t":[起,止],"text":"..."}]，默认不用

── 实体（entity）─────────────────────────────────────────────────
  "actor":"person" 是像素小人（"who" 见 people.CAST）；否则 "sprite":"道具名"，"params":{...}
  keys  关键帧 [{"t":秒,"x":..,"y":..}]，(x,y) 是脚底 / 底边中心的世界坐标
        可选：view（down / up / side / auto）、pose、hair、eyes、flip、visible、sprite、params、ease
        写过一次就一直生效，直到再次修改。view 默认 auto：随移动方向自动转身
  id    实体名字，给灯光的 follow 用

── 镜头类型 "text"（黑屏文字）────────────────────────────────────
  lines / color / bg
"""

import json
import math
import os
import re

from PIL import Image, ImageChops, ImageDraw, ImageFont

import assets
import people
from assets import TILE, TILES, _hash, rgb, tile_img

W, H = 216, 384  # 逻辑画布（9:16）。导出时整数倍放大，保持像素颗粒
COLS, ROWS = W // TILE, H // TILE
FONT, FONT_B = "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/msyhbd.ttc"

PAPER, PAPER2, INK = "#f4ecd8", "#d9c9a3", "#1f1d1c"
TEXTCOL = {  # 文字用色（偏深，纸上看得清）
    "ink": "#1f1d1c", "gold": "#a86f12", "blue": "#2a6f9e", "red": "#c0392b",
    "gray": "#6b645c", "green": "#3d7a3a", "purple": "#7a4fa8", "paper": "#f4ecd8", "white": "#ffffff",
}
PIXCOL = {  # 画面里的线条用色（偏亮）
    "gold": "#e2b04a", "blue": "#4f8fbf", "red": "#cf4a3a", "ink": "#1f1d1c",
    "white": "#ffffff", "green": "#6f9a4a", "purple": "#8a63b8", "light": "#cfe3f4",
}
CAP_Y = 284  # 可选字幕的中心高度。放在抖音底部按钮区之上

_fonts = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT_B if bold else FONT, max(8, int(round(size))))
    return _fonts[key]


def expand(rows):
    """展开 "N:内容" 这种重复行写法。"""
    out = []
    for r in rows:
        m = re.match(r"^(\d+):(.*)$", r)
        out.extend([m.group(2)] * int(m.group(1)) if m else [r])
    return out


def lerp(a, b, u):
    return a + (b - a) * u


def mix(c1, c2, u):
    a, b = rgb(c1), rgb(c2)
    return tuple(round(lerp(x, y, u)) for x, y in zip(a, b))


def keyed(keys, t, field, default):
    """对 [{"t":..,"v"/"top"..}] 这类随时间变化的数值求值（线性插值）。"""
    if not isinstance(keys, list):
        return keys if keys is not None else default
    cur, nxt = keys[0], None
    for i, k in enumerate(keys):
        if k["t"] <= t:
            cur, nxt = k, (keys[i + 1] if i + 1 < len(keys) else None)
    v = cur.get(field, default)
    if nxt:
        u = min(1, max(0, (t - cur["t"]) / max(1e-6, nxt["t"] - cur["t"])))
        v = lerp(v, nxt.get(field, v), u)
    return v


def state(keys, t):
    """关键帧求值。返回 (累积属性, x, y, 是否正在位移, 水平方向, 垂直方向)。
    属性（pose/flip/visible…）写过就一直保留；位置在相邻关键帧之间插值。"""
    cur, nxt, acc = keys[0], None, {}
    for i, k in enumerate(keys):
        if k["t"] <= t:
            acc.update(k)
            cur, nxt = k, (keys[i + 1] if i + 1 < len(keys) else None)
    moving = nxt is not None and t < nxt["t"] and ("x" in nxt or "y" in nxt)
    x, y = float(acc.pop("x", 0)), float(acc.pop("y", 0))
    acc.pop("t", None), acc.pop("ease", None)
    if moving:
        u = (t - cur["t"]) / (nxt["t"] - cur["t"])
        if nxt.get("ease", cur.get("ease")):
            u = u * u * (3 - 2 * u)
        x, y = lerp(x, float(nxt.get("x", x)), u), lerp(y, float(nxt.get("y", y)), u)
    dx = dy = 0
    for a, b in zip(keys, keys[1:]):  # 最近一段位移的方向，用来自动转身
        if a["t"] <= t:
            ddx, ddy = b.get("x", a.get("x", 0)) - a.get("x", 0), b.get("y", a.get("y", 0)) - a.get("y", 0)
            if ddx or ddy:
                dx, dy = (1 if ddx > 0 else -1 if ddx < 0 else 0), (1 if ddy > 0 else -1 if ddy < 0 else 0)
    return acc, x, y, moving, dx, dy


def color(name, table):
    return table.get(name, name)


def walk_keys(points, speed, t0=0.0, **props):
    """把一串路点变成匀速走路的关键帧。points: [[x, y], ...]"""
    keys, t = [], t0
    x, y = points[0]
    keys.append(dict(t=round(t, 3), x=x, y=y, **props))
    for (nx, ny) in points[1:]:
        t += math.hypot(nx - x, ny - y) / speed
        keys.append(dict(t=round(t, 3), x=nx, y=ny))
        x, y = nx, ny
    return keys


def clock_text(t0, t1, u):
    """"22:00" 到 "01:00" 之间按比例取时刻，用在小闹钟的时间流逝上。"""
    def mins(s):
        h, m = s.split(":")
        return int(h) * 60 + int(m)
    a, b = mins(t0), mins(t1)
    if b < a:
        b += 24 * 60
    m = a + (b - a) * u
    return f"{int(m // 60) % 24:02d}:{int(m % 60):02d}"


# ---------- 文字 ----------
def draw_text(d, xy, parts, size, s, bold=False, box=0, align="center", tail=False):
    """parts: [[文字, 颜色名或#色值], ...]，在 xy 处画一行字。box>0 时垫纸底；tail 加一个小气泡尾巴。"""
    parts = parts or [["", INK]]
    f = font(size * s, bold)
    widths = [d.textlength(p[0], font=f) for p in parts]
    total = sum(widths)
    cx, cy = xy[0] * s, xy[1] * s
    x0 = {"center": cx - total / 2, "left": cx, "right": cx - total}[align]
    if box:
        pad, hh = box * s, size * s * 0.74
        d.rounded_rectangle([x0 - pad, cy - hh, x0 + total + pad, cy + hh], radius=2 * s,
                            fill=PAPER, outline=INK, width=max(1, s // 2))
        if tail:
            tx = x0 + total / 2
            d.polygon([(tx - 2 * s, cy + hh), (tx + 2 * s, cy + hh), (tx, cy + hh + 3 * s)], fill=PAPER)
            d.line([(tx - 2 * s, cy + hh), (tx, cy + hh + 3 * s)], fill=INK, width=max(1, s // 2))
            d.line([(tx, cy + hh + 3 * s), (tx + 2 * s, cy + hh)], fill=INK, width=max(1, s // 2))
    for (txt, col), w in zip(parts, widths):
        d.text((x0, cy), txt, font=f, fill=color(col, TEXTCOL), anchor="lm")
        x0 += w
    return total / s


def wrap(text, size, width):
    """中文按字数折行；不让标点出现在行首。"""
    n = max(1, int(width // size))
    out = [text[i:i + n] for i in range(0, len(text), n)]
    for i in range(1, len(out)):
        while out[i] and out[i][0] in "，。；、！？…—）“”":
            out[i - 1] += out[i][0]
            out[i] = out[i][1:]
    return [ln for ln in out if ln]


def draw_date(d, scene, s):
    txt = " · ".join(x for x in (scene.get("date"), scene.get("weather")) if x)
    if txt:
        draw_text(d, [12, 56], [[txt, "ink"]], 6.6, s, bold=True, box=3, align="left")


def draw_captions(d, shot, t, s):
    for cap in shot.get("captions", []):
        t0, t1 = cap.get("t", [0, shot["dur"]])
        if not (t0 <= t < t1):
            continue
        lines = [cap["parts"]] if "parts" in cap else [[[ln, INK]] for ln in wrap(cap["text"], 9.5, 184)]
        y = CAP_Y - (len(lines) - 1) * 7
        for parts in lines:
            draw_text(d, [W / 2, y], parts, 9.5, s, box=3)
            y += 14


def draw_chat(d, f, t, frame, s):
    """屏幕特写里的对话框：一句一句打出来。lines: [{"who": "me"/"ai", "text": ...}]"""
    x, y, w, h = f["xy"][0] * s, f["xy"][1] * s, f["w"] * s, f.get("h", 110) * s
    d.rounded_rectangle([x, y, x + w, y + h], radius=4 * s, fill=(30, 34, 46), outline=(96, 104, 128), width=max(1, s // 2))
    d.rectangle([x, y, x + w, y + 9 * s], fill=(44, 50, 68))
    d.text((x + 6 * s, y + 4.6 * s), f.get("title", "AI 助手"), font=font(5.4 * s, True), fill=(170, 196, 236), anchor="lm")
    size, cps, yy, start = f.get("size", 7.6), f.get("cps", 9), y + 16 * s, 0.5
    fnt = font(size * s)
    for ln in f["lines"]:
        txt, me = ln["text"], ln.get("who") == "me"
        shown = t - f["t"][0] - start
        if shown <= 0:
            break
        n = min(len(txt), int(shown * cps))
        for i, part in enumerate(wrap(txt, size, f["w"] - 22)):
            full = len(part)
            k = max(0, min(full, n - sum(len(p) for p in wrap(txt, size, f["w"] - 22)[:i])))
            if k <= 0 and i > 0:
                break
            tw = d.textlength(part, font=fnt) + 9 * s
            bx = x + w - 10 * s - tw if me else x + 10 * s
            d.rounded_rectangle([bx, yy, bx + tw, yy + size * s * 1.8], radius=3 * s,
                                fill=(58, 112, 196) if me else (64, 70, 90))
            d.text((bx + 4.5 * s, yy + size * s * 0.9), part[:k], font=fnt,
                   fill=(232, 242, 255) if me else (236, 238, 244), anchor="lm")
            if k < full and frame % 2:  # 打字光标
                d.rectangle([bx + 4.5 * s + d.textlength(part[:k], font=fnt), yy + size * s * 0.45,
                             bx + 6.5 * s + d.textlength(part[:k], font=fnt), yy + size * s * 1.35], fill=(200, 214, 236))
            yy += size * s * 1.8 + 4 * s
        start += len(txt) / cps + 0.45


# ---------- 镜头 ----------
class Shot:
    def __init__(self, scene, data):
        self.scene, self.d = scene, data
        self.dur = data.get("dur", 4)
        self.type = data.get("type", "map")
        if self.type != "map":
            return
        rows = expand(data["map"])
        w = max(len(r) for r in rows)
        self.rows = [r.ljust(w, ".")[:w] for r in rows]  # 行长不齐自动补齐 / 截断
        self.world_w, self.world_h = w * TILE, len(self.rows) * TILE
        bad = sorted({c for r in self.rows for c in r} - set(TILES))
        if bad:
            raise ValueError(f"地图里有未知字符 {bad}，可选：{sorted(TILES)}")
        for e in data.get("entities", []):  # 名字写错在这里就报出来，不用等到画面上找不到
            for name in [e.get("sprite")] + [k.get("sprite") for k in e.get("keys", [])]:
                if name and not assets.has(name):
                    raise ValueError(f"未知道具 {name!r}")
            if e.get("sprite") and e.get("sprite") not in assets.PROPS and e.get("params"):
                raise ValueError(f"道具 {e['sprite']!r} 是字符画，不接受参数 params")
            ts = [k["t"] for k in e.get("keys", [])]
            if ts != sorted(ts) or not ts:
                raise ValueError(f"实体 {e} 的关键帧时间必须是递增且非空的")
            if e.get("actor") == "person":
                for k in [{"who": e.get("who", "me")}] + e["keys"]:
                    if k.get("who") and k["who"] not in people.CAST:
                        raise ValueError(f"未知人物 {k['who']!r}，可选：{sorted(people.CAST)}")
                    if k.get("pose") and k["pose"] not in people.HEIGHT:
                        raise ValueError(f"未知姿势 {k['pose']!r}，可选：{sorted(people.HEIGHT)}")

    # ---- 基本取值 ----
    def camera(self, t):
        keys = self.d.get("camera")
        x, y = state(keys, t)[1:3] if keys else (0, 0)
        cw, ch = max(self.world_w, W), max(self.world_h, H)
        return (round(min(max(0, x), cw - W) if self.world_w >= W else (W - self.world_w) / 2),
                round(min(max(0, y), ch - H) if self.world_h >= H else (H - self.world_h) / 2))

    def bg(self, t):
        keys = self.d.get("bg") or [{"t": 0, "top": "#1a1c22", "bottom": "#1a1c22"}]
        return keyed(keys, t, "top", "#000"), keyed(keys, t, "bottom", "#000")

    def dark(self, t):
        return max(0.0, min(1.0, keyed(self.d.get("dark", 0), t, "v", 0)))

    def fade(self, t):
        k = 1.0
        if self.type in ("text", "chat"):  # 黑屏文字镜头默认淡入淡出
            fi, fo = self.d.get("fade_in", 0.5), self.d.get("fade_out", 0.6)
        else:
            fi, fo = self.d.get("fade_in", 0), self.d.get("fade_out", 0)
        if fi:
            k = min(k, t / fi)
        if fo:
            k = min(k, (self.dur - t) / fo)
        return max(0.0, k)

    def tile_at(self, x, y):
        """脚底 (x, y) 踩在哪块瓦片上。"""
        tx, ty = int(x // TILE), int((y - 1) // TILE)
        if 0 <= ty < len(self.rows) and 0 <= tx < len(self.rows[ty]):
            return self.rows[ty][tx]
        return " "

    def check_path(self, keys, solids=()):
        """检查走路路线：每一段都必须踩在可走的瓦片上（walk 指定），且不撞进 solids 矩形。"""
        walk = self.d.get("walk")
        pts = sorted([(k["t"], k["x"], k["y"]) for k in keys if "x" in k])
        blink = {k["t"] for k in keys if k.get("blink")}
        for (t0, x0, y0), (t1, x1, y1) in zip(pts, pts[1:]):
            if t1 in blink or (x0, y0) == (x1, y1):  # 瞬移（起床、躺下）和原地不动的不检查
                continue
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 3))
            for i in range(n + 1):
                u = i / n
                x, y = lerp(x0, x1, u), lerp(y0, y1, u)
                ch = self.tile_at(x, y)
                if walk is not None and ch not in walk:
                    raise ValueError(f"走路路线在 ({x:.0f}, {y:.0f}) 踩到了不可走的瓦片 {ch!r}（第 {t0:.1f} 秒那段）")
                for name, a, b, c, e in solids:
                    if a <= x <= c and b <= y <= e:
                        raise ValueError(f"走路路线在 ({x:.0f}, {y:.0f}) 撞到了 {name}")

    # ---- 绘制 ----
    def draw_tiles(self, img, cam, frame):
        cx, cy = cam
        for ty in range(max(0, cy // TILE), min(len(self.rows), (cy + H) // TILE + 1)):
            row = self.rows[ty]
            for tx in range(max(0, cx // TILE), min(len(row), (cx + W) // TILE + 1)):
                if row[tx] != ".":
                    img.paste(tile_img(row[tx], tx, ty, frame), (tx * TILE - cx, ty * TILE - cy))

    def person_img(self, e, st, moving, dx, dy, frame):
        view, flip = st.get("view", "auto"), st.get("flip", False)
        if view == "auto":
            if dx:
                view, flip = "side", dx < 0
            else:
                view = "up" if dy < 0 else "down"
        pose = st.get("pose", "walk")
        if pose in people.WALK_POSES and not moving:  # 站住时腿收拢
            frame = 1
            if pose == "walk":
                pose = "stand"
        eyes = st.get("eyes")
        if eyes is None and pose in ("stand", "sit_front", "sit_back"):  # 隔几秒眨一下眼
            seed = int(_hash(int(e["keys"][0].get("x", 0)), int(e["keys"][0].get("y", 0)), 5) * 54)
            if (frame + seed) % 54 < 2:
                eyes = "closed"
        im = people.person_img(st.get("who", e.get("who", "me")), view, pose, frame, st.get("hair"), eyes, st.get("over"))
        return im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else im

    def draw_entities(self, img, t, frame, cam, ov):
        items = []
        for e in self.d.get("entities", []):
            st, x, y, moving, dx, dy = state(e["keys"], t)
            if st.get("visible", e.get("visible", True)) is False:
                continue
            sx, sy = round(x - cam[0]), round(y - cam[1])
            if -120 <= sx <= W + 120 and -260 <= sy <= H + 260:
                items.append((st.get("z", e.get("z", 0)), st.get("ys", e.get("ys", sy)), e, st, sx, sy, moving, dx, dy))
        if self.d.get("ysort", True):
            items.sort(key=lambda a: (a[0], a[1]))  # 排序高度默认等于脚底高度：越靠下越靠前
        info = {}
        for _, _, e, st, sx, sy, moving, dx, dy in items:
            bob = st.get("bob", e.get("bob", 0))
            if bob:
                sy = sy + round(bob * math.sin(t * 2 * math.pi))
            if e.get("id"):
                info[e["id"]] = (sx, sy)
            if e.get("actor") == "person":
                if st.get("shadow", e.get("shadow", True)):
                    sh = assets.sprite_img("shadow")
                    img.paste(sh, (sx - 6, sy - 2), sh)
                im = self.person_img(e, st, moving, dx, dy, frame)
                top = sy - im.height
            else:
                name = st.get("sprite", e.get("sprite"))
                params = {**e.get("params", {}), **st.get("params", {})}
                spf = assets.fps(name)
                fi = int(t * spf) % assets.frame_count(name) if spf else st.get("frame", e.get("frame", 0))
                im = assets.sprite_img(name, fi, **params)
                if st.get("flip", e.get("flip", False)):
                    im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                top = sy - im.height
            img.paste(im, (sx - im.width // 2, sy - im.height), im)
            label = st.get("label", e.get("label"))
            if label:
                ov.append(([sx, top - 8], [[label, e.get("label_color", "ink")]], 6.4, 2, False))
        return info

    def draw_fx(self, img, t, frame, cam, ov, panels):
        d = ImageDraw.Draw(img)
        for f in self.d.get("fx", []):
            t0, t1 = f.get("t", [0, self.dur])
            if not (t0 <= t < t1):
                continue
            off = (0, 0) if f.get("space") == "screen" else cam
            kind, col = f["fx"], color(f.get("color", "gold"), PIXCOL)
            span, u = max(1e-6, t1 - t0), (t - t0) / max(1e-6, t1 - t0)

            def pt(p):
                return (round(p[0] - off[0]), round(p[1] - off[1]))

            def soft(name, xy, alpha):  # 贴一张半透明的小图（蒸汽、Zzz）
                im = assets.sprite_img(name, frame // 5 % assets.frame_count(name))
                mask = im.getchannel("A").point(lambda v: int(v * alpha))
                img.paste(im, (xy[0] - im.width // 2, xy[1] - im.height // 2), mask)

            if kind == "ring":
                xy = pt(f["xy"])
                r0, r1 = f.get("r", [4, 22])
                r = lerp(r0, r1, min(1, u * 2))
                if r > 1:
                    d.ellipse([xy[0] - r, xy[1] - r * f.get("squash", 1), xy[0] + r, xy[1] + r * f.get("squash", 1)], outline=col, width=2)
            elif kind == "pulse":  # 一圈接一圈：闹钟响、消息提示
                every, (r0, r1) = f.get("every", 0.7), f.get("r", [4, 16])
                xy = pt(f["xy"])
                for j in (int((t - t0) / every) - 1, int((t - t0) / every)):
                    ph = ((t - t0) - j * every) / every
                    if j >= 0 and 0 <= ph < 1:
                        r = lerp(r0, r1, ph)
                        d.ellipse([xy[0] - r, xy[1] - r * 0.7, xy[0] + r, xy[1] + r * 0.7], outline=col, width=2)
            elif kind in ("burst", "twinkle"):
                xy = pt(f["xy"])
                if kind == "twinkle":
                    pts = [(xy, 0)]
                else:
                    n, dist = f.get("n", 6), f.get("dist", 22)
                    uu = min(1, (t - t0) / (span * 0.6))
                    pts = [((xy[0] + dist * uu * math.cos(2 * math.pi * i / n + 0.4),
                             xy[1] + dist * uu * math.sin(2 * math.pi * i / n + 0.4)), uu) for i in range(n)]
                for p, uu in pts:
                    im = assets.sprite_img("sparkle", 1 if kind == "burst" and uu > 0.8 else frame + int(p[0]))
                    img.paste(im, (round(p[0]) - 2, round(p[1]) - 2), im)
            elif kind == "arrow":
                p0, p1 = pt(f["from"]), pt(f["to"])
                uu = min(1, (t - t0) / f.get("grow", 0.6))
                uu = uu * uu * (3 - 2 * uu)
                p = (lerp(p0[0], p1[0], uu), lerp(p0[1], p1[1], uu))
                d.line([p0, p], fill=col, width=2)
                if uu >= 1:
                    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
                    bx, by = p1[0] - 7 * math.cos(ang), p1[1] - 7 * math.sin(ang)
                    d.polygon([p1, (bx + 3.5 * math.sin(ang), by - 3.5 * math.cos(ang)),
                               (bx - 3.5 * math.sin(ang), by + 3.5 * math.cos(ang))], fill=col)
            elif kind == "rain":  # 下雨（铺满屏幕）
                n, sp = f.get("n", 70), f.get("speed", 320)
                for i in range(n):
                    x = (_hash(i, 1) * (W + 40) + t * 25) % (W + 40) - 20
                    y = (_hash(i, 2) * (H + 40) + t * sp * (0.8 + 0.4 * _hash(i, 3))) % (H + 40) - 20
                    d.line([(x, y), (x - 2, y + 7)], fill=col)
            elif kind == "steam":
                n = f.get("n", 2)
                for k in range(n):
                    ph = (t / f.get("period", 1.6) + k / n) % 1
                    soft("steam", pt([f["xy"][0] + 3 * math.sin(ph * 6 + k * 2) + (k - 0.5) * 5, f["xy"][1] - 15 * ph]), 0.75 * (1 - ph))
            elif kind == "zzz":
                n = f.get("n", 2)
                for k in range(n):
                    ph = (t / f.get("period", 2.4) + k / n) % 1
                    soft("zzz_big" if ph > 0.5 else "zzz_small",
                         pt([f["xy"][0] + 9 * ph + 2 * math.sin(ph * 5), f["xy"][1] - 17 * ph]), 1 - ph * ph)
            elif kind == "text":
                xy = pt(f["xy"])
                ov.append((xy, f["parts"], f.get("size", 7.5), f.get("box", 2), False))
            elif kind == "tinytext":  # 3x5 像素小字：小闹钟上的数字
                text = f.get("text") or clock_text(f["t0"], f["t1"], u)
                x, y = pt(f["xy"])
                if f.get("center"):
                    x -= assets.tiny_width(text) / 2
                assets.tiny(d, x, y, text, f.get("color", "R"))
            elif kind == "say":  # 头顶冒一句话
                xy = pt(f["xy"])
                ov.append(([xy[0], xy[1] - 14], [[f["text"], "ink"]], 6.5, 2, True))
            elif kind == "chat":
                panels.append(f)

    def apply_lights(self, img, t, frame, cam, info):
        """压暗 + 按光源挖亮。屏幕和手机的光会闪，手机的光跟着人走。"""
        k = self.dark(t)
        rng = [0, self.dur]
        lights = [L for L in self.d.get("lights", []) if L.get("t", rng)[0] <= t < L.get("t", rng)[1]]
        if k <= 0 and not lights:
            return img
        darkened = Image.blend(img, Image.new("RGB", img.size, rgb(self.d.get("tint", "#101430"))), k) if k > 0 else None
        mask = Image.new("L", img.size, int(255 * k)) if k > 0 else None
        glows = {"warm": Image.new("L", img.size, 0), "cool": Image.new("L", img.size, 0)}
        for L in lights:
            r, sq, off = L.get("r", 40), L.get("squash", 0.7), L.get("off", [0, 0])
            if L.get("follow"):
                bx, by = info.get(L["follow"], (0, 0))
            else:
                bx, by = L["xy"][0] - cam[0], L["xy"][1] - cam[1]
            px, py = bx + off[0], by + off[1]
            inten = L.get("int", 1.0) * (1 + L.get("flicker", 0) * (_hash(frame, int(px) // 8) - 0.5) * 2)
            if inten <= 0.01:
                continue
            w, h = max(4, int(2 * r)), max(4, int(2 * r * sq))
            lm = _gradient(w, h).point(lambda v, i=inten: min(255, int(v * i)))
            full = Image.new("L", img.size, 0)
            full.paste(lm, (round(px - w / 2), round(py - h / 2)))
            if mask is not None:
                mask = ImageChops.subtract(mask, full)
            g = glows["cool" if L.get("cool") else "warm"]
            g.paste(ImageChops.lighter(g, full.point(lambda v: v // 3)))
        out = Image.composite(darkened, img, mask) if mask is not None else img
        if lights:  # 光圈内带一点颜色：暖光发黄，冷光发蓝
            out = Image.composite(Image.blend(out, Image.new("RGB", img.size, (255, 214, 140)), 0.22), out, glows["warm"])
            out = Image.composite(Image.blend(out, Image.new("RGB", img.size, (150, 190, 255)), 0.22), out, glows["cool"])
        return out

    def render(self, i, fps, s):
        t = i / fps
        k = self.fade(t)
        if self.type in ("text", "chat"):
            big = Image.new("RGB", (W * s, H * s), self.d.get("bg", "#0c0c10"))
            d = ImageDraw.Draw(big)
            if self.type == "chat":  # 屏幕特写
                for f in self.d.get("fx", []):
                    if f["fx"] == "chat":
                        draw_chat(d, dict(f, t=f.get("t", [0, self.dur])), t, i, s)
            else:
                lines = self.d.get("lines", [])
                for j, ln in enumerate(lines):
                    parts = ln if isinstance(ln, list) else [[ln, self.d.get("color", "paper")]]
                    draw_text(d, [W / 2, H / 2 + (j - (len(lines) - 1) / 2) * 20], parts, self.d.get("size", 10), s, bold=True)
            return big.point(lambda v: int(v * k)) if k < 1 else big
        top, bot = self.bg(t)
        if (top, bot) not in _sky:
            sky = Image.new("RGB", (W, H))
            sd = ImageDraw.Draw(sky)
            for yy in range(H):
                sd.line([(0, yy), (W, yy)], fill=mix(top, bot, yy / (H - 1)))
            _sky[(top, bot)] = sky
        img = _sky[(top, bot)].copy()
        cam = self.camera(t)
        self.draw_tiles(img, cam, i)
        ov, panels = [], []
        info = self.draw_entities(img, t, i, cam, ov)
        self.draw_fx(img, t, i, cam, ov, panels)
        img = self.apply_lights(img, t, i, cam, info)
        if k < 1:
            img = img.point(lambda v: int(v * k))
        big = img.resize((W * s, H * s), Image.NEAREST)
        d = ImageDraw.Draw(big)
        for xy, parts, size, box, tail in ov:  # 舞台里的标签先画
            draw_text(d, xy, parts, size, s, bold=True, box=box, tail=tail)
        for f in panels:
            draw_chat(d, f, t, i, s)
        if self.d.get("date"):
            draw_date(d, self.scene, s)
        draw_captions(d, self.d, t, s)
        return big


_grad_cache = {}


def _gradient(w, h):
    """中心亮、四周暗的椭圆光斑。"""
    key = (w, h)
    if key not in _grad_cache:
        _grad_cache[key] = ImageChops.invert(Image.radial_gradient("L").resize((w, h)))
    return _grad_cache[key]


_sky = {}


class Scene:
    def __init__(self, data, path=None):
        self.d, self.path = data, path
        self.fps = data.get("fps", 12)
        self.shots = [Shot(self, x) for x in data["shots"]]

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as fp:
            return cls(json.load(fp), path)

    def get(self, key, default=None):
        return self.d.get(key, default)

    def __getitem__(self, key):
        return self.d[key]

    def iter_frames(self, s=2):
        for shot in self.shots:
            for i in range(int(round(shot.dur * self.fps))):
                yield shot.render(i, self.fps, s)

    def frames(self, s=2):
        return list(self.iter_frames(s))


def save_avi(frames, path, fps, quality=88):
    """把帧写成一个无声的视频文件（MJPEG 编码的 AVI）。电脑上没有 ffmpeg，所以文件头自己拼。
    剪映、Windows 自带的播放器都能直接打开；在里面配好音，再导出成 mp4 就行。"""
    import io
    import struct

    jpgs = []
    for fr in frames:
        buf = io.BytesIO()
        fr.convert("RGB").save(buf, "JPEG", quality=quality, subsampling=2)  # 70 秒约 220MB；再低一档画质肉眼看不出差别
        jpgs.append(buf.getvalue())
    w, h = Image.open(io.BytesIO(jpgs[0])).size
    biggest = max(map(len, jpgs))

    def chunk(tag, data):  # RIFF 块：四个字母 + 长度 + 内容（奇数长度补一个 0）
        return tag + struct.pack("<I", len(data)) + data + (b"\0" if len(data) % 2 else b"")

    def lst(tag, data):
        return chunk(b"LIST", tag + data)

    avih = struct.pack("<14I", round(1e6 / fps), biggest * fps, 0, 0x10, len(jpgs), 0, 1, biggest, w, h, 0, 0, 0, 0)
    strh = (b"vidsMJPG" + struct.pack("<IHH", 0, 0, 0) + struct.pack("<8I", 0, 1, fps, 0, len(jpgs), biggest, 0xFFFFFFFF, 0)
            + struct.pack("<4h", 0, 0, w, h))
    strf = struct.pack("<IiiHH4sIiiII", 40, w, h, 1, 24, b"MJPG", w * h * 3, 0, 0, 0, 0)
    movi, index, pos = b"", [], 4  # 每帧一个 00dc 块；偏移从列表类型 "movi" 四个字母算起，所以从 4 开始
    for jpg in jpgs:
        index.append(struct.pack("<4sIII", b"00dc", 0x10, pos, len(jpg)))  # 都是关键帧；偏移从 "movi" 四个字母算起
        movi += chunk(b"00dc", jpg)
        pos += 8 + len(jpg) + len(jpg) % 2
    body = (b"AVI " + lst(b"hdrl", chunk(b"avih", avih) + lst(b"strl", chunk(b"strh", strh) + chunk(b"strf", strf)))
            + lst(b"movi", movi) + chunk(b"idx1", b"".join(index)))
    with open(path, "wb") as fp:
        fp.write(b"RIFF" + struct.pack("<I", len(body)) + body)
    return len(jpgs), os.path.getsize(path)


def save_gif(frames, path, fps):
    h = frames[0].height
    sample = Image.new("RGB", (frames[0].width, h * 8))
    for i in range(8):
        sample.paste(frames[len(frames) * i // 8], (0, h * i))
    pal = sample.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    ps = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    ps[0].save(path, save_all=True, append_images=ps[1:], duration=round(1000 / fps), loop=0)


def save_sheet(frames, path, fps, n=8):
    """抽 n 帧拼成一张检查图（每帧左上角标秒数）。"""
    w, h = frames[0].size
    n = min(n, len(frames))
    sheet = Image.new("RGB", (w * n, h), PAPER2)
    d = ImageDraw.Draw(sheet)
    for i in range(n):
        idx = int(len(frames) * i / n)
        sheet.paste(frames[idx], (i * w, 0))
        d.text((i * w + 6, 6), f"{idx / fps:.1f}s", font=font(9), fill="#ffffff", anchor="la",
               stroke_width=1, stroke_fill=INK)
    sheet.save(path)
