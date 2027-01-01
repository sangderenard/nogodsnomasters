// creature/window.py's own shaders
#pragma once
static const char* BODY_V = R"GLSL(#version 330
in vec3 at; in vec3 normal; in vec3 ink; in vec4 bones; in vec4 shares;
uniform vec4 rig[120]; uniform mat4 view; uniform vec3 stand; uniform float flat_;
out vec3 n_; out vec3 w_; out vec3 ink_;
void main() {
    vec3 p = vec3(0.), n = vec3(0.);
    for (int k = 0; k < 4; k++) {
        int i = 3*int(bones[k]+.5); vec4 x = rig[i], y = rig[i+1], z = rig[i+2];
        p += shares[k]*vec3(dot(x, vec4(at, 1.)), dot(y, vec4(at, 1.)), dot(z, vec4(at, 1.)));
        n += shares[k]*vec3(dot(x.xyz, normal), dot(y.xyz, normal), dot(z.xyz, normal));
    }
    if (flat_ > 0.) { p.x += .35*p.y; p.z -= .22*p.y; p.y = .002; }
    p += stand; n_ = n; w_ = p; ink_ = ink; gl_Position = view*vec4(p, 1.);
})GLSL";
static const char* BODY_F = R"GLSL(#version 330
in vec3 n_; in vec3 w_; in vec3 ink_; uniform vec3 eye; uniform float flat_; out vec4 colour;
void main() {
    if (flat_ > 0.) { colour = vec4(.05, .10, .10, 1.); return; }
    vec3 n = normalize(n_), v = normalize(eye-w_);
    float l = max(dot(n, normalize(vec3(-.35, .85, .45))), 0.), b = .5+.5*n.y, r = pow(1.-max(dot(n, v), 0.), 3.);
    colour = vec4(ink_*(vec3(.30, .36, .38)*b+.14+vec3(.80, .74, .64)*l)+r*vec3(.30, .42, .40)*b, 1.);
})GLSL";
