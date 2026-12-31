#version 430 core
in vec2 vUV;
out vec4 fragColor;

// Same ABI as turing/src/rendering/ascii_diff/stream_atlas.frag so the Rasterizer's
// rotary TEXT SHADER selector switches shaders without changing vertex/texture bindings.
uniform usampler2D glyphIndices;
uniform sampler2D atlas;
uniform ivec2 cell;

float sampleGlyph(int gx, int gy, int ch, ivec2 local) {
    ivec2 sz = textureSize(glyphIndices, 0);
    int gridCols = max(1, sz.x / 3);
    int cx = clamp(gx, 0, gridCols - 1);
    int cy = clamp(gy, 0, max(1, sz.y) - 1);
    uint idx = texelFetch(glyphIndices, ivec2(cx * 3 + ch, cy), 0).r;
    int px = clamp(local.x, 0, cell.x - 1);
    int py = clamp(local.y, 0, cell.y - 1);
    int offset = py * cell.x + px;
    return texelFetch(atlas, ivec2(offset, int(idx)), 0).r;
}

void main() {
    ivec2 sz = textureSize(glyphIndices, 0);
    int gridCols = max(1, sz.x / 3);
    int gridRows = max(1, sz.y);
    ivec2 totalPx = ivec2(gridCols * cell.x, gridRows * cell.y);
    ivec2 pix = clamp(ivec2(floor(vUV * vec2(totalPx))), ivec2(0), totalPx - ivec2(1));
    ivec2 g = pix / cell;
    ivec2 local = pix - g * cell;

    // Combine RGB glyph channels to phosphor beam drive with a 3x3 micro-bloom halo.
    float core = (sampleGlyph(g.x, g.y, 0, local) +
                  sampleGlyph(g.x, g.y, 1, local) +
                  sampleGlyph(g.x, g.y, 2, local)) / 3.0;
    float halo = 0.0;
    for (int dy = -1; dy <= 1; ++dy) {
        for (int dx = -1; dx <= 1; ++dx) {
            if (dx == 0 && dy == 0) continue;
            ivec2 np = clamp(pix + ivec2(dx, dy), ivec2(0), totalPx - ivec2(1));
            ivec2 ng = np / cell;
            ivec2 nl = np - ng * cell;
            float s = (sampleGlyph(ng.x, ng.y, 0, nl) +
                       sampleGlyph(ng.x, ng.y, 1, nl) +
                       sampleGlyph(ng.x, ng.y, 2, nl)) / 3.0;
            halo += s;
        }
    }
    halo /= 8.0;

    // P31 green phosphor with gentle horizontal CRT scanline modulation.
    float scan = 0.84 + 0.16 * sin(float(pix.y) * 3.14159265);
    float beam = clamp(core * 1.10 + halo * 0.35, 0.0, 1.0) * scan;
    vec3 glass = vec3(0.018, 0.045, 0.024);
    vec3 phosphor = vec3(0.18, 0.98, 0.36);
    vec3 hot = vec3(0.75, 1.00, 0.82);
    vec3 col = mix(glass, phosphor, beam) + hot * pow(max(0.0, core), 2.5) * 0.25;
    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
