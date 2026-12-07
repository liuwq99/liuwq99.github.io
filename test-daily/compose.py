# -*- coding: utf-8 -*-
"""组装层：把一期的情节片段展开成镜头，交给渲染器；顺便校验路线、生成旁白稿。

一期脚本（episodes/日期.json）：
  {"date": "12月5日 周五", "weather": "晴", "pace": 1.0,
   "beats": [{"beat": "wake_up", "vars": {"clock": "07:00"}, "line": "可选：这一段的旁白"}]}

- beat  片段名，见 beats.py；vars 覆盖片段的默认变量；line 不写就用片段自带的建议旁白
- pace  走路和等待的倍速，1.3 就是快三成，整期更紧凑"""

import engine
import sets as sets_mod
from sets import SETS


def entity(d, overrides=()):
    """场景里的固定道具 / 人 → 渲染器认的实体。overrides 按 id 临时替换。"""
    d = dict(d)
    oid = d.pop("id", None)
    if oid and oid in overrides:
        d.update(overrides[oid])
    x, y = d.pop("x"), d.pop("y")
    first = {"t": 0, "x": x, "y": y}
    if d.pop("actor", None) == "person":
        e = {"actor": "person", "who": d.pop("who", "me")}
        for k in ("pose", "view", "hair", "eyes", "over", "flip"):
            if k in d:
                first[k] = d.pop(k)
    else:
        e = {"sprite": d.pop("sprite")}
        if "params" in d:
            first["params"] = d.pop("params")
        if "flip" in d:
            first["flip"] = d.pop("flip")
    e["keys"] = [first]
    e.update(d)  # ys / z / frame / id / visible 之类直接放在实体上
    return e


def build_shot(spec):
    """一个镜头：引用场景名，再加上这个镜头自己的人物、特效、灯光。"""
    s = SETS[spec["set"]]
    over = spec.get("props", {})
    ents = [entity(p, over) for p in s["props"]] + [dict(e) for e in spec.get("entities", [])]
    named = spec.get("lights", [])
    lights = [dict(v) for v in s["lights"].values()] if named == "all" else \
        [dict(s["lights"][n]) if isinstance(n, str) else dict(n) for n in named]
    shot = dict(dur=spec.get("dur", 3), map=s["map"], bg=spec.get("bg", s["bg"]), walk=s["walk"],
                entities=ents, fx=spec.get("fx", []), lights=lights, dark=spec.get("dark", 0))
    for k in ("camera", "tint", "fade_in", "fade_out", "date", "captions"):
        if k in spec:
            shot[k] = spec[k]
    return shot


def make_scene(data):
    """整期（或单独几个镜头）→ engine.Scene。会检查每个人的走路路线。"""
    specs, shots = [], []
    for spec in data["shots"]:
        if "set" in spec:
            specs.append(spec["set"])
            shots.append(build_shot(spec))
        else:
            specs.append(None)
            shots.append(dict(spec))
    scene = engine.Scene(dict(data, shots=shots))
    for shot, name in zip(scene.shots, specs):
        if not name:
            continue
        solids = SETS[name]["solids"]
        for e in shot.d.get("entities", []):
            if e.get("actor") == "person" and sum(1 for k in e["keys"] if "x" in k) > 1 and not e.get("nocheck"):
                shot.check_path(e["keys"], solids)
    return scene


def episode(data):
    """一期脚本 → (场景, 旁白稿)。旁白稿是 [(起始秒, 时长, 片段名, 建议旁白), ...]。"""
    import beats
    pace = data.get("pace", 1.0)
    beats.set_pace(pace)
    shots, script, t = [], [], 0.0
    for b in data["beats"]:
        fn = beats.get(b["beat"])
        v = {**fn.defaults, **b.get("vars", {})}
        res = fn(v, data)
        lines = res.get("lines") or [res.get("line", "")]
        for k, spec in enumerate(res["shots"]):
            shots.append(spec)
            dur = spec.get("dur", 3)
            # 每个镜头一句：多镜头片段用 lines；单镜头片段用 line（当期脚本里的 line 可以盖掉它）
            line = b.get("line", lines[0]) if k == 0 else (lines[k] if k < len(lines) else "")
            script.append((t, dur, b["beat"], line))
            t += dur
    return make_scene(dict(data, shots=shots)), script


def write_script(script, data, path_txt, path_srt=None):
    """旁白稿：给人看的 txt（带时间点），和可以导入剪辑软件的 srt。"""
    def ts(sec, ms=False):
        m = int(sec // 60)
        return f"{m:02d}:{sec - m * 60:05.2f}" if ms else f"{m:02d}:{int(sec - m * 60):02d}"

    out = [f"{data.get('date', '')}　{data.get('weather', '')}".strip(), "",
           "时间点          片段          建议旁白（可改）", "-" * 60]
    for t0, dur, name, line in script:
        out.append(f"{ts(t0, True)} - {ts(t0 + dur, True):>5}  {name:<14}  {line}")
    with open(path_txt, "w", encoding="utf-8") as fp:
        fp.write("\n".join(out) + "\n")
    if path_srt:
        def stamp(sec):
            ms = int(round(sec * 1000))
            return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
        with open(path_srt, "w", encoding="utf-8") as fp:
            n = 0
            for t0, dur, name, line in script:
                if not line.strip():
                    continue
                n += 1
                fp.write(f"{n}\n{stamp(t0)} --> {stamp(t0 + dur)}\n{line}\n\n")


def catalog():
    """列出所有可用的片段、场景、人物、姿势、道具。`python build.py --catalog`"""
    import beats
    import people
    import assets
    out = ["== 片段（beats）=="]
    for name, fn in sorted(beats.BEATS.items()):
        out.append(f"{name:<14} {(fn.__doc__ or '').strip().splitlines()[0]}")
        if fn.defaults:
            out.append(f"{'':<14} 变量：{fn.defaults}")
    out.append("\n== 场景（sets）==")
    for name, s in SETS.items():
        out.append(f"{name:<11} 锚点：{ {k: v for k, v in s['anchors'].items()} }")
    out.append(f"\n== 人物（people.CAST）==\n{', '.join(people.CAST)}")
    out.append(f"\n== 姿势 ==\n{', '.join(people.HEIGHT)}")
    out.append(f"\n== 道具 ==\n{', '.join(assets.names())}")
    return "\n".join(out)
