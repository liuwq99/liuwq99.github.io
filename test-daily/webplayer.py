# -*- coding: utf-8 -*-
"""预览页：把一期的每一帧存成图片，生成能用浏览器逐帧查看的 out/index.html。

页面带播放 / 暂停、可拖拽的进度条、逐帧步进、变速、放大，样式和交互都写在 viewer.html 里。
想改预览页的样子就改 viewer.html，不用动这个文件。"""

import json
import os
import re

DATA = "data.js"  # 每一期一份：帧数、每个镜头的起止和旁白


def episode_id(name):
    """当期名字当目录名，只把文件名里不许用的字符换成下划线。"""
    return re.sub(r'[\\/:*?"<>|\s]+', "_", name)


def write_episode(name, pics, fps, bounds, meta, out_dir):
    """pics 是 2 倍图的列表；bounds 是 [(起始帧, 帧数, 片段名, 旁白)]；meta 是当期脚本里的日期、天气。"""
    eid = episode_id(name)
    d = os.path.join(out_dir, "web", eid)
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):  # 先清掉上一版的帧，改短了才不会留下多余的
        if f.endswith(".png"):
            os.remove(os.path.join(d, f))
    for i, fr in enumerate(pics):
        fr.convert("RGB").save(os.path.join(d, f"{i:04d}.png"), compress_level=6)
    w, h = pics[0].size
    data = dict(name=name, label=name, dir="web/" + eid, fps=fps, w=w, h=h, frames=len(pics),
                date=meta.get("date", ""), weather=meta.get("weather", ""),
                shots=[dict(t=round(s / fps, 4), dur=round(n / fps, 4), beat=beat, line=line or "")
                       for s, n, beat, line in bounds])
    with open(os.path.join(d, DATA), "w", encoding="utf-8") as fp:
        fp.write("window.EPISODES = window.EPISODES || [];\nwindow.EPISODES.push("
                 + json.dumps(data, ensure_ascii=False) + ");\n")
    return eid


def write_index(template, out_dir):
    """把所有已经生成过帧的期都列进 out/index.html。单独渲染某一期时，其他期也还在。"""
    with open(template, encoding="utf-8") as fp:
        html = fp.read()
    assert "<!--EPISODES-->" in html, f"{template} 里缺少 <!--EPISODES--> 这个占位标记"
    web = os.path.join(out_dir, "web")
    tags = ""
    if os.path.isdir(web):
        for eid in sorted(os.listdir(web)):
            if os.path.isfile(os.path.join(web, eid, DATA)):
                tags += f'<script charset="utf-8" src="web/{eid}/{DATA}"></script>\n'
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as fp:
        fp.write(html.replace("<!--EPISODES-->", tags))
    return out_dir
