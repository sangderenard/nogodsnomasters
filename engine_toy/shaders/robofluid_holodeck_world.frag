#version 430 core
// The place's surfaces as the storyboard shows them: one key light, concrete grain, the glow of the hall's shaft on what is tagged
// for it, and cold fog.
in vec3 vWorld;
flat in vec3 vNormal;
flat in vec3 vColor;
flat in float vEmissive;
uniform vec3 uEyeWorld;
out vec4 fragColor;
void main() {
    vec3 from = vWorld - uEyeWorld;
    float away = length(from);
    vec3 n = dot(vNormal, from) > 0.0 ? -vNormal : vNormal;
    float lit = clamp(dot(n, normalize(vec3(0.28, 0.88, -0.38))), 0.0, 1.0);
    float grain = 0.055 * sin(vWorld.x * 6.5) * sin(vWorld.z * 6.5) + 0.035 * sin((vWorld.x + vWorld.y) * 11.0);
    vec2 shaft = vWorld.xz - vec2(2.7, 1.45);
    vec3 glow = step(0.1, vEmissive) * exp(-dot(shaft, shaft) / 3.5) * vec3(0.04, 0.16, 0.19);
    vec3 shaded = vEmissive > 0.5 ? vColor * 1.15 : vColor * (0.30 + 0.72 * lit + grain) + glow * 0.55;
    float fog = clamp(1.0 - exp(-away * 0.065), 0.0, 0.78);
    fragColor = vec4(clamp(mix(shaded, vec3(0.06, 0.08, 0.10), fog), 0.0, 1.0), 1.0);
}
