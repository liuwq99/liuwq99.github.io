shader_type canvas_item;
// 皮肤着色器：不做贴图，全部在着色器里算出皮肤的颜色。
// 输入的 VERTEX 是物体坐标（米制意义不大，这里当作"手的中指根部到指尖约为 1.0"的局部坐标）。

uniform vec2 uv_scale = vec2(1.0);            // 顶点色里已经带了位置信息，这里不额外缩放
uniform vec4 skin_base = vec4(0.937, 0.788, 0.667, 1.0);   // 皮肤底色
uniform vec4 skin_deep = vec4(0.780, 0.545, 0.435, 1.0);   // 阴影部位的深色
uniform vec4 skin_red = vec4(0.870, 0.560, 0.490, 1.0);    // 次表面散射带来的红润色
uniform vec4 knuckle_col = vec4(0.85, 0.63, 0.52, 1.0);    // 指节处更红一点
uniform vec4 rim_col = vec4(1.0, 0.92, 0.86, 1.0);         // 边缘光颜色
uniform vec4 line_col = vec4(0.52, 0.34, 0.28, 1.0);       // 掌纹/褶皱的颜色
uniform float light_angle = -0.6;                          // 主光源方向（弧度）
uniform float sss_strength = 0.55;                         // 次表面散射强度
uniform float time_offset = 0.0;

varying vec3 v_col;          // 顶点色：r=离边缘的距离(0边缘 1内部)，g=掌纹强度，b=指节强度
varying vec2 v_local;        // 局部坐标，用于掌纹的走向

void vertex() {
	v_col = COLOR.rgb;
	v_local = VERTEX;
}

void fragment() {
	vec2 p = v_local;
	float edge = v_col.r;          // 0 在轮廓边缘，1 在内部
	float crease = v_col.g;        // 掌纹/指缝褶皱强度
	float knuckle = v_col.b;       // 指节红润强度

	// 主光照：固定方向的方向光，用局部坐标的近似法线（这里简化为亮度随位置的梯度）
	vec2 L = vec2(cos(light_angle), sin(light_angle));
	float lambert = 0.5 + 0.5 * dot(normalize(vec2(p.x, p.y * 0.6) + vec2(0.0001)), L) * 0.35 + 0.15;

	// 基础色：底色与深色按"离边缘距离"混合，边缘处更深（转折面）
	vec3 col = mix(skin_deep.rgb, skin_base.rgb, smoothstep(0.0, 0.45, edge));
	// 次表面散射：阴影边缘透出红润色——皮肤的核心特征
	float sss = (1.0 - smoothstep(0.05, 0.5, edge)) * sss_strength;
	col = mix(col, skin_red.rgb, sss * 0.7);
	// 指节更红
	col = mix(col, knuckle_col.rgb, knuckle * 0.6);
	// 光照
	col *= 0.82 + 0.28 * lambert;
	// 边缘光：轮廓最外圈提亮，模拟逆光下皮肤边缘的透光
	float rim = smoothstep(0.16, 0.02, edge);
	col = mix(col, rim_col.rgb, rim * 0.5);
	// 掌纹与指缝：细的深色线，越靠近指尖越淡
	float line_alpha = crease * smoothstep(0.55, 0.15, length(p * vec2(1.0, 0.55)));
	col = mix(col, line_col.rgb, line_alpha * 0.5);
	// 微小的皮肤噪点，避免大色块的塑料感
	float n = fract(sin(dot(p * 57.0, vec2(12.9898, 78.233))) * 43758.5453);
	col *= 0.965 + 0.035 * n;

	COLOR = vec4(col, 1.0);
}
