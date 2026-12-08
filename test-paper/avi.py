# -*- coding: utf-8 -*-
"""成片导出：save_avi 从 test-food/engine.py 原样复制（本项目不用像素引擎，只要这一个函数）。"""

from PIL import Image
import os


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
