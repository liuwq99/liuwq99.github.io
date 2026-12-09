extends Node2D
## 手部特写：分段多边形的手 + 皮肤着色器，握拳与松开的镜头。
##
## 结构：手腕是根节点；手掌一块多边形；每根手指三段（近节/中节/末节），
## 每段挂在上一段的骨骼节点下，随骨骼旋转。关节处放圆形"皮肤盖片"盖住缝隙。
## 动画：松开 → 握拳 → 松开，手指逐段卷起；镜头缓慢推近。
## 皮肤质感全部在 skin.gdshader 里：边缘暗部、次表面红润、指节红、掌纹、噪点。

const SKIN_SHADER = preload("res://skin.gdshader")
const SEG_LENS := [0.44, 0.31, 0.25]   # 指骨三段的长度比例

# 四根手指的布局：x（横向位置）、总长、粗细。竖屏里手竖着放，指尖朝上。
const FINGERS := [
	{"name": "index", "x": -0.21, "total": 0.52, "thick": 0.115},
	{"name": "middle", "x": -0.07, "total": 0.58, "thick": 0.120},
	{"name": "ring", "x": 0.07, "total": 0.54, "thick": 0.115},
	{"name": "pinky", "x": 0.21, "total": 0.42, "thick": 0.100},
]

var _joints := {}          # 名字 -> 骨骼节点。动画改它们 rotation
var _wrist: Node2D


func _ready() -> void:
	_build_background()
	_wrist = Node2D.new()
	_wrist.position = Vector2(540, 1290)
	_wrist.scale = Vector2(760, 760)     # 局部坐标 1.0 ≈ 760 像素
	add_child(_wrist)
	_build_hand(_wrist)
	_build_camera()
	# --one-shot：只渲染第一帧就退出（调试几何用，配合 --write-movie 单帧输出）
	if "--one-shot" in OS.get_cmdline_user_args() or "--one-shot" in OS.get_cmdline_args():
		await get_tree().process_frame
		get_tree().quit()
		return

	_build_animation()   # 播完自动退出交给命令行 --quit-after（见 run.py）


# ---------- 背景 ----------

func _build_background() -> void:
	var bg := ColorRect.new()
	bg.color = Color(0.10, 0.085, 0.085)
	bg.size = Vector2(1080, 1920)
	add_child(bg)
	# 冷色侧光光晕，衬出手轮廓
	var g := Gradient.new()
	g.set_color(0, Color(0.52, 0.55, 0.62, 0.30))
	g.set_color(1, Color(0.52, 0.55, 0.62, 0.0))
	var gt := GradientTexture2D.new()
	gt.gradient = g
	gt.fill = GradientTexture2D.FILL_RADIAL
	gt.fill_from = Vector2(0.9, 0.1)
	gt.fill_to = Vector2(0.9, 0.9)
	gt.width = 1080
	gt.height = 1920
	var s := Sprite2D.new()
	s.texture = gt
	s.centered = false
	s.z_index = -9
	add_child(s)


# ---------- 手 ----------

func _mat() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SKIN_SHADER
	return m


## 一段指骨的多边形：以关节为原点，沿 -y（向上）延伸 length。
## 顶部略宽（关节处），底部收窄；末节是圆头。顶点色 r=内部度, g=褶皱, b=指节。
func _segment(length: float, w_top: float, w_bot: float, tip: bool) -> Polygon2D:
	var pts := PackedVector2Array()
	var n := 7 if tip else 4
	if tip:
		for i in n + 1:   # 圆头：从左缘弧到右缘
			var a := PI - PI * i / n
			pts.append(Vector2(cos(a) * w_bot * 0.92, -length - sin(a) * w_bot * 0.55))
	else:
		pts.append(Vector2(-w_top, 0))
		pts.append(Vector2(w_top, 0))
		pts.append(Vector2(w_bot, -length))
		pts.append(Vector2(-w_bot, -length))
	var mesh := Polygon2D.new()
	mesh.polygon = pts
	mesh.vertex_colors = PackedColorArray(_seg_attrs(pts, length, tip))
	mesh.material = _mat()
	return mesh


func _seg_attrs(pts: PackedVector2Array, length: float, tip: bool) -> Array:
	"""段内顶点属性：r=内部度（离侧面越远越大），g=关节褶皱（根部），b=0（指节另画）。
	边缘的内部度不要压到 0：相邻手指的边缘要靠互相重叠来消除黑缝。"""
	var attrs := []
	var half_span: float = max(0.01, length * 0.30)
	for p in pts:
		var inner: float = clamp(1.0 - abs(p.x) / half_span, 0.35, 1.0)
		var crease: float = exp(-pow((p.y + 0.02) / 0.045, 2.0))
		attrs.append(Color(inner, crease, 0.0))
	return attrs


## 关节盖片：一个椭圆，盖在关节缝上。offset 指定放在关节上方多远（默认盖在本段末端）。
func _joint_cap(r: float, offset := Vector2.ZERO) -> Polygon2D:
	var pts := PackedVector2Array()
	for i in 12:
		var a := TAU * i / 12.0
		pts.append(Vector2(cos(a) * r, sin(a) * r * 0.62))
	var mesh := Polygon2D.new()
	mesh.polygon = pts
	mesh.position = offset
	var attrs := []
	for p in pts:
		var inner: float = clamp(1.0 - p.length() / max(0.01, r), 0.35, 1.0)
		attrs.append(Color(inner, 0.55, 0.35))   # 盖片自带褶皱色和一点指节红
	mesh.vertex_colors = PackedColorArray(attrs)
	mesh.material = _mat()
	return mesh


func _build_hand(parent: Node2D) -> void:
	# 手掌：一块圆角多边形，指尖方向朝上（-y）
	var palm := Polygon2D.new()
	# 手掌轮廓：保证不自相交。左缘自下而上 → 顶部沿指根逐指右移 → 右缘自上而下 → 底部闭合。
	# （之前的写法在指根处来回走导致自相交，三角化失败，整块手掌不显示。）
	var all := PackedVector2Array()
	all.append(Vector2(-0.14, 1.10))            # 手腕左
	all.append(Vector2(-0.26, 0.92))
	all.append(Vector2(-0.30, 0.62))            # 掌左下
	all.append(Vector2(-0.305, 0.30))           # 掌左中
	all.append(Vector2(-0.295, 0.10))           # 掌左上（食指根左缘）
	for f in FINGERS:                           # 顶部：沿每个指根走一个浅 V
		var half: float = f["thick"] / 2.0 * 1.15
		all.append(Vector2(f["x"] - half, 0.10))
		all.append(Vector2(f["x"] - half * 0.6, 0.03))
		all.append(Vector2(f["x"] + half * 0.6, 0.03))
		all.append(Vector2(f["x"] + half, 0.10))
	all.append(Vector2(0.295, 0.22))            # 掌右上
	all.append(Vector2(0.30, 0.55))             # 掌右中
	all.append(Vector2(0.26, 0.80))             # 虎口
	all.append(Vector2(0.22, 0.92))
	all.append(Vector2(0.14, 1.10))             # 手腕右
	var attrs := []
	for p in all:
		var inner: float = clamp(1.0 - abs(p.x) / 0.34, 0.0, 1.0) * clamp(1.0 - abs(p.y - 0.55) / 0.55, 0.15, 1.0)
		var crease: float = 0.0
		for yy in [0.42, 0.60]:          # 两条掌横纹
			var band: float = exp(-pow((p.y - yy) / 0.045, 2.0))
			if p.x <= 0.26:              # 只在掌心及左侧范围内
				crease = max(crease, band)
		attrs.append(Color(0.15 + 0.85 * inner, crease, 0.0))
	palm.polygon = all
	palm.vertex_colors = PackedColorArray(attrs)
	palm.material = _mat()
	parent.add_child(palm)
	# 手腕下缘的圆弧盖片
	var wrist_cap := _joint_cap(0.16)
	wrist_cap.position = Vector2(0, 1.10)
	parent.add_child(wrist_cap)

	# 拇指：从虎口伸出，指向右上。旋转 -125° 后段体指向右上。
	# 拇指根部埋进手掌（position 在手掌轮廓内），第一段加长盖片压住接缝。
	var t_root := Node2D.new()
	t_root.position = Vector2(0.16, 0.62)
	parent.add_child(t_root)
	_joints["thumb_0"] = t_root
	var t_seg := _segment(0.36, 0.092, 0.086, false)
	t_seg.rotation = deg_to_rad(-115)      # 指向右上方
	t_root.add_child(t_seg)
	t_root.add_child(_joint_cap(0.085))   # 盖片跟着关节，画在段之上
	var t_mid := Node2D.new()
	t_mid.position = Vector2(0, -0.34)
	t_root.add_child(t_mid)
	_joints["thumb_1"] = t_mid
	var t_seg2 := _segment(0.26, 0.082, 0.062, true)
	t_mid.add_child(t_seg2)

	# 四根手指：三段，每段一个旋转关节。第一段关节放在手指的横向位置上（相对手掌根），
	# 后续段挂在上一段末端的正上方（局部 (0, -段长)），这样旋转时才能绕关节卷起。
	# 指根下移进手掌里（y=0.16），与手掌重叠，消除分界线。
	for f in FINGERS:
		var par: Node2D = parent
		var pos := Vector2(f["x"], 0.18)     # 指根埋进手掌上缘之下
		var lens := [f["total"] * SEG_LENS[0], f["total"] * SEG_LENS[1], f["total"] * SEG_LENS[2]]
		for i in 3:
			var joint := Node2D.new()
			joint.name = "%s_%d" % [f["name"], i]
			joint.position = pos
			par.add_child(joint)
			_joints[joint.name] = joint
			var tip := i == 2
			var w_top: float = f["thick"] / 2.0 * (1.0 if i == 0 else 0.88)
			var w_bot: float = f["thick"] / 2.0 * (0.88 if tip else 0.72)
			joint.add_child(_segment(lens[i], w_top, w_bot, tip))
			# 关节盖片放在本段的末端（覆盖下一节的根部接缝）
			joint.add_child(_joint_cap(w_top * 1.05, Vector2(0, -lens[i])))
			par = joint
			pos = Vector2(0, -lens[i])


# ---------- 镜头：缓慢推近 ----------

func _build_camera() -> void:
	var cam := Camera2D.new()
	cam.name = "Cam"
	add_child(cam)
	cam.make_current()
	cam.position = Vector2(540, 960)


# ---------- 动画：松开 → 握拳 → 松开 ----------

func _build_animation() -> void:
	var ap := AnimationPlayer.new()
	add_child(ap)
	var lib := AnimationLibrary.new()
	lib.add_animation("act", _make_anim())
	ap.add_animation_library("", lib)
	ap.play("act")


func _make_anim() -> Animation:
	var a := Animation.new()
	a.length = 4.0   # 与 run.py 的帧数（4 秒 × 24 帧）保持一致
	a.loop_mode = Animation.LOOP_NONE
	# 手指弯曲时间线：0.0-0.8s 松开；0.8-2.4s 卷成拳；2.4-2.7s 停住；2.7-4.0s 松开
	var keys := [
		[0.0, 0.0], [0.8, 0.0], [2.4, 1.0], [2.7, 1.0], [4.0, 0.0],
	]
	# 每根手指错开一点点时间，卷起更自然
	var phase := {"middle": 0.0, "index": 0.08, "ring": 0.16, "pinky": 0.24, "thumb": 0.12}
	var angles := {"middle": [86.0, 82.0, 48.0], "index": [80.0, 80.0, 46.0],
			"ring": [88.0, 84.0, 50.0], "pinky": [84.0, 84.0, 52.0]}
	var fingers := ["index", "middle", "ring", "pinky"]
	for fi in fingers.size():
		var fname: String = fingers[fi]
		var ph: float = phase[fname]
		for seg in 3:
			var track := a.add_track(Animation.TYPE_VALUE)
			a.track_set_path(track, "_joints/%s_%d:rotation" % [fname, seg])
			for k in keys:
				var t: float = k[0] + ph * (1.0 - k[1])
				var curl: float = k[1]
				a.track_insert_key(track, t, deg_to_rad(angles[fname][seg] * curl))
	# 拇指：握拳时横过来压在手指上
	var th: float = phase["thumb"]
	var tr := a.add_track(Animation.TYPE_VALUE)
	a.track_set_path(tr, "_joints/thumb_0:rotation")
	for k in keys:
		var t0: float = k[0] + th * (1.0 - k[1])
		a.track_insert_key(tr, t0, deg_to_rad(70.0 * k[1]))
	var tr2 := a.add_track(Animation.TYPE_VALUE)
	a.track_set_path(tr2, "_joints/thumb_1:rotation")
	for k in keys:
		var t1: float = k[0] + th * (1.0 - k[1])
		a.track_insert_key(tr2, t1, deg_to_rad(38.0 * k[1]))
	# 手腕：轻微的呼吸浮动 + 旋转
	var wr := a.add_track(Animation.TYPE_VALUE)
	a.track_set_path(wr, "_wrist:position:y")
	for k in [[0.0, 0.0], [1.2, -18.0], [2.4, 6.0], [4.0, 0.0]]:
		a.track_insert_key(wr, k[0], 1290.0 + k[1])
	var wrot := a.add_track(Animation.TYPE_VALUE)
	a.track_set_path(wrot, "_wrist:rotation")
	for k in [[0.0, 0.0], [2.0, 0.06], [4.0, -0.04]]:
		a.track_insert_key(wrot, k[0], k[1])
	# 镜头：从能看到整只手缓慢推近到指节特写（zoom 是 Vector2）
	var cz := a.add_track(Animation.TYPE_VALUE)
	a.track_set_path(cz, "Cam:zoom")
	for k in [[0.0, 1.15], [4.0, 1.55]]:
		a.track_insert_key(cz, k[0], Vector2(k[1], k[1]))
	var cy := a.add_track(Animation.TYPE_VALUE)
	a.track_set_path(cy, "Cam:position:y")
	for k in [[0.0, 1050.0], [4.0, 940.0]]:
		a.track_insert_key(cy, k[0], k[1])
	# 全部插值设为平滑
	for i in a.get_track_count():
		a.value_track_set_update_mode(i, Animation.UPDATE_CONTINUOUS)
		a.track_set_interpolation_type(i, Animation.INTERPOLATION_CUBIC)
	return a
