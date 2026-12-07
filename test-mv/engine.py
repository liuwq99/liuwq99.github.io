# -*- coding: utf-8 -*-
"""渲染器：把镜头描述画成像素动画。做作品一般不用改本文件，画面写在各个作品文件里。

一个作品 = 若干镜头（shot）按顺序播放。画面 216x384 像素，导出时整数倍放大，保持像素颗粒。

── 镜头类型 "map"（舞台镜头）──────────────────────────────────────
  dur        时长（秒）
  map        地图字符画：一个字符 = 8x8 像素的地形瓦片（见 assets.TILES）。不要地形就全写 "."
  bg         底色渐变 [{"t":0,"top":"#色","bottom":"#色"}, ...]，地图里 "." 的地方透出它
  camera     [{"t":0,"x":0,"y":0}, ...] 镜头左上角在世界里的位置，自动限制在地图内
  entities   人物 / 道具的关键帧（见下）。默认按脚底高度排前后，"ysort": false 可关闭
  fx         特效：ring / pulse / burst / twinkle / rain / steam / smoke / text
  lights     [{"xy":[x,y],"r":半径,"int":0~1,"t":[起,止],"follow":"实体id","off":[dx,dy],
               "flicker":0.1,"squash":0.6,"cool":true,"glow":"#色","g":0.3}]
             光 = 在压暗的画面上挖亮一块，再罩一圈淡淡的颜色（光晕）
  dark       压暗程度 0~1，可写成 [{"t":0,"v":0.8},{"t":1,"v":0}] 随时间变化。夜景直接画成夜色时写 0，只用光晕
  tint       压暗时偏的颜色，默认夜蓝
  fade_in / fade_out   淡入淡出秒数

── 镜头类型 "art"（整幅自己画）───────────────────────────────────
  用 @art("名字") 登记一个函数 fn(秒, 帧号, 帧率, 镜头参数) → 216x384 的 RGB 图，
  镜头里写 "art": "名字"。特写这类没法用小道具拼的画面用它。

── 镜头类型 "text"（黑屏文字）────────────────────────────────────
  lines / color / bg

── 实体（entity）─────────────────────────────────────────────────
  "actor":"person" 是像素小人（"who" 见 people.CAST）；否则 "sprite":"道具名"，"params":{...}
  keys  关键帧 [{"t":秒,"x":..,"y":..}]，(x,y) 是脚底 / 底边中心的世界坐标。不动的道具可以不写 keys，直接写 "x"、"y"
        可选：view（down / up / side / auto）、pose、hair、eyes、flip、visible、sprite、params、ease、over
        写过一次就一直生效，直到再次修改。view 默认 auto：随移动方向自动转身
  id    实体名字，给灯光和烟雾的 follow 用
  z     前后层级，小的先画；ys   用来排前后的高度，默认等于脚底高度
"""

import math
import os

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
        m = r.split(":", 1)
        out.extend([m[1]] * int(m[0]) if m[0].isdigit() and len(m) == 2 else [r])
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


# ---------- 文字 ----------
def draw_text(d, xy, parts, size, s, bold=False, box=0, align="center"):
    """parts: [[文字, 颜色名或#色值], ...]，在 xy 处画一行字。box>0 时垫纸底。"""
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
    for (txt, col), w in zip(parts, widths):
        d.text((x0, cy), txt, font=f, fill=color(col, TEXTCOL), anchor="lm")
        x0 += w
    return total / s


# ---------- 烟 ----------
def smoke_points(t, t0, xy, f):
    """算出某一刻烟在哪些像素上。每一缕是一条飘动的小轨迹：从 xy 出发往上飘，被风吹歪；
    刚冒出来时是连着的一细条，越老越稀、越淡。f["until"] 是停烟的时刻：之后不再冒新的，已经冒出来的接着飘完。
    返回 [(x, y, 浓度 0~1), ...]。"""
    every, life = f.get("every", 0.5), f.get("life", 2.4)
    wind, rise, sway, k0 = f.get("wind", -14), f.get("rise", 16), f.get("sway", 3), f.get("k", 1.0)
    freq, step = f.get("freq", 5), 1.5 / max(8, math.hypot(f.get("wind", -14), f.get("rise", 16)))  # 轨迹上每隔 1.5 像素取一个点
    out = []
    for j in range(int((min(t, f.get("until", t)) - t0) / every) + 1):
        a = t - t0 - j * every  # 这一缕的烟头已经飘了多少秒
        ph, dx = _hash(j, 3) * 6.28, (_hash(j, 9) - 0.5) * 2
        for m in range(60):
            am = a - m * step  # 往回数，轨迹上更早飘出来的点
            if am < 0:
                break
            k = min(1, am / 0.15) * (1 - a / life) * (1 - m * step / 50) * k0
            if k > 0.06 and k * _hash(j, m, 7) > 0.12:  # 越靠尾巴越稀
                out.append((xy[0] + dx + wind * am + sway * math.sin(am * freq + ph),
                            xy[1] - rise * am * (1 - 0.2 * am / life), k))
    return out


def draw_smoke(img, pts, light="#b4b8dc", mid="#767ca8"):
    """把 smoke_points 算出来的点画到 img 上。浓的地方亮一点，淡的地方暗一点。"""
    px = img.load()
    for x, y, k in pts:
        x, y = round(x), round(y)
        if 0 <= x < img.width and 0 <= y < img.height:
            px[x, y] = rgb(light if k >= 0.5 else mid)
            if k >= 0.8:  # 刚冒出来的烟粗一点
                px[x + 1, y] = rgb(mid)


# ---------- 镜头 ----------
ART = {}


def art(name):
    """把一个函数登记成镜头类型 "art"：fn(秒, 帧号, 帧率, 镜头参数) → 216x384 的 RGB 图。"""
    def wrap(fn):
        ART[name] = fn
        return fn
    return wrap


class Shot:
    def __init__(self, scene, data):
        self.scene, self.d = scene, data
        self.dur = data.get("dur", 4)
        self.type = data.get("type", "map")
        if self.type == "art" and data.get("art") not in ART:
            raise ValueError(f"未登记的 art 镜头 {data.get('art')!r}，要先在画面函数上写 @art('名字')")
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
            if "keys" not in e:  # 不动的东西直接写 x、y 就行，不用写关键帧
                e["keys"] = [{"t": 0, "x": e.pop("x", 0), "y": e.pop("y", 0)}]
            for k in ("view", "pose", "over", "hair", "eyes", "flip", "shadow"):  # 写在实体上的样子，第一帧就有
                if k in e and k not in e["keys"][0]:
                    e["keys"][0][k] = e.pop(k)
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
        return (int(min(max(0, x), cw - W)) if self.world_w >= W else (W - self.world_w) / 2,
                int(min(max(0, y), ch - H)) if self.world_h >= H else (H - self.world_h) / 2)  # 向下取整：横移时挪格的节奏才是匀的

    def bg(self, t):
        keys = self.d.get("bg") or [{"t": 0, "top": "#1a1c22", "bottom": "#1a1c22"}]
        return keyed(keys, t, "top", "#000"), keyed(keys, t, "bottom", "#000")

    def dark(self, t):
        return max(0.0, min(1.0, keyed(self.d.get("dark", 0), t, "v", 0)))

    def fade(self, t):
        k = 1.0
        if self.type == "text":  # 黑屏文字镜头默认淡入淡出
            fi, fo = self.d.get("fade_in", 0.5), self.d.get("fade_out", 0.6)
        else:
            fi, fo = self.d.get("fade_in", 0), self.d.get("fade_out", 0)
        if fi:
            k = min(k, t / fi)
        if fo:
            k = min(k, (self.dur - t) / fo)
        return max(0.0, k)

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
        if eyes is None and pose in ("stand", "lean") and view != "up":  # 隔几秒眨一下眼
            seed = int(_hash(int(e["keys"][0].get("x", 0)), int(e["keys"][0].get("y", 0)), 5) * 54)
            if (frame + seed) % 54 < 2:
                eyes = "closed"
        im = people.person_img(st.get("who", e.get("who", "me")), view, pose, frame, st.get("hair"), eyes, st.get("over"))
        return im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else im

    def draw_entities(self, img, t, frame, cam):
        items, info = [], {}  # info：有 id 的东西在画面上的位置，给跟着它走的烟和光用
        for e in self.d.get("entities", []):
            st, x, y, moving, dx, dy = state(e["keys"], t)
            if e.get("id"):  # 藏起来的东西也记着位置：跟着它走的烟和光不会跳到画面角上
                info[e["id"]] = (round(x - cam[0]), round(y - cam[1]))
            if st.get("visible", e.get("visible", True)) is False:
                continue
            sx, sy = round(x - cam[0]), round(y - cam[1])
            if -120 <= sx <= W + 120 and -260 <= sy <= H + 260:
                items.append((st.get("z", e.get("z", 0)), st.get("ys", e.get("ys", sy)), e, st, sx, sy, moving, dx, dy))
        if self.d.get("ysort", True):
            items.sort(key=lambda a: (a[0], a[1]))  # 排序高度默认等于脚底高度：越靠下越靠前
        for _, _, e, st, sx, sy, moving, dx, dy in items:
            bob = st.get("bob", e.get("bob", 0))
            if bob:
                sy = sy + round(bob * math.sin(t * 2 * math.pi))
            if e.get("actor") == "person":
                if st.get("shadow", e.get("shadow", True)):
                    sh = assets.sprite_img("shadow")
                    img.paste(sh, (sx - 6, sy - 2), sh)
                im = self.person_img(e, st, moving, dx, dy, frame)
            else:
                name = st.get("sprite", e.get("sprite"))
                params = {**e.get("params", {}), **st.get("params", {})}
                spf = assets.fps(name)
                fi = int(t * spf) % assets.frame_count(name) if spf else st.get("frame", e.get("frame", 0))
                im = assets.sprite_img(name, fi, **params)
                if st.get("flip", e.get("flip", False)):
                    im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            img.paste(im, (sx - im.width // 2, sy - im.height), im)
        return info

    def draw_fx(self, img, t, frame, cam, info):
        d, ov = ImageDraw.Draw(img), []  # ov：最后要画的文字标签
        for f in self.d.get("fx", []):
            t0, t1 = f.get("t", [0, self.dur])
            if not (t0 <= t < t1):
                continue
            off = (0, 0) if f.get("space") == "screen" else cam
            kind, col = f["fx"], color(f.get("color", "gold"), PIXCOL)
            span, u = max(1e-6, t1 - t0), (t - t0) / max(1e-6, t1 - t0)

            def pt(p):  # 世界坐标 → 画面坐标
                return (round(p[0] - off[0]), round(p[1] - off[1]))

            if kind == "ring":
                xy = pt(f["xy"])
                r0, r1 = f.get("r", [4, 22])
                r = lerp(r0, r1, min(1, u * 2))
                if r > 1:
                    d.ellipse([xy[0] - r, xy[1] - r * f.get("squash", 1), xy[0] + r, xy[1] + r * f.get("squash", 1)], outline=col, width=2)
            elif kind == "pulse":  # 一圈接一圈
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
                    im = assets.sprite_img("steam", frame // 5 % assets.frame_count("steam"))
                    mask = im.getchannel("A").point(lambda v, a=0.75 * (1 - ph): int(v * a))
                    x, y = pt([f["xy"][0] + 3 * math.sin(ph * 6 + k * 2) + (k - 0.5) * 5, f["xy"][1] - 15 * ph])
                    img.paste(im, (x - im.width // 2, y - im.height // 2), mask)
            elif kind == "smoke":  # 一缕缕往上飘的烟
                xy = info.get(f["follow"], (0, 0)) if f.get("follow") else pt(f["xy"])
                draw_smoke(img, smoke_points(t, t0, (xy[0] + f.get("off", [0, 0])[0], xy[1] + f.get("off", [0, 0])[1]), f),
                           f.get("light", "#b4b8dc"), f.get("mid", "#767ca8"))
            elif kind == "text":
                ov.append((pt(f["xy"]), f["parts"], f.get("size", 7.5), f.get("box", 2)))
        return ov

    def apply_lights(self, img, t, frame, cam, info):
        """压暗 + 按光源挖亮 + 光圈里带一圈颜色。dark 为 0 时只剩光晕。"""
        k = self.dark(t)
        rng = [0, self.dur]
        lights = [L for L in self.d.get("lights", []) if L.get("t", rng)[0] <= t < L.get("t", rng)[1]]
        if k <= 0 and not lights:
            return img
        darkened = Image.blend(img, Image.new("RGB", img.size, rgb(self.d.get("tint", "#101430"))), k) if k > 0 else None
        mask = Image.new("L", img.size, int(255 * k)) if k > 0 else None
        glows = {}  # 光晕颜色 → 遮罩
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
            gc = L.get("glow") or ("#96beff" if L.get("cool") else "#ffd68c")
            g = glows.setdefault(gc, Image.new("L", img.size, 0))
            g.paste(ImageChops.lighter(g, full.point(lambda v, s=L.get("g", 0.3): int(v * s))))
        out = Image.composite(darkened, img, mask) if mask is not None else img
        for gc, g in glows.items():
            out = Image.composite(Image.new("RGB", img.size, rgb(gc)), out, _stepped(g))
        return out

    def render(self, i, fps, s):
        t = i / fps
        k = self.fade(t)
        if self.type == "art":
            big = ART[self.d["art"]](t, i, fps, self.d).resize((W * s, H * s), Image.NEAREST)
        elif self.type == "text":
            big = Image.new("RGB", (W * s, H * s), self.d.get("bg", "#0c0c10"))
            d = ImageDraw.Draw(big)
            lines = self.d.get("lines", [])
            for j, ln in enumerate(lines):
                parts = ln if isinstance(ln, list) else [[ln, self.d.get("color", "paper")]]
                draw_text(d, [W / 2, H / 2 + (j - (len(lines) - 1) / 2) * 20], parts, self.d.get("size", 10), s, bold=True)
        else:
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
            info = self.draw_entities(img, t, i, cam)
            ov = self.draw_fx(img, t, i, cam, info)
            img = self.apply_lights(img, t, i, cam, info)
            big = img.resize((W * s, H * s), Image.NEAREST)
            d = ImageDraw.Draw(big)
            for xy, parts, size, box in ov:
                draw_text(d, xy, parts, size, s, bold=True, box=box)
        return big.point(lambda v: int(v * k)) if k < 1 else big


_grad_cache = {}


def _gradient(w, h):
    """中心亮、四周暗的椭圆光斑。"""
    key = (w, h)
    if key not in _grad_cache:
        _grad_cache[key] = ImageChops.invert(Image.radial_gradient("L").resize((w, h)))
    return _grad_cache[key]


_BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
_bayer_cache = {}


def _stepped(g):
    """把光晕的遮罩分成四级，级与级之间用 4x4 抖动过渡：光是渐变的，又不冒出一堆中间色。
    最淡的那一截先切掉，不然光晕会摊成一大片稀疏的点。"""
    if g.size not in _bayer_cache:
        b = Image.new("L", g.size)
        px = b.load()
        for y in range(g.size[1]):
            for x in range(g.size[0]):
                px[x, y] = _BAYER[y % 4][x % 4] * 4
        _bayer_cache[g.size] = b
    g = g.point(lambda v: min(255, max(0, v - 70) * 2))
    return ImageChops.add(g, _bayer_cache[g.size]).point(lambda v: (0, 85, 170, 255)[min(3, v * 4 // 256)])


_sky = {}


class Scene:
    def __init__(self, data, path=None):
        self.d, self.path = data, path
        self.fps = data.get("fps", 12)
        self.shots = [Shot(self, x) for x in data["shots"]]

    def get(self, key, default=None):
        return self.d.get(key, default)

    def __getitem__(self, key):
        return self.d[key]

    def bounds(self):
        """每个镜头从第几帧开始、有几帧。"""
        out, start = [], 0
        for shot in self.shots:
            n = int(round(shot.dur * self.fps))
            out.append((start, n, shot.d.get("beat", ""), shot.d.get("line", "")))
            start += n
        return out

    def iter_frames(self, s=2):
        for shot, (start, n, _, _) in zip(self.shots, self.bounds()):
            for i in range(n):
                yield shot.render(i, self.fps, s)

    def frame_at(self, t, s=2):
        """某一秒的画面。"""
        for shot, (start, n, _, _) in zip(self.shots, self.bounds()):
            if t < n / self.fps or shot is self.shots[-1]:
                return shot.render(min(n - 1, max(0, int(t * self.fps))), self.fps, s)
            t -= n / self.fps


def save_avi(frames, path, fps, quality=88):
    """把帧写成一个无声的视频文件（MJPEG 编码的 AVI）。电脑上没有 ffmpeg，所以文件头自己拼。
    剪映、Windows 自带的播放器都能直接打开；在里面配好音，再导出成 mp4 就行。"""
    import io
    import struct

    jpgs = []
    for fr in frames:
        buf = io.BytesIO()
        fr.convert("RGB").save(buf, "JPEG", quality=quality, subsampling=2)  # 20 秒约 60MB；再低一档画质肉眼看不出差别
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
