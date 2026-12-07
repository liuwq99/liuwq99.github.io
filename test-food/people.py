# -*- coding: utf-8 -*-
"""像素小人：头 + 身子 + 腿拼装，12x22 像素。

- 方向 view："down" 正面（朝镜头走来）、"up" 背面（背对镜头）、"side" 侧面（朝右，朝左由渲染器翻转）
- 姿势 pose：stand 站 / walk 走 / pocket 手插兜
             lean 双手撑在栏杆上（背面）/ lean_smoke 一只手夹着烟举到嘴边（背面）
             lean_light 两只手拢到脸前点烟（背面）
- 夜里的颜色偏蓝，是渲染时用 over 临时换的，见 balcony_night.py。

要改你自己的形象，改最上面的 ME 那几行。运行 `python people.py` 会生成预览图 out/people.png。"""

import os
from PIL import Image

from assets import _rgba, shade

W = 12  # 小人宽 12 像素，站高 22 像素

# ---------- 人物表 ----------
ME = dict(hair="short", hair_color="K", skin="T", top="L", pants="n", shoes="K", glasses=True)

CAST = {
    "me": ME,  # 我：灰色卫衣
}

# ---------- 脸（头 10 行）----------
_TOP = ["...SSSSSS...", "..SSSSSSSS..", ".SSSSSSSSSS.", ".SSSSSSSSSS.", ".SSSSSSSSSS.", ".SSSSSSSSSS."]
FACE = {
    "down": {
        "open": _TOP + [".SSEESSEESS.", ".SSEESSEESS.", "..SSSmmSSS..", "...SSSSSS...", "....SSSS...."],
        "closed": _TOP + [".SSSSSSSSSS.", ".SKKSSSSKKS.", "..SSSmmSSS..", "...SSSSSS...", "....SSSS...."],
        "down": _TOP + [".SSSSSSSSSS.", ".SSEESSEESS.", "..SSSmmSSS..", "...SSSSSS...", "....SSSS...."],
    },
    "side": {  # 朝右
        "open": _TOP + [".SSSSSSSEES.", ".SSSSSSSEES.", "..SSSSSSmS..", "...SSSSSSS..", "....SSSS...."],
        "closed": _TOP + [".SSSSSSSSSS.", ".SSSSSSSKKS.", "..SSSSSSmS..", "...SSSSSSS..", "....SSSS...."],
        "down": _TOP + [".SSSSSSSSSS.", ".SSSSSSSEES.", "..SSSSSSmS..", "...SSSSSSS..", "....SSSS...."],
    },
    "up": {"open": _TOP + [".SSSSSSSSSS.", ".SSSSSSSSSS.", "..SSSSSSSS..", "...SSSSSS...", "....SSSS...."]},
}

# ---------- 头发（盖在脸上面，'.' 透明）----------
HAIR = {
    "short": {
        "down": ["...HHHHHH...", "..HHHHHHHH..", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HhHHHHHHhH.",
                 ".HH......HH."],
        "up": ["...HHHHHH...", "..HHHHHHHH..", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.",
               ".HHHHHHHHHH.", ".HhHHHHHHhH.", "..HHHHHHHH..", "...HHHHHH..."],
        "side": ["...HHHHHH...", "..HHHHHHHH..", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.",
                 ".HHHHH......", ".HHHHH......", "..HHHh......"],
    },
    "long": {
        "down": ["...HHHHHH...", "..HHHHHHHH..", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HhHHHHHHhH.",
                 ".HH......HH."] + ["HH........HH"] * 7 + [".h........h."],
        "up": ["...HHHHHH...", "..HHHHHHHH..", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.",
               ".HHHHHHHHHH.", ".HhHHHHHHhH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.",
               ".HHHHHHHHHH.", ".HHHHHHHHHH.", "..HHHHHHHH..", "...HHHHHH..."],
        "side": ["...HHHHHH...", "..HHHHHHHH..", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.",
                 ".HHHHH......", ".HHHHH......", ".HHHHHH.....", ".HHHHHH.....", ".HHHHHH.....",
                 ".HHHHHH.....", ".HHHHH......", "..HHHh......"],
    },
    "bun": {
        "down": [".....HH.....", "....HHHH....", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HhHHHHHHhH.",
                 ".HH......HH."],
        "up": [".....HH.....", "....HHHH....", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.",
               ".HHHHHHHHHH.", ".HhHHHHHHhH.", "..HHHHHHHH..", "...HHHHHH..."],
        "side": [".....HH.....", "....HHHH....", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.",
                 ".HHHHH......", ".HHHHH......", "..HHHh......"],
    },
    "messy": {
        "down": ["..H.HHHH.H..", "..HHHHHHHH..", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HhHHHHHHhH.",
                 ".HH......HH."],
        "up": ["..H.HHHH.H..", "..HHHHHHHH..", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.",
               ".HHHHHHHHHH.", ".HhHHHHHHhH.", "..HHHHHHHH..", "...HHHHHH..."],
        "side": ["..H.HHHH.H..", "..HHHHHHHH..", ".HHHHHHHHHH.", ".HHHHHHHHHH.", ".HHHHHHHHHH.",
                 ".HHHHH......", ".HHHHH......", "..HHHh......"],
    },
}

# ---------- 眼镜（E 处画眼睛）----------
GLASSES = {
    "down": [".SGGGGGGGGS.", ".SGEEGGEEGS.", ".SGGGGGGGGS."],   # 第 5-7 行
    "side": [".SSSSGGGGSS.", ".SSSSGEEGSS.", ".SSSSGGGGSS."],
}

# ---------- 身子 ----------
BODY = {
    "down": {
        "stand": ["..TTTTTTTT..", ".TTTTTTTTTT.", ".TTTTTTTTTT.", ".STTTTTTTTS.", ".STTTTTTTTS.",
                  "..TTTTTTTT..", "..TTTTTTTT.."],
        "arm": ["..TTTTTTTTS.", ".TTTTTTTTTT.", ".TTTTTTTTTT.", ".STTTTTTTTT.", ".STTTTTTTTT.",
                "..TTTTTTTT..", "..TTTTTTTT.."],
    },
    "up": {
        "stand": ["..TTTTTTTT..", ".TTTTTTTTTT.", ".TTTTTTTTTT.", ".STTTTTTTTS.", ".STTTTTTTTS.",
                  "..TTTTTTTT..", "..TTTTTTTT.."],
    },
    "side": {
        "stand": ["...TTTTTT...", "...TTTTTT...", "...TTTTTT...", "...TTTTTT...", "...TTTTTT...",
                  "...TTTTTT...", "...TTTTTT...", "...TTTTTTS..", "...TTTTTTS.."],
        "pocket": ["...TTTTTT..."] * 9,
    },
}

# 手臂（只有背面才有这几种姿势，盖在头和身子外面）：姿势 → (从第几行开始画, 字符画)
ARMS_BACK = {
    "lean": (8, ["..T......T..", ".ST......TS."]),                      # 双手撑在栏杆上
    "lean_smoke": (6, ["..........T.", ".........TT.", "..T.....TTT.", ".ST......TT."]),  # 右手夹烟举到嘴边
    "lean_light": (6, [".T........T.", "TT........TT", "..T......T..", "..T......T.."]),  # 拢着点烟，只看得到肘
}

# ---------- 腿 ----------
LEGS_FB = {
    "stand": ["..PPP..PPP..", "..PPP..PPP..", "..PPP..PPP..", "..BBB..BBB..", "..BBB..BBB.."],
    "a": ["..PPP..PPP..", "..PPP..PPP..", "..PPP..BBB..", "..BBB.......", "..BBB......."],
    "b": ["..PPP..PPP..", "..PPP..PPP..", "..BBB..PPP..", ".......BBB..", ".......BBB.."],
}
LEGS_S = {
    "stand": ["....PPPP....", "....BBBB....", "....BBBB...."],
    "a": ["...PPPPPP...", "..PPP..PPP..", ".BBB....BBB."],
}
HEIGHT = {"stand": 22, "walk": 22, "pocket": 22, "lean": 22, "lean_smoke": 22, "lean_light": 22}
WALK_POSES = ("walk", "pocket")

for _v in ("down", "side"):  # 字符画宽度自检
    for _k, _rows in FACE[_v].items():
        assert all(len(r) == W for r in _rows), ("FACE", _v, _k)
    assert all(len(r) == W for r in GLASSES[_v]), ("GLASSES", _v)
for _h, _views in HAIR.items():
    for _v, _rows in _views.items():
        assert all(len(r) == W for r in _rows), ("HAIR", _h, _v)
for _v, _b in BODY.items():
    for _k, _rows in _b.items():
        assert all(len(r) == W for r in _rows), ("BODY", _v, _k)
for _p, (_top, _rows) in ARMS_BACK.items():
    assert all(len(r) == W for r in _rows), ("ARMS_BACK", _p)


def _paint(img, rows, top, cmap):
    """把字符画涂到 img 上，超出画布的部分自动裁掉。"""
    px = img.load()
    for y, ln in enumerate(rows):
        if top + y >= img.height:
            break
        for x, ch in enumerate(ln):
            if ch != ".":
                px[x, top + y] = _rgba(cmap[ch])


_cache = {}


def person_img(who="me", view="down", pose="stand", frame=0, hair=None, eyes=None, over=None):
    """拼出一个小人，返回 RGBA 图。锚点：底边中点（脚底）。
    over 临时换颜色（发色、肤色、上衣……），值可以是调色板字母，也可以是 '#色值'。"""
    c = dict(CAST[who])
    c.update(over or {})
    hair = hair or c["hair"]
    eyes = eyes or "open"
    key = (who, view, pose, frame, hair, eyes, tuple(sorted((over or {}).items())))
    if key in _cache:
        return _cache[key]
    cmap = {"S": c["skin"], "E": "K", "m": "&", "H": c["hair_color"], "h": shade(c["hair_color"], 0.7),
            "T": c["top"], "P": c["pants"], "B": c["shoes"], "G": c.get("glasses_color", "n"), "K": "K"}
    h = HEIGHT[pose]
    img = Image.new("RGBA", (W, h), (0, 0, 0, 0))

    _paint(img, FACE["up"]["open"] if view == "up" else FACE[view][eyes], 0, cmap)
    _paint(img, HAIR[hair][view], 0, cmap)
    if c.get("glasses") and view != "up":
        _paint(img, [r.replace("E", "K") if eyes == "closed" else r for r in GLASSES[view]], 5, cmap)
    _paint(img, BODY[view].get(pose) or BODY[view]["stand"], 10, cmap)
    if view == "side":
        legs = LEGS_S["a"] if pose in WALK_POSES and frame % 2 == 0 else LEGS_S["stand"]
    else:
        legs = LEGS_FB[["a", "stand", "b", "stand"][frame % 4]] if pose in WALK_POSES else LEGS_FB["stand"]
    _paint(img, legs, h - len(legs), cmap)
    if pose in ARMS_BACK:
        _paint(img, ARMS_BACK[pose][1], ARMS_BACK[pose][0], cmap)
    _cache[key] = img
    return img


def preview(path="out/people.png", scale=8):
    """生成预览图：一行一种姿势，左边白天的颜色，右边夜里的颜色。运行 `python people.py` 即可。"""
    poses = [("down", "stand"), ("side", "stand"), ("up", "stand"), ("up", "lean"), ("up", "lean_smoke"), ("up", "lean_light")]
    night = dict(skin="#b39ac4", top="#3a4468", pants="#222a46", shoes="#0f1122", hair_color="#0a0b18")
    cw, ch = 16 * scale, 26 * scale
    img = Image.new("RGB", (cw * 2 + 40, ch * len(poses)), (20, 20, 30))
    for i, (view, pose) in enumerate(poses):
        for j, over in enumerate((None, night)):
            im = person_img("me", view, pose, 0, over=over)
            big = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
            img.paste(big, (40 + j * cw + (cw - big.width) // 2, (i + 1) * ch - 8 - big.height), big)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    img.save(path)
    return path


if __name__ == "__main__":
    print("已生成", preview())
