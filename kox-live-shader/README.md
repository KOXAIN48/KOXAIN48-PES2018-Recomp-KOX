# KOX LIVE SHADER

Runtime Vulkan post-processing for PES2018 Recomp. User effects are GLSL 450 fragment shaders compiled to SPIR-V at runtime by glslang.

## Runtime folder

`Android/data/<installed-package>/files/PES2018/SHADERS/<EFFECT>/`

Each effect folder contains:
- `shader.ini`
- `fragment.glsl`

The app seeds two examples on first open: `NATURAL` and `KOX_PC_HDR`. Additional effects can be copied into the same folder. The config is stored at `PES2018/config/shader_settings.ini`.

## Shader interface

```glsl
#version 450
layout(location=0) in vec2 vTexCoord;
layout(location=0) out vec4 outColor;
layout(set=0,binding=0) uniform sampler2D uTexture;
layout(push_constant) uniform KoxPush {
    vec2 resolution;
    float time;
    float reserved;
    float parameters[16];
} kox;
```

Parameter lines use `Name=default,min,max,step`. Up to 16 parameters per effect and 8 effects per chain are supported. Changes are polled while a match is running.

PPSSPP shader files are not binary/source-compatible by default; this runtime expects the GLSL 450 interface above.


## DLS 5 Classic - KOX Edition

`DLS5_CLASSIC` is an original lightweight color-grade preset inspired by the colorful classic Dream League Soccer presentation. It adds restrained pitch-green lift, richer color, warm highlights, and mild sharpening. It is copied into the APK's shader assets during the Android build; the existing NATURAL and KOX_PC_HDR presets remain unchanged. Select `DLS 5 Classic - KOX Edition` in KOX LIVE SHADER to enable it. The controls are adjustable in-game.
