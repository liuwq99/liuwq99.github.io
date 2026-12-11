# three.js 手部测试

验证「three.js + 手写 shader」这条 2D/3D 动画路线：和 Godot 手搓相比是否更省力。
用一只程序生成的人手做握手/握拳动作（无任何外部模型和图片素材，three.js 一份本地库）。

## 怎么看

双击打开 `hand.html`（file:// 可直接运行，three.js 在 `lib/` 里）：

- 空格暂停，R 重播，拖动旋转，滚轮缩放。
- 网址加 `?t=2.5` 把画面摆到第 2.5 秒并暂停；`&wide=1` 用全景镜头。
- 抖音竖屏 1080×1920 已按逻辑尺寸设定，窗口自适应。

## 结论（2026-12-11）

**这条路比 Godot 手搓省力，验证通过。**同样的"手"，Godot 版停在"手指立起来、关节对位"（test-godot-hand，数小时），three.js 版一次成型到"完整手形 + 握拳动画 + 镜头"（约一小时）。原因：

1. **试错回路短**：改代码 → 刷新浏览器 → Chrome headless 截图（`--screenshot` + `?t=` 参数），一轮约 20 秒；Godot 每轮要跑一次完整导出。
2. **造型用几何库**：ExtrudeGeometry（手掌）、CylinderGeometry + 关节球（手指）是现成的，不用像 Godot 那样手工构造多边形顶点，也避开了"多边形自相交导致整块不渲染"的坑。
3. **调试可探测**：headless `--dump-dom` + 页面内探针能把每个网格的三角数和包围盒打印出来。

## 当前效果与差距

已达到：完整手形（掌 + 四指 + 拇指 + 手腕）、握拳/展开动画（四指错峰、拇指对掌）、镜头推近、边缘光 rim shader、呼吸浮动。

还不像真手的：

- 手指是均匀圆柱，关节球有锯齿状接缝；手掌是圆角盒子，没有掌面凹陷和指蹼。
- 皮肤质感平：噪点和指节红润太弱，没有次表面透光（MeshStandardMaterial 不支持，需要手写 shader 或换 MeshPhysicalMaterial 的 transmission/sheen 参数）。
- 握拳时手背没有指骨凸起；拇指位置偏低，虎口没有形状。

这些都是继续打磨美术的问题，路线本身不再有风险。

## 文件说明

| 文件 | 内容 |
|---|---|
| `hand.html` | 全部代码：场景、光、皮肤贴图（canvas 生成）、手的几何、动画、交互 |
| `lib/three.min.js` | three.js r160 全局版（file:// 可用；cdnjs.cloudflare.com 下载） |
| `shots/` | 截图存档（t=2.5 握拳、t=3.9 展开中） |

## 如果要出视频

three.js 没有内置视频导出。可行做法：`?t=` 逐帧参数 + headless `--screenshot` 批量截图 → 现有 `test-godot/../engine.py` 的 `save_avi` 拼帧（或剪映）。每帧约 1 秒（含浏览器启动），长视频需要改用 playwright/CDP 常驻浏览器。声音同步也要自己接 Web Audio。
