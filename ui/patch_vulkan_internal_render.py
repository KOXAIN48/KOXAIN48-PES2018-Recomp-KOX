#!/usr/bin/env python3
"""Patch PES2018 Vulkan renderer for independent internal X/Y dimensions."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    p = ROOT / path
    if not p.exists():
        raise SystemExit(f"Missing upstream source: {path}")
    return p, p.read_text(encoding="utf-8")

def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one anchor, found {count}")
    return text.replace(old, new, 1)

# Shared renderer state and coordinate transforms.
p, s = read("runtime/gpu/vulkan/renderer_state.h")
s = replace_once(
    s,
    "        uint32_t scale = 1;\n        // PES17_SCENE_SCALE",
    "        uint32_t scale = 1; // legacy compatibility flag; anisotropic dimensions use scaleX/scaleY\n"
    "        float scaleX = 1.0f, scaleY = 1.0f;\n"
    "        // PES17_SCENE_SCALE",
    "renderer state scale fields",
)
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
    // Legacy helper retained for diagnostic-only callers; rendering paths use
    // HostWidth/HostHeight so each axis follows its own Vulkan scale.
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
p.write_text(s, encoding="utf-8")

# Set actual render-target scale from width and height, independently.
p, s = read("runtime/gpu/vulkan/renderer.cpp")
start = s.find("    // PES17_SCALE=2 or 3 draws everything")
end = s.find("        // PES17_BALL_SCALE:", start)
if start < 0 or end < 0:
    raise SystemExit("renderer.cpp internal scale block anchors not found")
new_block = """    // Internal render dimensions are independent on X and Y. The Android
    // settings layer supplies PES17_RENDER_WIDTH/HEIGHT; legacy PES17_SCALE
    // remains a fallback for builds or launchers that do not supply them.
    {
        const uint32_t legacy = uint32_t(std::clamp<uint64_t>(env::Number("PES17_SCALE", 1), 1, 3));
        const uint32_t askedWidth = uint32_t(std::clamp<uint64_t>(
            env::Number("PES17_RENDER_WIDTH", 1280u * legacy), 320, 8192));
        const uint32_t askedHeight = uint32_t(std::clamp<uint64_t>(
            env::Number("PES17_RENDER_HEIGHT", 720u * legacy), 180, 8192));
        const double maxScale = std::max(1.0, double(properties.limits.maxImageDimension2D) / 4096.0);
        g.scale = 1; // keep legacy single-scale branches enabled; scaleX/Y do the real work
        g.scaleX = float(std::min(double(askedWidth) / 1280.0, maxScale));
        g.scaleY = float(std::min(double(askedHeight) / 720.0, maxScale));
        g.presentWidth = uint32_t(std::lround(1280.0 * g.scaleX));
        g.presentHeight = uint32_t(std::lround(720.0 * g.scaleY));
        if (g.presentWidth != askedWidth || g.presentHeight != askedHeight)
            LOGW("renderer: requested internal render %ux%u clamped to device-safe %ux%u (max image %u)",
                 askedWidth, askedHeight, g.presentWidth, g.presentHeight,
                 properties.limits.maxImageDimension2D);
        LOGI("renderer: internal Vulkan render %ux%u (X %.5f, Y %.5f)",
             g.presentWidth, g.presentHeight, g.scaleX, g.scaleY);
"""
s = s[:start] + new_block + s[end:]
# Make the present image use its actual internal dimensions (scale is kept at 1).
s = replace_once(s, "        image.width = g.presentWidth / g.scale;     // MakeImage scales\n        image.height = g.presentHeight / g.scale;",
                 "        image.width = g.presentWidth;\n        image.height = g.presentHeight;",
                 "present image dimensions")
p.write_text(s, encoding="utf-8")

# EDRAM target allocations, copy rectangles, and render area.
p, s = read("runtime/gpu/vulkan/renderer_targets.cpp")
repls = {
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
}
for old, new in repls.items():
    s = s.replace(old, new)
if "HostOf(target.width" in s or "HostOf(target.height" in s:
    raise SystemExit("renderer_targets.cpp retains isotropic target dimensions")
p.write_text(s, encoding="utf-8")

# Resolve images and copy/blit extents.
p, s = read("runtime/gpu/vulkan/renderer_resolve.cpp")
repls = {
    "HostOf(width, scale)": "HostWidth(width, scale)",
    "HostOf(height, scale)": "HostHeight(height, scale)",
    "HostOf(from->width, s)": "HostWidth(from->width, s)",
    "HostOf(from->height, s)": "HostHeight(from->height, s)",
    "HostOf(into.width, s)": "HostWidth(into.width, s)",
    "HostOf(into.height, s)": "HostHeight(into.height, s)",
    "HostOf(source->width, s)": "HostWidth(source->width, s)",
    "HostOf(source->height, s)": "HostHeight(source->height, s)",
    "HostOf(exactWidth, into.scale)": "HostWidth(exactWidth, into.scale)",
    "HostOf(exactHeight, into.scale)": "HostHeight(exactHeight, into.scale)",
}
for old, new in repls.items():
    s = s.replace(old, new)
if "HostOf(width, scale)" in s or "HostOf(height, scale)" in s:
    raise SystemExit("renderer_resolve.cpp retains isotropic resolve dimensions")
p.write_text(s, encoding="utf-8")

# Draw viewport/scissor, shader reciprocal factors, depth bias, and resolve flags.
p, s = read("runtime/gpu/vulkan/renderer_draw.cpp")
s = s.replace("if (g.scale > 1 || newest->scale != 1.0f)", "if (g.scaleX > 1.0f || g.scaleY > 1.0f || newest->scale != 1.0f)")
s = s.replace("HostOf(depthTarget->width, depthTarget->scale)", "HostWidth(depthTarget->width, depthTarget->scale)")
s = s.replace("HostOf(depthTarget->height, depthTarget->scale)", "HostHeight(depthTarget->height, depthTarget->scale)")
old = """    const float hostScale = float(g.scale) * g.currentScale;
    viewport.x *= hostScale;
    viewport.y *= hostScale;
    viewport.width *= hostScale;
    viewport.height *= hostScale;"""
new = """    const float hostScaleX = g.scaleX * g.currentScale;
    const float hostScaleY = g.scaleY * g.currentScale;
    viewport.x *= hostScaleX;
    viewport.y *= hostScaleY;
    viewport.width *= hostScaleX;
    viewport.height *= hostScaleY;"""
s = replace_once(s, old, new, "draw viewport X/Y scaling")
s = replace_once(s, "HostOf(clipWidth, g.currentScale)", "HostWidth(clipWidth, g.currentScale)", "draw scissor max width")
s = replace_once(s, "HostOf(clipHeight, g.currentScale)", "HostHeight(clipHeight, g.currentScale)", "draw scissor max height")
s = replace_once(s, "const float factors[2] = { 1.0f / (float(g.scale) * (g.sceneScale)), 1.0f / hostScale };",
                 "const float factors[2] = { 1.0f / (g.scaleX * g.sceneScale), 1.0f / hostScaleY };",
                 "shader scale factors")
s = replace_once(s, "scale * (1.0f / 16.0f) * float(g.scale) * g.currentScale,",
                 "scale * (1.0f / 16.0f) * std::sqrt(g.scaleX * g.scaleY) * g.currentScale,",
                 "depth bias scale")
p.write_text(s, encoding="utf-8")

# Occlusion query pixel accounting must use the product of X and Y scale.
p, s = read("runtime/gpu/vulkan/renderer_frame.cpp")
s = replace_once(s, "const double area = double(g.scale) * g.scale * query.scale * query.scale;",
                 "const double area = double(g.scaleX) * double(g.scaleY) * query.scale * query.scale;",
                 "occlusion query pixel area")
p.write_text(s, encoding="utf-8")

print("Independent Vulkan X/Y render dimensions patched.")
