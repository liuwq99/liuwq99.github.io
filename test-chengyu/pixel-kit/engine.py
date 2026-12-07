# -*- coding: utf-8 -*-
"""渲染器：把场景描述（JSON）画成像素动画。做成语视频不需要改本文件。

一个场景 = 一个成语视频 = 若干镜头（shot）按顺序播放。

── 镜头类型 "map"（舞台镜头）──────────────────────────────────────
  dur       时长（秒）
  map       地图字符画：一个字符 = 8x8 像素的地形瓦片，字符含义见 assets.TILES
            行可写成 "34:....." 表示重复 34 次；每行不必等长（自动补齐）
            地图可以比屏幕大，配合 camera 卷动。世界坐标单位 = 像素
  solid     可选：哪些字符算"地面"（配合实体的 ground:true），默认除 "." 外全部
  bg        天空渐变 [{"t":0,"top":"#颜色","bottom":"#颜色"}, ...]，可随时间变化
  camera    [{"t":0,"x":0,"y":0}, ...] 镜头左上角在世界中的位置，自动限制在地图范围内
  entities  演员 / 道具的关键帧（见下）
  fx        特效：arrow / ring / burst / twinkle / text
  captions  [{"t":[起,止], "text": "字幕"}]
  texts     舞台里的固定文字 [{"xy":[x,y],"parts":[["远","gold"]]}]

── 实体（entity）─────────────────────────────────────────────────
  "actor":"stick" 是火柴人；否则 "sprite":"道具名"（见 assets.SPRITES / VARIANTS）
  keys  关键帧 [{"t":秒,"x":..,"y":..}]，(x,y) 是脚底 / 底边中心的世界坐标
        可选字段：pose 姿势、anim 动作(walk/run/wave)、flip 翻转、visible、
        sprite、rot 旋转、ease 缓动。写过一次就一直生效，直到再次修改
        "ground":true 表示 y 自动贴着地形表面，只需给 x（加载时会检查沿途有没有地面）
  scale    放大倍率（整数），道具和火柴人都适用
  auto_flip true 表示随移动方向自动转身；label 文字标签，跟随实体显示在头顶

── 镜头类型 "card"（知识卡片）────────────────────────────────────
  head / rows / meaning / tip / example
"""

import json
import math
import re

from PIL import Image, ImageDraw, ImageFont

import assets
from assets import SPRITES, TILE, TILES, VARIANTS, draw_clock, draw_stick, rgb, sprite_img, tile_img

W, H = 216, 384  # 逻辑画布（9:16）。导出时整数倍放大，保持像素颗粒
COLS, ROWS = W // TILE, H // TILE
FONT, FONT_B = "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/msyhbd.ttc"

PAPER, PAPER2, INK = "#f4ecd8", "#d9c9a3", "#1f1d1c"
TEXTCOL = {  # 文字用色（偏深，纸上看得清）
    "ink": "#1f1d1c", "gold": "#a86f12", "blue": "#2a6f9e", "red": "#c0392b",
    "gray": "#6b645c", "green": "#3d7a3a", "purple": "#7a4fa8", "paper": "#f4ecd8",
}
PIXCOL = {  # 画面里的线条用色（偏亮）
    "gold": "#e2b04a", "blue": "#4f8fbf", "red": "#cf4a3a", "ink": "#1f1d1c",
    "white": "#ffffff", "green": "#6f9a4a", "purple": "#8a63b8",
}
TITLE_Y, CAP_Y = 82, 284  # 标题 / 字幕中心高度。字幕放在抖音底部按钮区之上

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


def state(keys, t):
    """关键帧求值。返回 (累积属性, x, y, 是否正在位移, 水平朝向)。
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
    face = None
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t and "x" in a and "x" in b and b["x"] != a["x"]:
            face = 1 if b["x"] > a["x"] else -1
    return acc, x, y, moving, face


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


def wrap(text, size, width):
    """中文按字数折行；不让标点出现在行首。"""
    n = max(1, int(width // size))
    out = [text[i:i + n] for i in range(0, len(text), n)]
    for i in range(1, len(out)):
        while out[i] and out[i][0] in "，。；、！？…—）”":
            out[i - 1] += out[i][0]
            out[i] = out[i][1:]
    return [ln for ln in out if ln]


def draw_title(d, scene, s):
    x0, x1, y0, y1 = 10, W - 10, 46, 108
    d.rounded_rectangle([x0 * s, y0 * s, x1 * s, y1 * s], radius=3 * s, fill=PAPER, outline=INK, width=max(1, s // 2))
    if scene.get("pinyin"):
        draw_text(d, ((x0 + x1) / 2, y0 + 9), [[scene["pinyin"], "gray"]], 5.2, s)
    draw_text(d, ((x0 + x1) / 2, y0 + 38), scene["title_parts"], 15, s, bold=True)


def draw_captions(d, shot, t, s):
    for cap in shot.get("captions", []):
        t0, t1 = cap.get("t", [0, shot["dur"]])
        if not (t0 <= t < t1):
            continue
        if "parts" in cap:
            lines = [cap["parts"]]
        else:
            lines = [[[ln, INK]] for ln in wrap(cap["text"], 9.5, 184)]
        y = CAP_Y - (len(lines) - 1) * 7
        for parts in lines:
            draw_text(d, [W / 2, y], parts, 9.5, s, box=3)
            y += 14


def draw_card(d, card, t, s):
    d.rectangle([0, 0, W * s, H * s], fill=PAPER)
    d.rectangle([6 * s, 6 * s, (W - 6) * s, (H - 6) * s], outline=INK, width=s)
    d.rectangle([9 * s, 9 * s, (W - 9) * s, (H - 9) * s], outline=PAPER2, width=max(1, s // 2))

    def on(delay):  # 各区块依次出现
        return t >= delay

    if card.get("pinyin"):
        draw_text(d, [W / 2, 52], [[card["pinyin"], "gray"]], 5.2, s)
    draw_text(d, [W / 2, 78], card["head"], 17, s, bold=True)
    y = 108
    d.line([(24 * s, y * s), ((W - 24) * s, y * s)], fill=INK, width=max(1, s // 2))
    for i, row in enumerate(card.get("rows", [])):
        if on(0.4 + 0.4 * i):
            draw_text(d, [82, y + 22 + 27 * i], [[row["left"], "gold"]], 10.5, s, bold=True, align="right")
            draw_text(d, [96, y + 22 + 27 * i], [[row["right"], INK]], 9, s, align="left")
    y += 22 + 27 * len(card.get("rows", [])) + 4
    d.line([(24 * s, y * s), ((W - 24) * s, y * s)], fill=INK, width=max(1, s // 2))
    y += 18
    for di, (tag, key, size) in enumerate((("释义", "meaning", 9.5), ("辨析", "tip", 8.6), ("例句", "example", 8.6))):
        txt = card.get(key)
        if not txt or not on(1.4 + 0.5 * di):
            continue
        d.rounded_rectangle([24 * s, (y - 5) * s, 44 * s, (y + 5) * s], radius=1.5 * s, fill="#cf4a3a")
        draw_text(d, [34, y], [[tag, "#ffffff"]], 6.2, s)
        y += 12
        for ln in wrap(txt, size, W - 48):
            draw_text(d, [24, y], [[ln, INK]], size, s, align="left")
            y += size + 4.5
        y += 7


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
                if name and name not in SPRITES and name not in VARIANTS:
                    raise ValueError(f"未知道具 {name!r}，可选：{sorted(SPRITES) + sorted(VARIANTS)}")
            if e.get("actor") == "stick":
                for k in e.get("keys", []):
                    if k.get("pose") and k["pose"] not in assets.POSES:
                        raise ValueError(f"未知姿势 {k['pose']!r}，可选：{sorted(assets.POSES)}")
                    if k.get("anim") and k["anim"] not in assets.ANIMS:
                        raise ValueError(f"未知动作 {k['anim']!r}，可选：{sorted(assets.ANIMS)}")
            ts = [k["t"] for k in e.get("keys", [])]
            if ts != sorted(ts) or not ts:
                raise ValueError(f"实体 {e} 的关键帧时间必须是递增的")
            if e.get("ground"):  # 贴地行走的演员，沿途每一列都得有地面
                xs = [k["x"] for k in e["keys"] if "x" in k]
                for x in range(int(min(xs)), int(max(xs)) + 1, 4):
                    if self.ground(x) >= self.world_h:
                        raise ValueError(f"贴地实体在 x={x}（第 {x // TILE} 列）脚下没有地面，检查地图这一列")

    def camera(self, t):
        keys = self.d.get("camera")
        x, y = state(keys, t)[1:3] if keys else (0, 0)
        cw, ch = max(self.world_w, W), max(self.world_h, H)
        return (round(min(max(0, x), cw - W) if self.world_w >= W else (W - self.world_w) / 2),
                round(min(max(0, y), ch - H) if self.world_h >= H else (H - self.world_h) / 2))

    def bg(self, t):
        keys = self.d.get("bg") or [{"t": 0, "top": "#8fc3e8", "bottom": "#dcefd8"}]
        cur, nxt = keys[0], None
        for i, k in enumerate(keys):
            if k["t"] <= t:
                cur, nxt = k, (keys[i + 1] if i + 1 < len(keys) else None)
        top, bot = cur["top"], cur["bottom"]
        if nxt:
            u = min(1, (t - cur["t"]) / (nxt["t"] - cur["t"]))
            top, bot = mix(top, nxt["top"], u), mix(bot, nxt["bottom"], u)
        return top, bot

    def ground(self, x):
        """地形表面高度：该列从上往下第一块实心瓦片的顶。solid 可指定哪些字符算地面。"""
        solid = self.d.get("solid")
        c = min(max(int(x // TILE), 0), len(self.rows[0]) - 1)
        tops = []
        for col in (c, min(c + 1, len(self.rows[0]) - 1)):
            top = self.world_h
            for ty, row in enumerate(self.rows):
                if row[col] != "." and (solid is None or row[col] in solid):
                    top = ty * TILE
                    break
            tops.append(top)
        return lerp(tops[0], tops[1], (x % TILE) / TILE)

    def draw_tiles(self, img, cam, frame):
        cx, cy = cam
        for ty in range(max(0, cy // TILE), min(len(self.rows), (cy + H) // TILE + 1)):
            row = self.rows[ty]
            for tx in range(max(0, cx // TILE), min(len(row), (cx + W) // TILE + 1)):
                if row[tx] != ".":
                    img.paste(tile_img(row[tx], tx, ty, frame), (tx * TILE - cx, ty * TILE - cy))

    def draw_entities(self, img, t, frame, cam, ov):
        for e in self.d.get("entities", []):
            st, x, y, moving, face = state(e["keys"], t)
            if st.get("visible") is False:
                continue
            if e.get("ground") or st.get("ground"):
                y = self.ground(x)
            sx, sy = round(x - cam[0]), round(y - cam[1])
            if sx < -60 or sx > W + 60:
                continue
            if e.get("actor") == "stick":
                anim, pose = st.get("anim"), st.get("pose", "stand")
                if anim in ("walk", "run") and not moving:
                    anim, pose = None, "stand"  # 到站自动站直
                flip = face < 0 if e.get("auto_flip") and face else st.get("flip", False)
                k = st.get("scale", e.get("scale", 1))
                if k != 1:  # 火柴人放大：放大后再贴回
                    box = (sx - 20 * k, sy - 34 * k, sx + 20 * k, sy + 4 * k)
                    tmp = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), (0, 0, 0, 0))
                    draw_stick(tmp, tmp.width // 2, 34 * k - 1 + (34 * k if st.get("rot", 0) == 180 else 0),
                               pose, frame, st.get("color", "K"), flip, anim, st.get("rot", 0))
                    img.paste(tmp, (box[0], box[1]), tmp)
                else:
                    draw_stick(img, sx, sy, pose, frame, st.get("color", "K"), flip, anim, st.get("rot", 0))
                top = sy - 30 * k if st.get("rot", 0) != 180 else sy + 36 * k
            elif e.get("actor") == "clock":
                draw_clock(img, sx, sy, t, e.get("r", 7))
                top = sy - e.get("r", 7) - 4
            else:
                name = st.get("sprite", e.get("sprite"))
                im = sprite_img(name, int(t * SPRITES[VARIANTS.get(name, (name, {}))[0]]["fps"]))
                k = st.get("scale", e.get("scale", 1))
                if k != 1:
                    im = im.resize((im.width * k, im.height * k), Image.NEAREST)
                if face < 0 if e.get("auto_flip") and face else st.get("flip", False):
                    im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                bob = round(2 * math.sin(t * 2 * math.pi)) if st.get("anim", e.get("anim")) == "bob" else 0
                img.paste(im, (sx - im.width // 2, sy - im.height + bob), im)
                top = sy - im.height + bob
            label = st.get("label", e.get("label"))
            if label:
                ov.append(([sx, top - 8], [[label, e.get("label_color", "ink")]], 6.4, 2))

    def draw_fx(self, img, t, frame, cam, ov):
        d = ImageDraw.Draw(img)
        for f in self.d.get("fx", []):
            t0, t1 = f.get("t", [0, self.dur])
            if not (t0 <= t < t1):
                continue
            off = (0, 0) if f.get("space") == "screen" else cam
            kind, col = f["fx"], color(f.get("color", "gold"), PIXCOL)
            span = max(1e-6, t1 - t0)

            def pt(p):
                return (round(p[0] - off[0]), round(p[1] - off[1]))

            if kind == "arrow":
                p0, p1 = pt(f["from"]), pt(f["to"])
                u = min(1, (t - t0) / f.get("grow", 0.6))
                u = u * u * (3 - 2 * u)
                p = (lerp(p0[0], p1[0], u), lerp(p0[1], p1[1], u))
                d.line([p0, p], fill=col, width=2)
                heads = [(p1, math.atan2(p1[1] - p0[1], p1[0] - p0[0]))] if u >= 1 else []
                if u >= 1 and f.get("both"):
                    heads.append((p0, math.atan2(p0[1] - p1[1], p0[0] - p1[0])))
                for tip, ang in heads:
                    bx, by = tip[0] - 7 * math.cos(ang), tip[1] - 7 * math.sin(ang)
                    d.polygon([tip, (bx + 3.5 * math.sin(ang), by - 3.5 * math.cos(ang)),
                               (bx - 3.5 * math.sin(ang), by + 3.5 * math.cos(ang))], fill=col)
                if f.get("label") and u >= 1:
                    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
                    at = f.get("at") or [mx + (14 if p0[0] == p1[0] else 0), my + (-12 if p0[1] == p1[1] else 0)]
                    ov.append(([at[0] - off[0], at[1] - off[1]], [[f["label"], f.get("label_color", "gold")]], 7.5, 2))
            elif kind == "ring":
                xy = pt(f["xy"])
                u = (t - t0) / span
                r0, r1 = f.get("r", [4, 22])
                r = lerp(r0, r1, min(1, u * 2))
                if r > 1:
                    d.ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], outline=col, width=2)
            elif kind in ("burst", "twinkle"):
                xy = pt(f["xy"])
                if kind == "twinkle":
                    pts = [(xy, 0)]
                else:
                    n, dist = f.get("n", 6), f.get("dist", 22)
                    u = min(1, (t - t0) / (span * 0.6))
                    pts = [((xy[0] + dist * u * math.cos(2 * math.pi * i / n + 0.4),
                             xy[1] + dist * u * math.sin(2 * math.pi * i / n + 0.4)), u) for i in range(n)]
                for p, u in pts:
                    im = sprite_img("sparkle", frame + int(p[0]))
                    if kind == "burst" and u > 0.8:
                        im = sprite_img("sparkle", 1)
                    img.paste(im, (round(p[0]) - 2, round(p[1]) - 2), im)
            elif kind == "text":
                xy = pt(f["xy"])
                ov.append((xy, f["parts"], f.get("size", 7.5), f.get("box", 2)))

    def render(self, i, fps, s):
        t = i / fps
        if self.type == "card":
            img = Image.new("RGB", (W, H), PAPER)
        else:
            top, bot = self.bg(t)
            key = (top, bot)
            if key not in _sky:
                sky = Image.new("RGB", (W, H))
                sd = ImageDraw.Draw(sky)
                for yy in range(H):
                    sd.line([(0, yy), (W, yy)], fill=mix(top, bot, yy / (H - 1)))
                _sky[key] = sky
            img = _sky[key].copy()
        ov = []
        if self.type == "map":
            cam = self.camera(t)
            self.draw_tiles(img, cam, i)
            self.draw_entities(img, t, i, cam, ov)
            self.draw_fx(img, t, i, cam, ov)
        big = img.resize((W * s, H * s), Image.NEAREST)
        d = ImageDraw.Draw(big)
        for xy, parts, size, box in ov:  # 舞台里的标签先画，被标题栏 / 字幕压住是正常的
            draw_text(d, xy, parts, size, s, bold=True, box=box)
        if self.type == "card":
            draw_card(d, self.d, t, s)
        else:
            draw_title(d, self.scene, s)
            draw_captions(d, self.d, t, s)
        return big


_sky = {}


class Scene:
    def __init__(self, path):
        with open(path, encoding="utf-8") as fp:
            self.d = json.load(fp)
        self.path = path
        self.fps = self.d.get("fps", 12)
        self.shots = [Shot(self, x) for x in self.d["shots"]]

    def get(self, key, default=None):
        return self.d.get(key, default)

    def __getitem__(self, key):
        return self.d[key]

    def frames(self, s=2):
        out = []
        for shot in self.shots:
            out += [shot.render(i, self.fps, s) for i in range(int(round(shot.dur * self.fps)))]
        return out


def save_gif(frames, path, fps):
    h = frames[0].height
    sample = Image.new("RGB", (frames[0].width, h * 4))
    for i in range(4):
        sample.paste(frames[len(frames) * i // 4], (0, h * i))
    pal = sample.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    ps = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    ps[0].save(path, save_all=True, append_images=ps[1:], duration=round(1000 / fps), loop=0)


def save_sheet(frames, path, fps, n=8):
    """抽 n 帧拼成一张检查图（每帧左上角标秒数）。"""
    w, h = frames[0].size
    sheet = Image.new("RGB", (w * n, h), PAPER2)
    d = ImageDraw.Draw(sheet)
    for i in range(n):
        idx = int(len(frames) * i / n)
        sheet.paste(frames[idx], (i * w, 0))
        d.text((i * w + 6, 6), f"{idx / fps:.1f}s", font=font(9), fill="#ffffff", anchor="la",
               stroke_width=1, stroke_fill=INK)
    sheet.save(path)
