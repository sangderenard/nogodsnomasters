# For later: convert fragment shaders to compute (owner, 2026-12-24)
Not started; do not start unasked. Purpose: let the windowless fragment chain of `phong_raster` run on GPUs without graphics (Modal: CUDA only).
Per-pixel shading converts to kernels writing a buffer. Visibility and shadow maps do not: CUDA has no triangle rasterizer, so they need ray casting or a software rasterizer.
First: time the existing chain on the owner's PC GPU, once the owner has looked at `pather-map/pather-map.png` and picked a spacing (`pather-map/places.json`).
