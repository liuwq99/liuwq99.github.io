# -*- coding: utf-8 -*-
"""查看 Godot 导出的 AVI 文件：分辨率、帧率、视频帧数、音轨时长，并存出三帧画面。

  python inspect_avi.py project/out/test.avi

不依赖 ffmpeg，直接读取 AVI 文件的结构。
"""
import io
import os
import struct
import sys

from PIL import Image


def chunks(buf, start, end):
    """依次产出 (标签, 内容)。AVI 文件由一块一块的四字符标签加内容组成。"""
    p = start
    while p + 8 <= end:
        tag = buf[p:p + 4]
        size = struct.unpack("<I", buf[p + 4:p + 8])[0]
        yield tag, buf[p + 8:p + 8 + size]
        p += 8 + size + (size % 2)


def read(path):
    b = open(path, "rb").read()
    assert b[:4] == b"RIFF" and b[8:12] == b"AVI ", "不是 AVI 文件"
    info, video, audio = {"size": len(b)}, [], []
    for _, header in chunks(b, 12, len(b)):
        pass
    # 头部是一个 LIST。里面：avih 是整段视频的信息，每个 strl 是一条流的信息
    for tag, body in chunks(b, 12, len(b)):
        if tag == b"LIST" and body[:4] == b"hdrl":
            for t2, d in chunks(body, 4, len(body)):
                if t2 == b"avih":
                    info["width"], info["height"] = struct.unpack("<II", d[32:40])
                elif t2 == b"LIST" and d[:4] == b"strl":
                    stream = {}
                    for t3, d3 in chunks(d, 4, len(d)):
                        if t3 == b"strh":  # 流的头：类型在 0-4 字节，编码在 4-8 字节
                            # Godot 写出的文件里，rate 和 scale 两个字段的位置与通常的写法相反，
                            # 所以这里按 rate=每秒的块数、scale=每块的采样数来读。
                            typ = d3[:4]
                            rate, scale, length = struct.unpack("<III", d3[24:36])
                            stream = dict(kind={b"vids": "video", b"auds": "audio"}.get(typ, "?"),
                                          codec=d3[4:8].decode("ascii", "replace"), rate=rate, scale=scale, length=length)
                        elif t3 == b"strf":
                            if stream.get("kind") == "video":  # 位图信息头：宽、高在第 4-12 字节
                                stream["width"], stream["height"] = struct.unpack("<ii", d3[4:12])
                            else:  # 波形格式：声道数、采样率
                                stream["channels"], stream["sample_rate"] = struct.unpack("<HI", d3[2:8])
                    info.setdefault("streams", []).append(stream)
        elif tag == b"LIST" and body[:4] == b"movi":
            for t2, d in chunks(body, 4, len(body)):
                if t2.endswith(b"dc") or t2.endswith(b"db"):
                    video.append(d)
                elif t2.endswith(b"wb"):
                    audio.append(d)
    info["frames"], info["audio_bytes"] = len(video), sum(map(len, audio))
    return info, video


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join("project", "out", "test.avi")
    info, frames = read(path)
    streams = info.get("streams", [])
    print("文件：%.1f MB" % (info["size"] / 1e6))
    v = next((s for s in streams if s["kind"] == "video"), {})
    fps = v.get("rate", 0) / max(1, v.get("scale", 1))
    print("画面：%d × %d，编码 %s" % (v.get("width", 0), v.get("height", 0), v.get("codec")))
    print("视频：%d 帧，%.2f 帧/秒，共 %.2f 秒" % (info["frames"], fps, info["frames"] / max(fps, 1e-6)))
    a = next((s for s in streams if s["kind"] == "audio"), None)
    if a:
        ch, sample_rate = a.get("channels", 0), a.get("sample_rate", 0)
        bytes_per_second = ch * sample_rate * 2  # 16 位立体声
        print("音轨：%s，%d 声道，%d 采样率，按文件头 %.2f 秒，按实际数据 %.2f 秒"
              % (a["codec"], ch, sample_rate, a["length"] / max(a["rate"], 1),
                 info["audio_bytes"] / max(bytes_per_second, 1)))
    else:
        print("音轨：没有")
    d = os.path.join(os.path.dirname(path), "peek")
    os.makedirs(d, exist_ok=True)
    for i in sorted({0, info["frames"] // 2, info["frames"] - 1}):
        out = os.path.join(d, "avi_%02d.png" % i)
        Image.open(io.BytesIO(frames[i])).convert("RGB").resize((405, 720), Image.LANCZOS).save(out)
        print("已存出第 %d 帧：%s" % (i, out))


if __name__ == "__main__":
    main()
