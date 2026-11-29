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

void main() {
    vec4 color = texture(uTexture, vTexCoord);
    float saturation = kox.parameters[0];
    float contrast = kox.parameters[1];
    float brightness = kox.parameters[2];

    float luma = dot(color.rgb, vec3(0.2126, 0.7152, 0.0722));
    color.rgb = mix(vec3(luma), color.rgb, saturation);
    color.rgb = (color.rgb - vec3(0.5)) * contrast + vec3(0.5);
    color.rgb *= brightness;
    outColor = vec4(clamp(color.rgb, 0.0, 1.0), color.a);
}
