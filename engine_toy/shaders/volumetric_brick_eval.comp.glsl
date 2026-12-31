#version 430 core
layout(local_size_x = 64, local_size_y = 1, local_size_z = 1) in;

// Canonical Adaptive Volumetric Brick Scattering Kernel
// Single-source authority for OpenGL 4.3, Turing SSA -> LLVM (CPU), and Turing SSA -> CUDA (GPU).
// Implements the exact SymPy radiative-transfer equations in engine_toy/volumetric_light_law.py:
//   * Henyey-Greenstein anisotropic phase p(mu, g) = (1 - g^2) / (4*pi * (1 + g^2 - 2*g*mu)^(3/2))
//   * Jarosz Gaussian photon-beam cross-section + Beer-Lambert along finite beam segment
//   * Single-scattering density sigma_s * L_i = (albedo * sigma_t) * L_beam * p(mu, g)
//
// Buffers (flat std430 SSBOs):
//   binding 0 (u_params): [0]=total_voxels, [1]=max_beams, [2]=vpb_shift (log2(voxels_per_brick)), [3]=batch_bricks
//   binding 1 (u_medium): [0..2]=cam_xyz, [3]=sigma_t, [4]=albedo, [5]=phase_g
//   binding 2 (v_xyz):    3 * total_voxels floats: (vx, vy, vz)
//   binding 3 (b_data):   11 * batch_bricks * max_beams floats per (brick, beam):
//                         (p0x, p0y, p0z, dx, dy, dz, beam_len, beam_r2, flux_r, flux_g, flux_b)
//   binding 4 (out_rgb):  3 * total_voxels floats: (rad_r, rad_g, rad_b)

layout(std430, binding = 0) readonly buffer ParamsBuf { uint u_params[]; };
layout(std430, binding = 1) readonly buffer MediumBuf { float u_medium[]; };
layout(std430, binding = 2) readonly buffer VoxelBuf  { float v_xyz[]; };
layout(std430, binding = 3) readonly buffer BeamBuf   { float b_data[]; };
layout(std430, binding = 4) buffer RadianceBuf        { float out_rgb[]; };

void main() {
    uint gid = gl_GlobalInvocationID.x;
    uint total_voxels = u_params[0u];
    if (gid >= total_voxels) {
        return;
    }

    uint max_beams = u_params[1u];
    uint vpb_shift = u_params[2u];
    uint brick_idx = gid >> vpb_shift;

    float cam_x = u_medium[0u];
    float cam_y = u_medium[1u];
    float cam_z = u_medium[2u];
    float sigma_t = u_medium[3u];
    float albedo = u_medium[4u];
    float g = u_medium[5u];

    uint v_base = gid * 3u;
    float vx = v_xyz[v_base + 0u];
    float vy = v_xyz[v_base + 1u];
    float vz = v_xyz[v_base + 2u];

    float tox = cam_x - vx;
    float toy = cam_y - vy;
    float toz = cam_z - vz;
    float inv_to = 1.0 / sqrt(tox * tox + toy * toy + toz * toz + 1.0e-12);
    float dir_to_x = tox * inv_to;
    float dir_to_y = toy * inv_to;
    float dir_to_z = toz * inv_to;

    float g2 = g * g;
    float one_minus_g2 = 1.0 - g2;
    float sigma_s = albedo * sigma_t;

    float acc_r = 0.0;
    float acc_g = 0.0;
    float acc_b = 0.0;

    uint beam_base_brick = brick_idx * max_beams;
    for (uint k = 0u; k < max_beams; k++) {
        uint b_off = (beam_base_brick + k) * 11u;
        float flux_r = b_data[b_off + 8u];
        float flux_g = b_data[b_off + 9u];
        float flux_b = b_data[b_off + 10u];
        float flux_sum = flux_r + flux_g + flux_b;
        if (flux_sum > 0.0) {
            float p0x = b_data[b_off + 0u];
            float p0y = b_data[b_off + 1u];
            float p0z = b_data[b_off + 2u];
            float dx = b_data[b_off + 3u];
            float dy = b_data[b_off + 4u];
            float dz = b_data[b_off + 5u];
            float beam_len = b_data[b_off + 6u];
            float beam_r2 = b_data[b_off + 7u];

            float rx = vx - p0x;
            float ry = vy - p0y;
            float rz = vz - p0z;

            float s_raw = rx * dx + ry * dy + rz * dz;
            float s_lo = max(0.0, s_raw);
            float s = min(beam_len, s_lo);

            float qx = rx - s * dx;
            float qy = ry - s * dy;
            float qz = rz - s * dz;
            float d_perp2 = qx * qx + qy * qy + qz * qz;

            float cos_theta = dx * dir_to_x + dy * dir_to_y + dz * dir_to_z;
            float denom = 1.0 + g2 - 2.0 * g * cos_theta + 1.0e-6;
            float phase = one_minus_g2 / (12.566370614359172 * denom * sqrt(denom));

            float denom_r2 = beam_r2 + 1.0e-9;
            float radial = exp(-d_perp2 / denom_r2) / (3.141592653589793 * denom_r2);
            float atten = exp(-sigma_t * s);
            float weight = radial * atten * sigma_s * phase;

            acc_r = acc_r + flux_r * weight;
            acc_g = acc_g + flux_g * weight;
            acc_b = acc_b + flux_b * weight;
        }
    }

    out_rgb[v_base + 0u] = acc_r;
    out_rgb[v_base + 1u] = acc_g;
    out_rgb[v_base + 2u] = acc_b;
}
