# Studio on Nodus

Studio moves into the engine that launches Nodus content natively (C++)
and on the web. Python and SymPy stay only as compile sources; meshes stay
mesh data; everything that runs is a Nodus table, row or canvas.

## What Nodus has today (surveyed 2026-12-12)

- **Window:** `frontend_shell` (SDL3) asks for a GL 3.3 core context
  (`nodus/tools/frontend_shell.cpp:1651-1694`), but draws the canvas by CPU
  raster (`gp_canvas_raster_rgba`, `include/inl/canvas_abi_overlay_raster.inl:698`)
  and blits it as a texture. The only GL drawing is a smoke test.
- **Rows draw** into a CPU frame buffer through `ITool::render`/`render_table`
  (`include/tool_api.h:378-394`).
- **GPU:** compute only: Vulkan SPIR-V and an OpenGL compute path on a
  borrowed context (`src/kernels/kernel_opengl.cpp`). No draw calls, VAOs,
  camera or uniform blocks.
- **Web:** the native host streams RGBA frames over its console (`FRAME`
  verb, `tools/native_console.h`); Turing's `nodus.js` blits them on a WebGL2
  quad and sends input back. No emscripten build.
- **Launch:** `frontend_shell --canvas <CANVAS V4 file>`; a row's settings
  travel as `ROW_STATE`; a row can host a nested canvas.

So the port adds Nodus's first GPU draw path.

## What Studio's Phong is

- Main shader: spectral-analyzer's `csrc/shaders/base_material.vert.glsl`
  (69 lines) and `base_material.frag.glsl` (778 lines, `#version 430 core`),
  the originals the web build translates to GLSL ES. A desktop GL port uses
  the 430 originals directly.
- Inputs: vertex attributes `aPos, aNorm, aMatId, aUv, aGroupId, ...`;
  material tables as samplers (`pbr`, `phong`, `enamel`, `texstack`,
  `thermal_k`); lights as arrays sized by `MAX_LIGHTS`; shadow map array and
  matrices; exposure, calibration and colour matrix.
- Passes: shadow depth (2 layers), opaque, sorted premultiplied glass, then
  the DOF/exposure resolve (`marble_studio_dof.js`).

## The port, as Nodus content

The studio is a **canvas**. Every machine in it (monolights, fresnels,
dimmer pack, sync distributor, camera) is a **table** whose rows come from
its boards (`pcb.py`); cables and radio links are **edges** (`pcb.plan`).
The rendering is rows on a studio table:

| Row | Kind | Owns | Reads |
|---|---|---|---|
| `studio.scene` | data | mesh buffers per machine (triangles, material ids, groups) exported from the machine meshes | machine poses |
| `studio.materials` | data | the PBR/phong/enamel/texstack tables | |
| `studio.lights` | compute | the light records (position, colour, intensity, group, cone) | each light machine's `light`/`light_relative`/`colour_k` columns over edges |
| `studio.camera` | data | eye, target, fov, tilt-shift, exposure | the camera machine's dials |
| `studio.render` | GPU draw | GL context objects: VAOs, FBOs, the 430 programs, shadow array | scene, materials, lights, camera |
| `studio.resolve` | GPU draw | DOF and exposure, writes the row's frame | render's colour and depth |

- `studio.render` creates its GL objects in `initialize`, draws into an FBO
  each tick, and reads back into its frame (`gp_gl_frame_read_rgba8` already
  does the readback). That frame is what the window shows and what the web
  page receives through the existing `FRAME` stream, so native and web show
  the same pixels with no second renderer.
- Lights are not a list a web page edits: each is the output column of the
  light's own table (`flash_pack_law` row for a monolight's flash,
  `tungsten_head` row for a fresnel), so dialing the light at its rear panel
  is the only way to change it.
- Headless (`--offscreen`) needs an EGL context for the render row; that is
  the one host change outside rows.

## Order

1. **Compile the machines' laws to Nodus rows** (`hot_light_boards.py`, the
   flash pack, the sync distributor, the camera shutter) with
   `Turing/tools/build_law_nodus_row.py`, and lower the studio set's plan to
   a machine bench (`build_machine_bench.py`).
2. **Scene export**: write each machine's mesh as a Nodus mesh table file
   (triangles, material ids, groups, emitter groups), plus the material
   tables, from the same graph Studio already exports.
3. **Render row** (C++): GL 3.3/4.3 draw row with the 430 shaders, FBO,
   shadow pass, glass pass, readback. Then the resolve row.
4. **Studio canvas file**: the set's tables, edges and the studio rows,
   launched with `frontend_shell --canvas studio.canvas`; the web page is
   the existing frame stream.
5. Retire the JS Studio's light fixtures and stage programmer once the
   canvas renders the set.

## What blocks it here

Nodus does not configure in this container: it needs vcpkg (SDL3, Eigen3,
harfbuzz) and an OpenGL development package, none present, and no emscripten.
Steps 1 and 2 run here (Turing compiles law rows on Linux). Steps 3 and 4
are C++ that can be written here but only built and run on a machine with
the Nodus toolchain.
