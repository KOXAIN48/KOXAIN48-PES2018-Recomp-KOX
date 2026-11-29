# KOX LIVE SHADER

Runtime post-processing for the Vulkan presenter.

## Android folder

Place each effect in its own folder:

`Android/data/<app-package>/files/PES2018/SHADERS/<EFFECT>/`

Each effect requires:

- `shader.ini`
- `fragment.glsl`

The package directory is the actual installed APK package. The app creates `PES2018/config/shader_settings.ini` automatically.

## Shader format

```ini
[Shader]
Name=Natural Color
Fragment=fragment.glsl

[Parameters]
Saturation=1.00,0.00,2.00,0.01
Contrast=1.00,0.50,1.50,0.01
```

Each parameter line is `Name=default,min,max,step`. Up to 16 parameters are exposed as sliders.

Fragment shaders use GLSL 450 and this interface:

```glsl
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

The runtime compiles GLSL to Vulkan SPIR-V with glslang. This is a Vulkan-specific shader interface; PPSSPP shader files are not guaranteed to run unchanged.

## Live controls

Open Graphics in the in-game pause menu, then KOX LIVE SHADER. Select effects, change their order, adjust parameters, and enable/disable the chain. Changes are saved automatically and polled by the presenter while the match is running. Up to 8 effects can be chained.
