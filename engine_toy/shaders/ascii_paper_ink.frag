#version 430 core
in vec2 vUV;
out vec4 fragColor;

// Same ABI as turing/src/rendering/ascii_diff/stream_atlas.frag: high-contrast dark ink on warm paper stock.
uniform usampler2D glyphIndices;
uniform sampler2D atlas;
uniform ivec2 cell;

void main() {
    ivec2 sz = textureSize(glyphIndices, 0);
    int gridCols = max(1, sz.x / 3);
    int gridRows = max(1, sz.y);
    ivec2 totalPx = ivec2(gridCols * cell.x, gridRows * cell.y);
    ivec2 pix = clamp(ivec2(floor(vUV * vec2(totalPx))), ivec2(0), totalPx - ivec2(1));
    ivec2 g = pix / cell;
    ivec2 local = pix - g * cell;
    int offset = local.y * cell.x + local.x;

    float r = texelFetch(atlas, ivec2(offset, int(texelFetch(glyphIndices, ivec2(g.x * 3 + 0, g.y), 0).r)), 0).r;
    float gr = texelFetch(atlas, ivec2(offset, int(texelFetch(glyphIndices, ivec2(g.x * 3 + 1, g.y), 0).r)), 0).r;
    float b = texelFetch(atlas, ivec2(offset, int(texelFetch(glyphIndices, ivec2(g.x * 3 + 2, g.y), 0).r)), 0).r;
    float inkCoverage = clamp((r + gr + b) / 3.0, 0.0, 1.0);

    // Subtle tractor-feed green-bar line-printer paper banding.
    float band = ((g.y & 1) == 0) ? 1.0 : 0.95;
    vec3 paper = vec3(0.955, 0.935, 0.885) * band;
    vec3 ink = vec3(0.08, 0.09, 0.11);
    vec3 col = mix(paper, ink, inkCoverage);
    fragColor = vec4(col, 1.0);
}
