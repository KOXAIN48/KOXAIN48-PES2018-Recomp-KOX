#!/usr/bin/env python3
"""Patch PES2018 Vulkan renderer for independent internal X/Y dimensions."""
from pathlib import Path
ROOT = Path.cwd()

def read(path):
    p = ROOT / path
    if not p.exists(): raise SystemExit(f"Missing upstream source: {path}")
    return p, p.read_text(encoding="utf-8")

def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1: raise SystemExit(f"{label}: expected one anchor, found {count}")
    return text.replace(old, new, 1)

p, s = read("runtime/gpu/vulkan/renderer_state.h")
s = replace_once(s, "        uint32_t scale = 1;\n        // PES17_SCENE_SCALE",
    "        uint32_t scale = 1; // legacy compatibility flag; actual rendering uses scaleX/scaleY\n"
    "        float scaleX = 1.0f, scaleY = 1.0f;\n"
    "        // PES17_SCENE_SCALE", "renderer state scale fields")
old_helpers = """    inline int32_t HostCoord(int32_t guest, float scale = 1.0f)
    {
        return scale == 1.0f ? guest * int32_t(g.scale)
                             : int32_t(std::lround(double(guest) * scale)) * int32_t(g.scale);
    }
    inline uint32_t HostOf(uint32_t guest, float scale = 1.0f)
    {
        return std::max(1u, uint32_t(HostCoord(int32_t(guest), scale)));
    }
    inline VkOffset2D Scaled(VkOffset2D at, float scale = 1.0f)
    {
        return { HostCoord(at.x, scale), HostCoord(at.y, scale) };
    }
    inline VkExtent2D Scaled(VkExtent2D size, float scale = 1.0f)
    {
        return { uint32_t(HostCoord(int32_t(size.width), scale)), uint32_t(HostCoord(int32_t(size.height), scale)) };
    }
    inline VkOffset3D Scaled(int32_t x, int32_t y, int32_t z, float scale = 1.0f)
    {
        return { HostCoord(x, scale), HostCoord(y, scale), z };
    }"""
new_helpers = """    inline int32_t HostCoordX(int32_t guest, float scale = 1.0f)
    {
        return int32_t(std::lround(double(guest) * double(g.scaleX) * double(scale)));
    }
    inline int32_t HostCoordY(int32_t guest, float scale = 1.0f)
    {
        return int32_t(std::lround(double(guest) * double(g.scaleY) * double(scale)));
    }
    inline uint32_t HostWidth(uint32_t guest, float scale = 1.0f)
    {
        return std::max(1u, uint32_t(std::max(0, HostCoordX(int32_t(guest), scale))));
    }
    inline uint32_t HostHeight(uint32_t guest, float scale = 1.0f)
    {
        return std::max(1u, uint32_t(std::max(0, HostCoordY(int32_t(guest), scale))));
    }
    inline int32_t HostCoord(int32_t guest, float scale = 1.0f) { return HostCoordX(guest, scale); }
    inline uint32_t HostOf(uint32_t guest, float scale = 1.0f) { return HostWidth(guest, scale); }
    inline VkOffset2D Scaled(VkOffset2D at, float scale = 1.0f)
    {
        return { HostCoordX(at.x, scale), HostCoordY(at.y, scale) };
    }
    inline VkExtent2D Scaled(VkExtent2D size, float scale = 1.0f)
    {
        return { HostWidth(size.width, scale), HostHeight(size.height, scale) };
    }
    inline VkOffset3D Scaled(int32_t x, int32_t y, int32_t z, float scale = 1.0f)
    {
        return { HostCoordX(x, scale), HostCoordY(y, scale), z };
    }"""
s = replace_once(s, old_helpers, new_helpers, "anisotropic coordinate helpers")
s = replace_once(s, "float scaledFactors[2]{}; // 1/(copy scale), 1/(target scale)", "float scaledFactors[4]{}; // copy X/Y, target X/Y reciprocal scales", "anisotropic shader push state")
p.write_text(s, encoding="utf-8")

p, s = read("runtime/gpu/vulkan/renderer.cpp")
s = replace_once(s, "    g.scale = 1;\n    g.depthFormat = VK_FORMAT_UNDEFINED;", "    g.scale = 1;\n    g.scaleX = 1.0f;\n    g.scaleY = 1.0f;\n    g.depthFormat = VK_FORMAT_UNDEFINED;", "renderer scale reset")
start = s.find("    // PES17_SCALE=2 or 3 draws everything")
end = s.find("        // PES17_BALL_SCALE:", start)
if start < 0 or end < 0: raise SystemExit("renderer.cpp internal scale block anchors not found")
new_block = """    // Internal render dimensions are independent on X and Y.
    {
        const uint32_t legacy = uint32_t(std::clamp<uint64_t>(env::Number("PES17_SCALE", 1), 1, 3));
        const uint32_t askedWidth = uint32_t(std::clamp<uint64_t>(env::Number("PES17_RENDER_WIDTH", 1280u * legacy), 320, 8192));
        const uint32_t askedHeight = uint32_t(std::clamp<uint64_t>(env::Number("PES17_RENDER_HEIGHT", 720u * legacy), 180, 8192));
        const double maxScaleX = std::max(1.0, double(properties.limits.maxImageDimension2D) / 1280.0);
        const double maxScaleY = std::max(1.0, double(properties.limits.maxImageDimension2D) / 720.0);
        g.scale = 1;
        g.scaleX = float(std::min(double(askedWidth) / 1280.0, maxScaleX));
        g.scaleY = float(std::min(double(askedHeight) / 720.0, maxScaleY));
        g.presentWidth = uint32_t(std::lround(1280.0 * g.scaleX));
        g.presentHeight = uint32_t(std::lround(720.0 * g.scaleY));
        if (g.presentWidth != askedWidth || g.presentHeight != askedHeight)
            LOGW("renderer: requested internal render %ux%u clamped to %ux%u (max image %u)", askedWidth, askedHeight, g.presentWidth, g.presentHeight, properties.limits.maxImageDimension2D);
        LOGI("renderer: internal Vulkan render %ux%u (X %.5f, Y %.5f)", g.presentWidth, g.presentHeight, g.scaleX, g.scaleY);
"""
s = s[:start] + new_block + s[end:]
s = s.replace("HostOf(1280, g.sceneScale), HostOf(720, g.sceneScale)", "HostWidth(1280, g.sceneScale), HostHeight(720, g.sceneScale)")
s = replace_once(s, "        image.width = g.presentWidth / g.scale;     // MakeImage scales\n        image.height = g.presentHeight / g.scale;",
                 "        image.width = 1280; // MakeImage applies g.scaleX/g.scaleY\n        image.height = 720;", "present image dimensions")
p.write_text(s, encoding="utf-8")

p, s = read("runtime/gpu/vulkan/renderer_targets.cpp")
for old, new in {
    "HostOf(target.width, target.scale)": "HostWidth(target.width, target.scale)",
    "HostOf(target.height, target.scale)": "HostHeight(target.height, target.scale)",
    "HostOf(width, target.scale)": "HostWidth(width, target.scale)",
    "HostOf(height, target.scale)": "HostHeight(height, target.scale)",
    "HostOf(1280, wanted)": "HostWidth(1280, wanted)",
    "HostOf(720, wanted)": "HostHeight(720, wanted)",
    "HostOf(width, scale)": "HostWidth(width, scale)",
    "HostOf(height, scale)": "HostHeight(height, scale)",
    "HostOf(colour.width, colour.scale)": "HostWidth(colour.width, colour.scale)",
    "HostOf(colour.height, colour.scale)": "HostHeight(colour.height, colour.scale)",
    "HostOf(depth.width, depth.scale)": "HostWidth(depth.width, depth.scale)",
    "HostOf(depth.height, depth.scale)": "HostHeight(depth.height, depth.scale)",
    "HostOf(coveredW, scale)": "HostWidth(coveredW, scale)",
    "HostOf(coveredH, scale)": "HostHeight(coveredH, scale)",
}.items(): s = s.replace(old, new)
if "HostOf(target.width" in s or "HostOf(target.height" in s: raise SystemExit("renderer_targets.cpp retains isotropic target dimensions")
p.write_text(s, encoding="utf-8")

p, s = read("runtime/gpu/vulkan/renderer_resolve.cpp")
s = replace_once(s, "g.scale == 1 && into.scale == 1.0f", "(g.scaleX == 1.0f && g.scaleY == 1.0f) && into.scale == 1.0f", "unscaled resolve fast-path guard")
for old, new in {
    "HostOf(width, scale)": "HostWidth(width, scale)",
    "HostOf(height, scale)": "HostHeight(height, scale)",
    "HostOf(width, s)": "HostWidth(width, s)",
    "HostOf(height, s)": "HostHeight(height, s)",
    "HostOf(from->width, s)": "HostWidth(from->width, s)",
    "HostOf(from->height, s)": "HostHeight(from->height, s)",
    "HostOf(into.width, s)": "HostWidth(into.width, s)",
    "HostOf(into.height, s)": "HostHeight(into.height, s)",
    "HostOf(source->width, s)": "HostWidth(source->width, s)",
    "HostOf(source->height, s)": "HostHeight(source->height, s)",
    "HostOf(exactWidth, into.scale)": "HostWidth(exactWidth, into.scale)",
    "HostOf(exactHeight, into.scale)": "HostHeight(exactHeight, into.scale)",
}.items(): s = s.replace(old, new)

# Preserve PES kit/name/number resolve write-back at anisotropic internal resolutions.
# Copy the physically scaled image, then sample it back into guest-resolution memory.
s = replace_once(s,
    "(g.scaleX == 1.0f && g.scaleY == 1.0f) && into.scale == 1.0f",
    "g.scale == 1 && into.scale == 1.0f",
    "retain guest-memory resolve write-back")
s = replace_once(s,
    "uint32_t imageWidth = 0, imageHeight = 0, pitchBlocks = 0, pitch = 0, endian = 0;",
    "uint32_t imageWidth = 0, imageHeight = 0, guestWidth = 0, guestHeight = 0, pitchBlocks = 0, pitch = 0, endian = 0;",
    "write-back guest dimensions")
s = replace_once(s,
    "for (uint32_t y = p.destY; y < p.destY + p.height && y < p.imageHeight; y++)\n            for (uint32_t x = p.destX; x < p.destX + p.width && x < p.imageWidth; x++)\n            {\n                const uint8_t* px = &pixels[(size_t(y) * p.imageWidth + x) * 4];",
    "for (uint32_t y = p.destY; y < p.destY + p.height && y < p.guestHeight; y++)\n            for (uint32_t x = p.destX; x < p.destX + p.width && x < p.guestWidth; x++)\n            {\n                const uint32_t sx = std::min(p.imageWidth - 1, uint32_t(uint64_t(x) * p.imageWidth / p.guestWidth));\n                const uint32_t sy = std::min(p.imageHeight - 1, uint32_t(uint64_t(y) * p.imageHeight / p.guestHeight));\n                const uint8_t* px = &pixels[(size_t(sy) * p.imageWidth + sx) * 4];",
    "scaled resolve write-back sampling")
s = replace_once(s,
    "if (!TakeStaging(VkDeviceSize(into.width) * into.height * 4, p.staging)) return;",
    "const uint32_t imageWidth = HostWidth(into.width, into.scale);\n        const uint32_t imageHeight = HostHeight(into.height, into.scale);\n        if (!TakeStaging(VkDeviceSize(imageWidth) * imageHeight * 4, p.staging)) return;",
    "scaled resolve write-back staging size")
s = replace_once(s,
    "p.imageWidth = into.width; p.imageHeight = into.height;",
    "p.imageWidth = imageWidth; p.imageHeight = imageHeight;\n        p.guestWidth = into.width; p.guestHeight = into.height;",
    "scaled resolve write-back dimensions")
s = replace_once(s,
    "const uint32_t w = into.width, h = into.height;",
    "const uint32_t w = imageWidth, h = imageHeight;",
    "scaled resolve write-back copy extent")

if "HostOf(width, s)" in s or "HostOf(height, s)" in s: raise SystemExit("renderer_resolve.cpp retains isotropic resolve dimensions")
p.write_text(s, encoding="utf-8")

p, s = read("runtime/gpu/vulkan/renderer_draw.cpp")
s = s.replace("if (g.scale > 1 || newest->scale != 1.0f)", "if (std::fabs(g.scaleX - 1.0f) > 0.0001f || std::fabs(g.scaleY - 1.0f) > 0.0001f || newest->scale != 1.0f)")
s = s.replace("HostOf(depthTarget->width, depthTarget->scale)", "HostWidth(depthTarget->width, depthTarget->scale)")
s = s.replace("HostOf(depthTarget->height, depthTarget->scale)", "HostHeight(depthTarget->height, depthTarget->scale)")
s = replace_once(s,
    "    const float hostScale = float(g.scale) * g.currentScale;\n    viewport.x *= hostScale;\n    viewport.y *= hostScale;\n    viewport.width *= hostScale;\n    viewport.height *= hostScale;",
    "    const float hostScaleX = g.scaleX * g.currentScale;\n    const float hostScaleY = g.scaleY * g.currentScale;\n    viewport.x *= hostScaleX;\n    viewport.y *= hostScaleY;\n    viewport.width *= hostScaleX;\n    viewport.height *= hostScaleY;", "draw viewport X/Y scaling")
s = replace_once(s, "HostOf(clipWidth, g.currentScale)", "HostWidth(clipWidth, g.currentScale)", "draw scissor max width")
s = replace_once(s, "HostOf(clipHeight, g.currentScale)", "HostHeight(clipHeight, g.currentScale)", "draw scissor max height")
s = replace_once(s, "const float factors[2] = { 1.0f / (float(g.scale) * (g.sceneScale)), 1.0f / hostScale };",
    "const float factors[4] = { 1.0f / (g.scaleX * g.sceneScale), 1.0f / (g.scaleY * g.sceneScale), 1.0f / hostScaleX, 1.0f / hostScaleY };", "shader scale factors")
s = replace_once(s, "float scaledFactors[2]{};", "float scaledFactors[4]{};", "draw op scaled factors")
s = replace_once(s, "uint32_t words[3] = { scaled, 0, 0 };\n                std::memcpy(&words[1], scaledFactors, sizeof scaledFactors);", "uint32_t words[5] = { scaled, 0, 0, 0, 0 };\n                std::memcpy(&words[1], scaledFactors, sizeof scaledFactors);", "scaled push constant payload")
s = replace_once(s, "scale * (1.0f / 16.0f) * float(g.scale) * g.currentScale,",
    "scale * (1.0f / 16.0f) * std::sqrt(g.scaleX * g.scaleY) * g.currentScale,", "depth bias scale")
p.write_text(s, encoding="utf-8")

p, s = read("runtime/gpu/vulkan/renderer_frame.cpp")
s = replace_once(s, "const double area = double(g.scale) * g.scale * query.scale * query.scale;",
    "const double area = double(g.scaleX) * double(g.scaleY) * query.scale * query.scale;", "occlusion query pixel area")
p.write_text(s, encoding="utf-8")

p, s = read("android/app/src/main/java/com/pes2017/recomp/Prefs.kt")
anchor = """    var renderScale: Int
        get() = store.getInt(KEY_RENDER_SCALE, 1).coerceIn(0, 3)
        set(value) = store.edit().putInt(KEY_RENDER_SCALE, value.coerceIn(0, 3)).apply()
"""
addition = anchor + """
    var customRenderEnabled: Boolean
        get() = store.getBoolean("customRenderEnabled", false)
        set(value) = store.edit().putBoolean("customRenderEnabled", value).apply()
    var customRenderWidth: Int
        get() = store.getInt("customRenderWidth", 1600).coerceIn(320, 8192)
        set(value) = store.edit().putInt("customRenderWidth", value.coerceIn(320, 8192)).apply()
    var customRenderHeight: Int
        get() = store.getInt("customRenderHeight", 900).coerceIn(180, 8192)
        set(value) = store.edit().putInt("customRenderHeight", value.coerceIn(180, 8192)).apply()
"""
if "var customRenderEnabled: Boolean" not in s: s = replace_once(s, anchor, addition, "custom render preferences")
p.write_text(s, encoding="utf-8")

p, s = read("android/app/src/main/res/layout/activity_settings.xml")
if 'android:id="@+id/custom_render_dimensions"' not in s:
    marker = '                        android:text="@string/render_scale_hint" />'
    button = marker + """

                    <Button
                        android:id="@+id/custom_render_dimensions"
                        android:layout_width="match_parent"
                        android:layout_height="wrap_content"
                        android:text="Custom internal render X/Y" />"""
    s = replace_once(s, marker, button, "custom render settings button")
p.write_text(s, encoding="utf-8")

p, s = read("android/app/src/main/java/com/pes2017/recomp/SettingsActivity.kt")
old = """        bar(R.id.render_scale, R.id.render_scale_label, 2, prefs.renderScale - 1,
            { getString(R.string.render_scale, it + 1) }) { prefs.renderScale = it + 1 }"""
new = """        bar(R.id.render_scale, R.id.render_scale_label, 2, prefs.renderScale - 1,
            { when (it) { 0 -> "1x — 1356 × 610"; 1 -> "2x — 1600 × 720"; else -> "3x — 2712 × 1220" } }) {
            prefs.renderScale = it + 1
            prefs.customRenderEnabled = false
        }
        findViewById<Button>(R.id.custom_render_dimensions).apply {
            text = if (prefs.customRenderEnabled) "Custom: \${prefs.customRenderWidth} × \${prefs.customRenderHeight}" else "Custom internal render X/Y"
            setOnClickListener {
                val widthInput = android.widget.EditText(this@SettingsActivity).apply {
                    inputType = android.text.InputType.TYPE_CLASS_NUMBER
                    hint = "Width (320–8192)"
                    setText(prefs.customRenderWidth.toString())
                    setSingleLine()
                }
                val heightInput = android.widget.EditText(this@SettingsActivity).apply {
                    inputType = android.text.InputType.TYPE_CLASS_NUMBER
                    hint = "Height (180–8192)"
                    setText(prefs.customRenderHeight.toString())
                    setSingleLine()
                }
                val fields = android.widget.LinearLayout(this@SettingsActivity).apply {
                    orientation = android.widget.LinearLayout.VERTICAL
                    setPadding(48, 8, 48, 0)
                    addView(widthInput)
                    addView(heightInput)
                }
                AlertDialog.Builder(this@SettingsActivity)
                    .setTitle("Custom internal render X/Y")
                    .setMessage("Set the actual Vulkan render-target dimensions.")
                    .setView(fields)
                    .setNegativeButton(android.R.string.cancel, null)
                    .setPositiveButton("Apply") { _, _ ->
                        val width = widthInput.text.toString().toIntOrNull()?.coerceIn(320, 8192)
                        val height = heightInput.text.toString().toIntOrNull()?.coerceIn(180, 8192)
                        if (width != null && height != null) {
                            prefs.customRenderWidth = width
                            prefs.customRenderHeight = height
                            prefs.customRenderEnabled = true
                            text = "Custom: $width × $height"
                        }
                    }
                    .show()
            }
        }"""
if old in s:
    s = s.replace(old, new, 1)
elif 'findViewById<Button>(R.id.custom_render_dimensions)' not in s:
    raise SystemExit("SettingsActivity render-scale binding anchor mismatch")
p.write_text(s, encoding="utf-8")

p, s = read("android/app/src/main/java/com/pes2017/recomp/GameActivity.kt")
old = """        if (prefs.renderScale in 1..3) {
            NativeBridge.nativeSetOption("PES17_SCALE", prefs.renderScale.toString())
        }"""
new = """        val renderDimensions = if (prefs.customRenderEnabled) {
            prefs.customRenderWidth to prefs.customRenderHeight
        } else when (prefs.renderScale) {
            1 -> 1356 to 610
            2 -> 1600 to 720
            else -> 2712 to 1220
        }
        NativeBridge.nativeSetOption("PES17_RENDER_WIDTH", renderDimensions.first.toString())
        NativeBridge.nativeSetOption("PES17_RENDER_HEIGHT", renderDimensions.second.toString())
        NativeBridge.nativeSetOption("PES17_SCALE", "1")"""
if old in s: s = s.replace(old, new, 1)
elif 'NativeBridge.nativeSetOption("PES17_RENDER_WIDTH"' not in s:
    raise SystemExit("GameActivity render option anchor mismatch")
p.write_text(s, encoding="utf-8")


# Expand the scaled-texture push constants to carry independent copy/target X/Y factors.
p, s = read("runtime/gpu/vulkan/bindings.h")
s = replace_once(s, "constexpr uint32_t kScaledPushOffset = 32, kScaledPushBytes = 12;",
                 "constexpr uint32_t kScaledPushOffset = 32, kScaledPushBytes = 20;",
                 "scaled push constant range")
p.write_text(s, encoding="utf-8")

p, s = read("runtime/gpu/vulkan/shader_translator.cpp")
s = replace_once(s,
    "        operands.push_back(m_uint);\n        operands.push_back(m_float);\n        operands.push_back(m_float);",
    "        operands.push_back(m_uint);\n        operands.push_back(m_float);\n        operands.push_back(m_float);\n        operands.push_back(m_float);\n        operands.push_back(m_float);",
    "scaled push constant members")
s = replace_once(s,
    "            for (uint32_t k = 0; k < 3; k++)",
    "            for (uint32_t k = 0; k < 5; k++)",
    "scaled push constant offsets")
old_guest = """        Id copyFactor = Emit(Op::Load, m_float,
                             { Emit(Op::AccessChain, m_module.Pointer(StorageClass::PushConstant, m_float),
                                    { m_pushBlock, m_module.ConstantU(m_scaledMember + 1) }) });
        Id factor = Emit(Op::Select, m_float,
                         { scaled, copyFactor, m_module.ConstantF(1.0f) });
        return Emit(Op::VectorTimesScalar,
                    components == 3 ? m_module.Float3() : m_module.Float2(), { size, factor });"""
new_guest = """        Id copyFactorX = Emit(Op::Load, m_float,
                              { Emit(Op::AccessChain, m_module.Pointer(StorageClass::PushConstant, m_float),
                                     { m_pushBlock, m_module.ConstantU(m_scaledMember + 1) }) });
        Id copyFactorY = Emit(Op::Load, m_float,
                              { Emit(Op::AccessChain, m_module.Pointer(StorageClass::PushConstant, m_float),
                                     { m_pushBlock, m_module.ConstantU(m_scaledMember + 2) }) });
        Id factorX = Emit(Op::Select, m_float, { scaled, copyFactorX, m_module.ConstantF(1.0f) });
        Id factorY = Emit(Op::Select, m_float, { scaled, copyFactorY, m_module.ConstantF(1.0f) });
        if (components == 3)
        {
            Id factor = Emit(Op::CompositeConstruct, m_module.Float3(),
                             { factorX, factorY, m_module.ConstantF(1.0f) });
            return Emit(Op::FMul, m_module.Float3(), { size, factor });
        }
        Id factor = Emit(Op::CompositeConstruct, m_module.Float2(), { factorX, factorY });
        return Emit(Op::FMul, m_module.Float2(), { size, factor });"""
s = replace_once(s, old_guest, new_guest, "anisotropic GuestSize shader transform")
old_alpha = """            Id toGuest = Emit(Op::Load, m_float,
                              { Emit(Op::AccessChain, m_module.Pointer(StorageClass::PushConstant, m_float),
                                     { m_alphaTest, m_module.ConstantU(m_scaledMember + 2) }) });
            Id generated = Emit(Op::CompositeConstruct, m_float4,
                                { Emit(Op::FMul, m_float, { Emit(Op::CompositeExtract, m_float, { coord, 0 }), toGuest }),
                                  Emit(Op::FMul, m_float, { Emit(Op::CompositeExtract, m_float, { coord, 1 }), toGuest }),
                                  zero, zero });"""
new_alpha = """            Id toGuestX = Emit(Op::Load, m_float,
                                { Emit(Op::AccessChain, m_module.Pointer(StorageClass::PushConstant, m_float),
                                       { m_alphaTest, m_module.ConstantU(m_scaledMember + 3) }) });
            Id toGuestY = Emit(Op::Load, m_float,
                                { Emit(Op::AccessChain, m_module.Pointer(StorageClass::PushConstant, m_float),
                                       { m_alphaTest, m_module.ConstantU(m_scaledMember + 4) }) });
            Id generated = Emit(Op::CompositeConstruct, m_float4,
                                { Emit(Op::FMul, m_float, { Emit(Op::CompositeExtract, m_float, { coord, 0 }), toGuestX }),
                                  Emit(Op::FMul, m_float, { Emit(Op::CompositeExtract, m_float, { coord, 1 }), toGuestY }),
                                  zero, zero });"""
s = replace_once(s, old_alpha, new_alpha, "anisotropic alpha-test coordinate transform")
p.write_text(s, encoding="utf-8")

# Validate the renderer source itself. The local variable s is reused above
# for shader_translator.cpp, so checking it here accidentally inspected the
# wrong file and failed every build despite the renderer patch being present.
renderer_source = (ROOT / "runtime/gpu/vulkan/renderer.cpp").read_text(encoding="utf-8")
required_renderer_tokens = (
    "/ 1280.0", "/ 720.0", "maxScaleX", "maxScaleY",
    "properties.limits.maxImageDimension2D",
    "g.presentWidth", "g.presentHeight",
)
missing_renderer_tokens = [token for token in required_renderer_tokens if token not in renderer_source]
if missing_renderer_tokens:
    raise SystemExit("Independent Vulkan X/Y device-limit verification failed: " + ", ".join(missing_renderer_tokens))
print("Verified Vulkan X/Y device limits in renderer.cpp.")
print("Patched Vulkan anisotropic targets, resolves, viewport/scissor, shader factors, query area, preset and custom X/Y controls.")
