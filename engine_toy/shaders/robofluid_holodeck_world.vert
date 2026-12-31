#version 430 core
// The world the holodeck shows, seen from the occupant's eye: one face of the cube of everything around it.
layout(location=0) in vec3 position;
layout(location=1) in vec3 normal;
layout(location=2) in vec3 color;
layout(location=3) in float emissive;
uniform mat4 uFace;      // world -> this face of the cube
out vec3 vWorld;
flat out vec3 vNormal;
flat out vec3 vColor;
flat out float vEmissive;
void main() {
    vWorld = position;
    vNormal = normal;
    vColor = color;
    vEmissive = emissive;
    gl_Position = uFace * vec4(position, 1.0);
}
