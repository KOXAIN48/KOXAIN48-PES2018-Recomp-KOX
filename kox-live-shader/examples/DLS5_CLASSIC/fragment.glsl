#version 450

layout(location = 0) in vec2 vTexCoord;
layout(location = 0) out vec4 outColor;
layout(set = 0, binding = 0) uniform sampler2D uTexture;

layout(push_constant) uniform KoxPush {
    vec2 resolution;
    float time;
    float reserved;
    float parameters[16];
} kox;

float luminance(vec3 c) {
    return dot(c, vec3(0.2126, 0.7152, 0.0722));
}

void main() {
    vec2 texel = 1.0 / max(kox.resolution, vec2(1.0));
    vec3 source = texture(uTexture, vTexCoord).rgb;

    // Low-cost four-tap unsharp mask; keeps fine pitch and kit detail readable.
    vec3 crossBlur = texture(uTexture, vTexCoord + vec2(texel.x, 0.0)).rgb;
    crossBlur += texture(uTexture, vTexCoord - vec2(texel.x, 0.0)).rgb;
    crossBlur += texture(uTexture, vTexCoord + vec2(0.0, texel.y)).rgb;
    crossBlur += texture(uTexture, vTexCoord - vec2(0.0, texel.y)).rgb;
    crossBlur *= 0.25;

    float saturation = clamp(kox.parameters[0], 0.80, 1.40);
    float contrast = clamp(kox.parameters[1], 0.85, 1.20);
    float vibrance = clamp(kox.parameters[2], 0.0, 0.35);
    float grass = clamp(kox.parameters[3], 0.0, 0.25);
    float warmth = clamp(kox.parameters[4], -0.10, 0.10);
    float sharpen = clamp(kox.parameters[5], 0.0, 0.60);
    float gammaValue = clamp(kox.parameters[6], 0.90, 1.10);

    vec3 color = source + (source - crossBlur) * sharpen;
    float luma = luminance(color);
    float chroma = max(max(color.r, color.g), color.b) -
                   min(min(color.r, color.g), color.b);
    color = mix(vec3(luma), color, saturation + vibrance * (1.0 - clamp(chroma, 0.0, 1.0)));

    // Restrained green lift, weighted toward green-dominant pixels (pitch).
    float grassMask = smoothstep(0.025, 0.16, color.g - max(color.r, color.b) * 0.72);
    color.g += grass * grassMask;
    color.r += warmth * 0.45;
    color.b -= warmth * 0.35;

    color = (color - vec3(0.5)) * contrast + vec3(0.5);
    color = pow(max(color, vec3(0.0)), vec3(1.0 / gammaValue));
    outColor = vec4(clamp(color, 0.0, 1.0), 1.0);
}
