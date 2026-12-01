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

vec3 acesFilm(vec3 x) {
    const float a = 2.51;
    const float b = 0.03;
    const float c = 2.43;
    const float d = 0.59;
    const float e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
}

float luminance(vec3 c) {
    return dot(c, vec3(0.2126, 0.7152, 0.0722));
}

void main() {
    vec2 texel = 1.0 / max(kox.resolution, vec2(1.0));
    vec3 source = texture(uTexture, vTexCoord).rgb;

    // Soft highlight extraction and low-cost bloom approximation.
    vec3 bloom = vec3(0.0);
    bloom += texture(uTexture, vTexCoord + vec2(texel.x, 0.0)).rgb;
    bloom += texture(uTexture, vTexCoord - vec2(texel.x, 0.0)).rgb;
    bloom += texture(uTexture, vTexCoord + vec2(0.0, texel.y)).rgb;
    bloom += texture(uTexture, vTexCoord - vec2(0.0, texel.y)).rgb;
    bloom *= 0.25;
    bloom = max(bloom - vec3(0.72), vec3(0.0));
    bloom *= smoothstep(0.55, 1.25, luminance(bloom));

    float exposure = clamp(kox.parameters[0], 0.50, 2.00);
    float bloomStrength = clamp(kox.parameters[1], 0.0, 1.0);
    float saturation = clamp(kox.parameters[2], 0.0, 1.8);
    float contrast = clamp(kox.parameters[3], 0.75, 1.35);
    float gammaValue = clamp(kox.parameters[4], 0.80, 1.20);

    vec3 hdrLike = source * exposure + bloom * bloomStrength * 0.35;
    vec3 mapped = acesFilm(hdrLike);

    float luma = luminance(mapped);
    mapped = mix(vec3(luma), mapped, saturation);
    mapped = (mapped - 0.5) * contrast + 0.5;
    mapped = pow(max(mapped, vec3(0.0)), vec3(1.0 / gammaValue));

    outColor = vec4(clamp(mapped, 0.0, 1.0), 1.0);
}
