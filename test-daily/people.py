# -*- coding: utf-8 -*-
"""像素小人：头 + 身子 + 腿拼装，12x22 像素。

- 方向 view："down" 正面（朝镜头走来）、"up" 背面（背对镜头）、"side" 侧面（朝右，朝左由渲染器翻转）
- 姿势 pose：stand 站 / walk 走 / pocket 手插兜 / pack 背双肩包 / sit_front 坐（正面）
             sit_phone 坐着刷手机 / sit_back 坐（背面，工位用）/ type 打字 / brush 刷牙
             stretch 伸懒腰 / eat 吃饭 / yawn 打哈欠 / sleep 睡觉（只露头）/ lie_phone 躺着举手机
- 人物 CAST：换发型、发色、上衣、裤子、眼镜就是另一个人。

要改你自己的形象，改最上面的 ME 那几行。运行 `python people.py` 会生成一张预览图 out/people.png。"""

import os
from PIL import Image

from assets import _rgba, shade

W = 12  # 小人宽 12 像素，站高 22 像素

# ---------- 人物表 ----------
ME = dict(hair="short", hair_color="K", skin="T", top="L", pants="n", shoes="K", glasses=True)

CAST = {
    "me": ME,                                              # 我：上班装
    "me_home": dict(ME, top="7"),                          # 我：家居服
    "me_coat": dict(ME, top="N"),                          # 我：外套
    "c1": dict(hair="long", hair_color="n", skin="T", top="R", pants="9", shoes="K", glasses=False),
    "c2": dict(hair="short", hair_color="K", skin="T", top="G", pants="7", shoes="n", glasses=True),
    "c3": dict(hair="bun", hair_color="K", skin="T", top="b", pants="K", shoes="r", glasses=False),
    "auntie": dict(hair="bun", hair_color="K", skin="T", top="a", pants="9", shoes="K", glasses=False, apron="b"),
    "p1": dict(hair="long", hair_color="K", skin="T", top="V", pants="n", shoes="K", glasses=False),
    "p2": dict(hair="short", hair_color="K", skin="T", top="O", pants="7", shoes="W", glasses=False),
    "p3": dict(hair="bun", hair_color="n", skin="T", top="1", pants="9", shoes="r", glasses=False),
    "p4": dict(hair="short", hair_color="n", skin="T", top="b", pants="K", shoes="n", glasses=True),
    "jogger": dict(hair="short", hair_color="K", skin="T", top="<", pants="K", shoes="W", glasses=False),
    "dancer": dict(hair="bun", hair_color="K", skin="T", top="4", pants="7", shoes="r", glasses=False),
}

# ---------- 脸（头 10 行）----------
_TOP = ["...SSSSSS...", "..SSSSSSSS..", ".SSSSSSSSSS.", ".SSSSSSSSSS.", ".SSSSSSSSSS.", ".SSSSSSSSSS."]
FACE = {
    "down": {
        "open": _TOP + [".SSEESSEESS.", ".SSEESSEESS.", "..SSSmmSSS..", "...SSSSSS...", "....SSSS...."],
        "closed": _TOP + [".SSSSSSSSSS.", ".SKKSSSSKKS.", "..SSSmmSSS..", "...SSSSSS...", "....SSSS...."],
        "down": _TOP + [".SSSSSSSSSS.", ".SSEESSEESS.", "..SSSmmSSS..", "...SSSSSS...", "....SSSS...."],
        "yawn": _TOP + [".SKKSSSSKKS.", ".SSSSSSSSSS.", "..SSSKKSSS..", "...SSSSSS...", "....SSSS...."],
    },
    "side": {  # 朝右
        "open": _TOP + [".SSSSSSSEES.", ".SSSSSSSEES.", "..SSSSSSmS..", "...SSSSSSS..", "....SSSS...."],
        "closed": _TOP + [".SSSSSSSSSS.", ".SSSSSSSKKS.", "..SSSSSSmS..", "...SSSSSSS..", "....SSSS...."],
        "down": _TOP + [".SSSSSSSSSS.", ".SSSSSSSEES.", "..SSSSSSmS..", "...SSSSSSS..", "....SSSS...."],
        "yawn": _TOP + [".SSSSSSSKKS.", ".SSSSSSSSSS.", "..SSSSSKKS..", "...SSSSSSS..", "....SSSS...."],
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
    "messy": {  # 起床后的乱头发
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
        "phone": ["..TTTTTTTT..", ".TTTTTTTTTT.", ".TTSSzzSSTT.", ".TTSSbbSSTT.", "..TTTTTTTT..",
                  "..TTTTTTTT..", "..TTTTTTTT.."],
        "arm": ["..TTTTTTTTS.", ".TTTTTTTTTT.", ".TTTTTTTTTT.", ".STTTTTTTTT.", ".STTTTTTTTT.",
                "..TTTTTTTT..", "..TTTTTTTT.."],
    },
    "up": {
        "stand": ["..TTTTTTTT..", ".TTTTTTTTTT.", ".TTTTTTTTTT.", ".STTTTTTTTS.", ".STTTTTTTTS.",
                  "..TTTTTTTT..", "..TTTTTTTT.."],
        "pack": ["..TTTTTTTT..", ".TTXXXXXXTT.", ".TTXXXXXXTT.", ".STXXXXXXTS.", ".STXXXXXXTS.",
                 "..TTTTTTTT..", "..TTTTTTTT.."],
    },
    "side": {
        "stand": ["...TTTTTT...", "...TTTTTT...", "...TTTTTT...", "...TTTTTT...", "...TTTTTT...",
                  "...TTTTTT...", "...TTTTTT...", "...TTTTTTS..", "...TTTTTTS.."],
        "pocket": ["...TTTTTT..."] * 9,
        "pack": ["...TTTTTT...", "..XXTTTTT...", "..XXTTTTTT..", "..XXTTTTTT..", "..XXTTTTTT..",
                 "..XXTTTTTT..", "..XXTTTTTT..", "..XXTTTTTTS.", "..XXTTTTTTS."],
    },
}
BODY["down"]["pack"] = ["..TTTTTTTT..", ".TTXTTTTXTT.", ".TTXTTTTXTT.", ".STXTTTTXTS.", ".STXTTTTXTS.",
                        "..TTTTTTTT..", "..TTTTTTTT.."]  # 正面只看得见两根背带

# 手臂（盖在身子/头外面，从第 3 行或第 5 行开始）
ARMS_UP = [".S........S.", ".T........T.", ".T........T.", ".T........T.", ".T........T.", ".T........T.", ".T........T."]
ARMS_BRUSH = [   # 从第 8 行开始画：第 0 帧手举到脸旁，第 1 帧手放下
    ["SS........SS", ".SS......SS.", ".T........T.", "T..........T"],
    ["............", "............", "............", ".T........T.", "T..........T", "T..........T", "SS........SS"],
]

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

HEIGHT = {"stand": 22, "walk": 22, "pocket": 22, "pack": 22, "brush": 22, "stretch": 22, "yawn": 22,
          "sit_front": 20, "eat": 20, "sit_phone": 20, "sit_back": 15, "type": 15, "sleep": 10, "lie_phone": 10}
WALK_POSES = ("walk", "pocket", "pack")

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
    """拼出一个小人，返回 RGBA 图。锚点：底边中点（脚底；只露头的姿势是头的底边）。"""
    c = dict(CAST[who])
    c.update(over or {})
    hair = hair or c["hair"]
    eyes = eyes or {"sleep": "closed", "sit_phone": "down", "stretch": "closed", "yawn": "closed"}.get(pose, "open")
    key = (who, view, pose, frame, hair, eyes, tuple(sorted((over or {}).items())))
    if key in _cache:
        return _cache[key]
    cmap = {"S": c["skin"], "E": "K", "m": "&", "H": c["hair_color"], "h": shade(c["hair_color"], 0.7),
            "T": c["top"], "P": c["pants"], "B": c["shoes"], "G": c.get("glasses_color", "n"),
            "z": "z", "b": "b", "K": "K", "X": c.get("pack", "R")}
    h = HEIGHT[pose]
    img = Image.new("RGBA", (W, h), (0, 0, 0, 0))

    # 头
    head_top = 1 if pose == "type" and frame % 4 in (1, 2) else 0   # 打字时头会轻轻点
    face = FACE["up"]["open"] if view == "up" else FACE[view]["yawn" if pose == "yawn" else eyes]
    _paint(img, face, head_top, cmap)
    _paint(img, HAIR[hair][view], head_top, cmap)
    if c.get("glasses") and view != "up":
        g = [r.replace("E", "K") if eyes == "closed" else r for r in GLASSES[view]]
        _paint(img, g, 5 + head_top, cmap)
    if pose in ("sleep", "lie_phone"):
        _cache[key] = img
        return img

    # 身子
    sitting = pose in ("sit_front", "eat", "sit_phone", "sit_back", "type")
    if pose in ("sit_front", "eat"):
        body = BODY["down"]["arm" if pose == "eat" else "stand"][:5]
    elif pose == "sit_phone":
        body = BODY["down"]["phone"][:5]
    elif pose in ("sit_back", "type"):
        body = BODY["up"]["stand"][:5]
    elif pose == "pack":
        body = BODY[view].get("pack") or BODY[view]["stand"]
    elif pose == "pocket":
        body = BODY[view].get("pocket") or BODY[view]["stand"]
    else:
        body = BODY[view]["stand"]
    _paint(img, body, 10 + head_top, cmap)
    if c.get("apron") and view == "down":  # 围裙：胸口到衣摆
        px = img.load()
        for y in range(11 + head_top, min(15 + head_top, h)):
            for x in range(3, 9):
                px[x, y] = _rgba(c["apron"])
        if 10 + head_top < h:
            px[5, 10 + head_top] = px[6, 10 + head_top] = _rgba(c["apron"])

    # 腿
    if pose not in ("sit_back", "type"):
        if view == "side":
            legs = LEGS_S["a"] if pose in WALK_POSES and frame % 2 == 0 else LEGS_S["stand"]
        else:
            legs = LEGS_FB[["a", "stand", "b", "stand"][frame % 4]] if pose in WALK_POSES else LEGS_FB["stand"]
        _paint(img, legs, h - len(legs), cmap)

    # 手臂
    if pose == "stretch":
        _paint(img, ARMS_UP, 3 + head_top, cmap)
    elif pose == "brush":
        _paint(img, ARMS_BRUSH[frame % 2], 8, cmap)
    _cache[key] = img
    return img


def preview(path="out/people.png", scale=6):
    """生成预览图：每个姿势一行，列出几个人物的各方向。运行 `python people.py` 即可。"""
    people = [("me", "down"), ("me", "side"), ("me", "up"), ("me_home", "down"), ("c1", "down"), ("auntie", "down")]
    poses = [("stand", 0), ("walk", 0), ("walk", 2), ("pocket", 0), ("pack", 0), ("brush", 0), ("stretch", 0),
             ("sit_front", 0), ("sit_phone", 0), ("sit_back", 0), ("type", 1), ("eat", 0), ("yawn", 0), ("sleep", 0)]
    cw, ch = 16 * scale, 26 * scale
    img = Image.new("RGB", (cw * len(people) + 40, ch * len(poses)), (244, 236, 216))
    for r, (pose, fr) in enumerate(poses):
        for cidx, (who, view) in enumerate(people):
            im = person_img(who, view, pose, fr, hair="messy" if pose == "yawn" else None)
            big = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
            img.paste(big, (40 + cidx * cw + (cw - big.width) // 2, (r + 1) * ch - 8 - big.height), big)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    img.save(path)
    return path


if __name__ == "__main__":
    print("已生成", preview())
