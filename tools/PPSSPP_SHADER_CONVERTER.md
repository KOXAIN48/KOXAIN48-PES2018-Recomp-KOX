# PPSSPP shader converter for KOX LIVE SHADER

Use the converter to create KOX-format folders from a PPSSPP shader pack:

```bash
python3 tools/ppsspp_shader_converter.py SHADERSPACK.zip KOX_PPSSPP_CONVERTED
```

Each supported effect is exported with `fragment.glsl` and `shader.ini`. The report lists unsupported effects.

The converter preserves the original archive, maps the common PPSSPP sampler/UV interface to the KOX GLSL 450 Vulkan interface, and exposes up to 16 numeric fragment defines as KOX sliders. Compile-time feature switches remain compile-time switches. Effects with custom vertex varyings, extra uniforms, or unsupported texture operations are skipped rather than silently modified.

This is a conservative best-effort conversion, not a guarantee that every shader compiles or renders identically. Validate on the target APK/device. Place each converted effect folder under:

`Android/data/<package>/files/PES2018/SHADERS/`

Then open **Graphics → KOX LIVE SHADER → SCAN ULANG SHADER**.
