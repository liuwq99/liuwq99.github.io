extends Node2D
## Godot 导出测试。场景全部用代码搭建，动 4 秒后自动退出。
## 1) 背景用一张仓库里已有的图片；2) 另一张图片会移动和旋转；
## 3) 两个多边形组成一条带关节的纸偶手臂；4) 一行文字。

const SECONDS := 4.0

var _t := 0.0
var _cup: Sprite2D
var _shoulder: Node2D
var _elbow: Node2D


func _ready() -> void:
	# 背景：像素插图。放大之后要保持像素清晰，不要被模糊。
	var bg := Sprite2D.new()
	bg.texture = load("res://assets/bg_tea_garden.png")
	bg.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	bg.centered = false
	var k := 1080.0 / bg.texture.get_width()
	bg.scale = Vector2(k, k)
	add_child(bg)

	# 会动的图片
	_cup = Sprite2D.new()
	_cup.texture = load("res://assets/sprite_bubble_tea.png")
	_cup.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_cup.position = Vector2(540, 1500)
	add_child(_cup)

	# 关节纸偶：肩关节下面挂上臂；肘关节挂在上臂末端，下面挂前臂
	_shoulder = Node2D.new()
	_shoulder.position = Vector2(540, 900)
	add_child(_shoulder)
	_shoulder.add_child(_limb(220, 60, Color("e63946")))
	_elbow = Node2D.new()
	_elbow.position = Vector2(0, 220)
	_shoulder.add_child(_elbow)
	_elbow.add_child(_limb(200, 50, Color("fbd7a1")))

	# 文字
	var label := Label.new()
	label.text = "Godot 导出测试 4 秒"
	label.position = Vector2(60, 120)
	label.add_theme_font_size_override("font_size", 64)
	add_child(label)


## 一根四肢：以关节为原点，向下延伸 length 像素的长方形。
func _limb(length: float, width: float, color: Color) -> Polygon2D:
	var p := Polygon2D.new()
	var h := width / 2.0
	p.polygon = PackedVector2Array([Vector2(-h, 0), Vector2(h, 0), Vector2(h, length), Vector2(-h, length)])
	p.color = color
	return p


func _process(delta: float) -> void:
	_t += delta
	_cup.position.y = 1500.0 - 220.0 * _t
	_cup.rotation = 0.4 * sin(_t * 2.0)
	_shoulder.rotation = 0.6 * sin(_t * 3.0)
	_elbow.rotation = 0.8 + 0.5 * sin(_t * 4.0)
	if _t >= SECONDS:
		get_tree().quit()
