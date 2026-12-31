"""Capture ALL 30 creatures trying to balance under real compiled LLVM physics in a single
group photo, then convert the saved photo to 100-column ASCII using the exact Marble Studio
`ascii-motion-kernels.zip` + `ascii_text_nn.py` (`compiled_score.glyph_scores` + `stream_atlas`)
pipeline.

ZERO Python windows opened: renders purely offscreen to PNG, then runs ASCII conversion.
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

_CREATURE_DIR = Path(__file__).resolve().parent
_ENGINE_TOY = _CREATURE_DIR.parent
if str(_ENGINE_TOY) not in sys.path:
    sys.path.insert(0, str(_ENGINE_TOY))

from creature import anybody, arena_bench, live, momentum_wbc, toys, window

OUT_DIR = _CREATURE_DIR / "arena_results" / "group_photo"
POSES_CACHE = OUT_DIR / "poses_30.npz"


def _look_matrix(eye: np.ndarray, at: np.ndarray, up=(0.0, 1.0, 0.0)) -> np.ndarray:
    z = eye - at
    z = z / np.linalg.norm(z)
    x = np.cross(np.asarray(up, float), z)
    x = x / np.linalg.norm(x)
    y = np.cross(z, x)
    m = np.eye(4, dtype=float)
    m[:3, :3] = np.stack([x, y, z], axis=0)
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def _persp_matrix(fov_rad: float, aspect: float, near: float = 0.05, far: float = 120.0) -> np.ndarray:
    f = 1.0 / math.tan(fov_rad / 2.0)
    return np.array(
        [
            [f / aspect, 0.0, 0.0, 0.0],
            [0.0, f, 0.0, 0.0],
            [0.0, 0.0, (far + near) / (near - far), 2.0 * far * near / (near - far)],
            [0.0, 0.0, -1.0, 0.0],
        ],
        dtype=float,
    )


def _extract_mesh_from_body(body):
    """Extract rest skinning buffers and per-vertex albedo directly from a loaded body."""
    rig = body.rig
    rest = np.array([b[2] for b in rig.bones], dtype=float)
    prims = [p for m in rig.meshes for p in m.primitives]
    pos_list, nrm_list, col_list, bone_list, w_list, face_list = [], [], [], [], [], []
    offset = 0
    for p in prims:
        mat = rig.materials[p.material]
        rgba = mat.get("pbrMetallicRoughness", {}).get("baseColorFactor", (0.72, 0.72, 0.72, 1.0))
        ink = np.clip(np.array(rgba[:3], dtype=float), 0.05, 1.0) ** (1.0 / 2.2)
        pos_list.append(np.asarray(p.positions, dtype=float))
        nrm_list.append(np.asarray(p.normals, dtype=float))
        col_list.append(np.tile(ink, (len(p.positions), 1)))
        bone_list.append(np.asarray(p.joints, dtype=np.int32))
        w_list.append(np.asarray(p.weights, dtype=float))
        face_list.append(np.asarray(p.faces, dtype=np.int32) + offset)
        offset += len(p.positions)
    pos = np.concatenate(pos_list, axis=0)
    nrm = np.concatenate(nrm_list, axis=0)
    col = np.concatenate(col_list, axis=0)
    bones = np.concatenate(bone_list, axis=0)
    weights = np.concatenate(w_list, axis=0)
    faces = np.concatenate(face_list, axis=0)
    low, high = pos.min(axis=0), pos.max(axis=0)
    h_raw = float(high[1])
    w_raw = float(max(high[0] - low[0], high[2] - low[2]))
    scale = 1.45 / max(h_raw, 0.85 * w_raw, 0.05)
    return {
        "rest": rest,
        "pos": pos,
        "nrm": nrm,
        "col": col,
        "bones": bones,
        "weights": weights,
        "faces": faces,
        "scale": scale,
        "high": scale * h_raw,
        "wide": scale * w_raw,
    }


def _skin_mesh(mesh: dict, turns: np.ndarray, places: np.ndarray, spot: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Exact 4-bone linear-blend skinning matching `window.BODY_V`."""
    rest = mesh["rest"]
    scale = mesh["scale"]
    R_all = scale * turns
    t_all = scale * (places - np.einsum("bij,bj->bi", turns, rest))

    pos = mesh["pos"]
    nrm = mesh["nrm"]
    bones = mesh["bones"]
    w = mesh["weights"]

    V = len(pos)
    p_out = np.zeros((V, 3), dtype=float)
    n_out = np.zeros((V, 3), dtype=float)
    for k in range(4):
        bi = np.clip(bones[:, k], 0, len(R_all) - 1)
        wk = w[:, k : k + 1]
        Rk = R_all[bi]
        tk = t_all[bi]
        p_out += wk * (np.einsum("vij,vj->vi", Rk, pos) + tk)
        n_out += wk * np.einsum("vij,vj->vi", Rk, nrm)
    p_out += spot[None, :]
    n_len = np.linalg.norm(n_out, axis=1, keepdims=True)
    n_out = n_out / np.maximum(n_len, 1e-8)
    return p_out, n_out


def _simulate_all_30_balancing(chosen, bodies) -> tuple[list[tuple[np.ndarray, np.ndarray]], list[float]]:
    """Run compiled LLVM physics on all 30 creatures and freeze each at dramatic mid-balance action."""
    t0 = time.perf_counter()
    herd = live.Herd(bodies)
    print(f"[group-photo] Compiled/loaded LLVM Herd of {len(herd)} creatures in {time.perf_counter() - t0:.1f}s", flush=True)

    wbc_person_cfg = momentum_wbc.WBCConfig.from_json(_CREATURE_DIR / "arena_results" / "checkpoints" / "person_wbc.json")
    wbc_ctrls: dict[int, momentum_wbc.MomentumWBC] = {}
    for idx, (name, g, f) in enumerate(chosen):
        if f.stem == "person" and g == 0:
            wbc_ctrls[idx] = momentum_wbc.MomentumWBC(herd[idx], wbc_person_cfg)
        elif f.stem in ("hen", "dog", "horse") and g == 0:
            wbc_ctrls[idx] = momentum_wbc.MomentumWBC(herd[idx])

    # 1. Settle all 30 creatures on the floor
    for _ in range(32):
        for idx, one in enumerate(herd):
            if idx in wbc_ctrls:
                arena_bench.tick_with_controller(one, wbc_ctrls[idx])
            else:
                one.tick()

    # 2. Deliver energetic "Say Cheese!" lateral/diagonal shoves so everyone visibly tilts, crouches, & catches balance!
    rng = np.random.default_rng(2026)
    for idx, (one, (name, g, f)) in enumerate(zip(herd, chosen)):
        if g == 4:  # insects
            mag = float(rng.uniform(0.32, 0.48))
        elif g == 3:  # mechs
            mag = float(rng.uniform(0.55, 0.78))
        elif g == 2:  # house toys (chunkier, need punchy shove to visibly lean/flail!)
            mag = float(rng.uniform(0.58, 0.85))
        else:
            mag = float(rng.uniform(0.52, 0.80))
        # Mostly sideways/diagonal relative to camera so leaning silhouettes read clearly!
        ang = float(rng.choice([-1.0, 1.0]) * rng.uniform(0.95, 2.20))
        v = mag * (one.tall ** 0.5)
        one.shove(v * math.sin(ang), v * math.cos(ang))

    # 3. Capture each creature at peak lively mid-balance action (visibly leaning/counter-swinging, still upright!)
    best_poses: list[tuple[np.ndarray, np.ndarray]] = [None] * len(herd)  # type: ignore
    best_by = [1.0] * len(herd)
    best_drama = [-1.0] * len(herd)
    for tick_i in range(95):
        for idx, one in enumerate(herd):
            if idx in wbc_ctrls:
                arena_bench.tick_with_controller(one, wbc_ctrls[idx])
            else:
                one.tick()
            by = float(one.spans["being"][4])
            ty = float(one.spans["turn"][4])
            tilt = 1.0 - min(by, ty)
            # Peak balance photo moment: visibly leaning (tilt 0.06..0.28) while still upright (min(by,ty) >= 0.70)
            if tick_i >= 14 and min(by, ty) >= 0.70:
                drama = tilt - 0.8 * max(0.0, tilt - 0.24)
                if drama > best_drama[idx]:
                    t_m, p_m = one.pose()
                    best_poses[idx] = (t_m.copy(), p_m.copy())
                    best_by[idx] = min(by, ty)
                    best_drama[idx] = drama

    for idx, one in enumerate(herd):
        if best_poses[idx] is None:
            t_m, p_m = one.pose()
            best_poses[idx] = (t_m.copy(), p_m.copy())
            best_by[idx] = float(min(one.spans["being"][4], one.spans["turn"][4]))

    # Save cached poses so rendering/ASCII iteration is instant (~2s)
    payload = {"being_y": np.array(best_by, dtype=float)}
    for idx, (tm, pm) in enumerate(best_poses):
        payload[f"t_{idx}"] = tm
        payload[f"p_{idx}"] = pm
    np.savez(POSES_CACHE, **payload)
    print(
        f"[group-photo] Shutter click! Saved 30 mid-balance poses -> {POSES_CACHE} "
        f"(upright={sum(y >= 0.70 for y in best_by)}/30, min={min(best_by):.2f}, mean={np.mean(best_by):.2f})",
        flush=True,
    )
    return best_poses, best_by


def capture_group_photo_and_ascii(
    cols: int = 100,
    profile_name: str = "Detailed",
    *,
    reuse_poses: bool = False,
) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    chosen = window.stock()
    print(f"[group-photo] Loading all {len(chosen)} stock creatures...", flush=True)
    bodies = [toys.load(f) if g == 2 else anybody.load(f) for _, g, f in chosen]

    if reuse_poses and POSES_CACHE.is_file():
        z = np.load(POSES_CACHE)
        captured_poses = [(z[f"t_{i}"], z[f"p_{i}"]) for i in range(len(chosen))]
        captured_being_y = z["being_y"].tolist()
        print(f"[group-photo] Loaded cached 30 physics poses from {POSES_CACHE}", flush=True)
    else:
        captured_poses, captured_being_y = _simulate_all_30_balancing(chosen, bodies)

    # Arrange all 30 creatures in a tight, zero-clip 3-row curved studio class-photo formation
    meshes = [_extract_mesh_from_body(b) for b in bodies]
    order = sorted(range(len(chosen)), key=lambda i: meshes[i]["high"])
    rows_idx = [order[0:10], order[10:20], order[20:30]]

    spots = [np.zeros(3, dtype=float) for _ in range(len(chosen))]
    row_z = [+2.50, 0.0, -2.55]
    row_y_riser = [0.0, 0.48, 1.05]  # clear tiered theater bleachers so all 30 silhouettes read cleanly!
    row_span_x = [10.4, 11.2, 11.6]
    for r_i, idxs in enumerate(rows_idx):
        # Uniform clean spacing across `row_span_x[r_i]` so ALL 10 in every row fit 100% inside the frame!
        xs = np.linspace(-0.5 * row_span_x[r_i], +0.5 * row_span_x[r_i], len(idxs))
        for j, i in enumerate(idxs):
            # Subtle concave curve toward camera at the edges
            z_curve = 0.025 * (xs[j] ** 2)
            spots[i] = np.array([float(xs[j]), row_y_riser[r_i], row_z[r_i] + z_curve], dtype=float)

    # Offscreen high-contrast studio render on PURE BLACK backdrop (zero ASCII background noise!)
    # 1600 x 680 -> exact 100 cols x 27 rows at 5x8 cells (fills ~90% of canvas with zero clipping!)
    W, H = 1600, 680
    eye = np.array([0.0, 3.85, 16.2], dtype=float)
    target = np.array([0.0, 1.28, -0.15], dtype=float)
    V = _look_matrix(eye, target)
    P = _persp_matrix(0.36, W / H)
    VP = P @ V

    # Pure black background ensures empty space maps strictly to ' ' (SPACE) in Marble Studio ASCII!
    img = Image.new("RGB", (W, H), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    def _proj_pts(pts: np.ndarray):
        hom = np.concatenate([pts, np.ones((len(pts), 1))], axis=1)
        clip = hom @ VP.T
        w_c = np.maximum(clip[:, 3], 1e-4)
        sx = (0.5 + 0.5 * clip[:, 0] / w_c) * W
        sy = (0.5 - 0.5 * clip[:, 1] / w_c) * H
        cam = (hom @ V.T)[:, 2]
        return sx, sy, cam

    light_dir = np.array([-0.30, 0.80, 0.55], dtype=float)
    light_dir /= np.linalg.norm(light_dir)
    rim_dir = np.array([0.45, 0.50, -0.74], dtype=float)
    rim_dir /= np.linalg.norm(rim_dir)

    all_polys: list[tuple[float, tuple, tuple[int, int, int]]] = []
    min_sx, max_sx, min_sy, max_sy = 1e9, -1e9, 1e9, -1e9
    for idx in range(len(chosen)):
        mesh = meshes[idx]
        turns, places = captured_poses[idx]
        spot = spots[idx]
        p_w, n_w = _skin_mesh(mesh, turns, places, spot)
        faces = mesh["faces"]
        f0, f1, f2 = faces[:, 0], faces[:, 1], faces[:, 2]

        sx, sy, cz = _proj_pts(p_w)
        min_sx = min(min_sx, float(sx.min()))
        max_sx = max(max_sx, float(sx.max()))
        min_sy = min(min_sy, float(sy.min()))
        max_sy = max(max_sy, float(sy.max()))

        v0, v1, v2 = p_w[f0], p_w[f1], p_w[f2]
        fc = (v0 + v1 + v2) / 3.0
        fn = np.cross(v1 - v0, v2 - v0)
        fn_len = np.linalg.norm(fn, axis=1, keepdims=True)
        v_fn = n_w[f0] + n_w[f1] + n_w[f2]
        v_fn /= np.maximum(np.linalg.norm(v_fn, axis=1, keepdims=True), 1e-8)
        fn = np.where(fn_len > 1e-9, fn / np.maximum(fn_len, 1e-9), v_fn)

        view_vec = eye[None, :] - fc
        view_vec /= np.maximum(np.linalg.norm(view_vec, axis=1, keepdims=True), 1e-8)
        ndv = np.sum(fn * view_vec, axis=1)
        vis = ndv > -0.15
        fn_vis = np.where((ndv < 0.0)[:, None], -fn, fn)
        ndv_abs = np.abs(ndv)

        albedo = (mesh["col"][f0] + mesh["col"][f1] + mesh["col"][f2]) / 3.0
        albedo = 0.28 + 0.72 * albedo
        ndotl = np.clip(fn_vis @ light_dir, 0.0, 1.0)
        up_fill = 0.5 + 0.5 * fn_vis[:, 1]
        rim = np.power(np.clip(1.0 - ndv_abs, 0.0, 1.0), 2.0) * (0.50 + 0.50 * np.clip(fn_vis @ rim_dir, 0.0, 1.0))

        rgb = (
            albedo * (0.24 + 0.30 * up_fill[:, None] + 0.92 * ndotl[:, None])
            + rim[:, None] * np.array([[0.60, 0.72, 0.78]])
        )
        rgb_u8 = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)
        depth = (cz[f0] + cz[f1] + cz[f2]) / 3.0

        vis_idxs = np.flatnonzero(vis)
        for k in vis_idxs:
            i0, i1, i2 = int(f0[k]), int(f1[k]), int(f2[k])
            all_polys.append(
                (
                    float(depth[k]),
                    ((float(sx[i0]), float(sy[i0])), (float(sx[i1]), float(sy[i1])), (float(sx[i2]), float(sy[i2]))),
                    (int(rgb_u8[k, 0]), int(rgb_u8[k, 1]), int(rgb_u8[k, 2])),
                )
            )

    all_polys.sort(key=lambda item: item[0])
    for _, pts, color in all_polys:
        draw.polygon(pts, fill=color)

    photo_path = OUT_DIR / "creature_group_photo.png"
    img.save(photo_path)
    print(
        f"[group-photo] Saved 3D physics group photo ({W}x{H}, bounds x=[{min_sx:.0f},{max_sx:.0f}] "
        f"y=[{min_sy:.0f},{max_sy:.0f}]) -> {photo_path}",
        flush=True,
    )

    # Run through our exact Marble Studio ASCII conversion (`ascii-motion-kernels.zip` + `ascii_text_nn.py`)
    _main_et = Path(r"F:\nogodsnomasters\engine_toy")
    if str(_main_et) not in sys.path:
        sys.path.append(str(_main_et))
    import ascii_text_nn as atnn

    # Produce `Printable ASCII` (95-char widest trained charset for fine detail) and `Detailed` (70-char)
    outputs = {}
    for pname in ("Printable ASCII", "Detailed"):
        prof = atnn.load_marble_profile(pname)
        patches_mono, rows, cols_out = atnn.slice_image_to_patches(
            photo_path, cols=cols, cell_w=prof.cell_w, cell_h=prof.cell_h, rgb=False
        )
        scores_mono = patches_mono @ prof.weights + prof.bias
        glyph_ids_mono = np.argmax(scores_mono, axis=1).astype(np.int64)
        lines = atnn.glyph_ids_to_text_lines(glyph_ids_mono, prof.ramp, rows, cols_out)
        slug = pname.lower().replace(" ", "_")
        txt_path = OUT_DIR / f"creature_group_photo_ascii_{cols_out}col_{slug}.txt"
        txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        patches_rgb, r_rgb, c_rgb = atnn.slice_image_to_patches(
            photo_path, cols=cols, cell_w=prof.cell_w, cell_h=prof.cell_h, rgb=True
        )
        scores_rgb = patches_rgb @ prof.weights + prof.bias
        glyph_ids_rgb = np.argmax(scores_rgb, axis=1).astype(np.int64)
        shader_mode = "opengl_stream_atlas"
        try:
            shader_rgb = atnn.render_glyphs_via_stream_atlas_shader(
                glyph_ids_rgb, prof.atlas, rows=r_rgb, cols=c_rgb, cell_w=prof.cell_w, cell_h=prof.cell_h
            )
        except Exception:
            shader_mode = "cpu_exact_stream_atlas"
            ids_3 = glyph_ids_rgb.reshape(r_rgb, c_rgb, 3)
            shader_rgb = np.zeros((r_rgb * prof.cell_h, c_rgb * prof.cell_w, 3), dtype=np.uint8)
            for ch in range(3):
                tiles = prof.atlas[ids_3[:, :, ch]]
                shader_rgb[:, :, ch] = tiles.transpose(0, 2, 1, 3).reshape(r_rgb * prof.cell_h, c_rgb * prof.cell_w)
        png_path = OUT_DIR / f"creature_group_photo_ascii_{cols_out}col_{slug}.png"
        Image.fromarray(shader_rgb).save(png_path)
        outputs[pname] = {
            "txt": str(txt_path),
            "png": str(png_path),
            "rows": rows,
            "cols": cols_out,
            "shader_mode": shader_mode,
        }
        print(f"[group-photo] ASCII ({pname}, {cols_out}x{rows}, {shader_mode}) -> {txt_path}", flush=True)

    # Also run the full 220-glyph 2-stage `Extended refiner` (from client `ascii-motion-kernels.zip`)
    import json
    from zipfile import ZipFile

    with ZipFile(atnn.DEFAULT_KERNEL_ARCHIVE) as zf:
        manifest = json.loads(zf.read("manifest.json"))
        ext = next(p for p in manifest["profiles"] if p["name"] == "Extended refiner")
        ref = ext["refiner"]
        f_dir, r_dir = ext["directory"], ref["directory"]
        enc = np.frombuffer(zf.read(f"{f_dir}/encoder.f64le"), "<f8").reshape(40, 2)
        dec = np.frombuffer(zf.read(f"{f_dir}/decoder.f64le"), "<f8").reshape(2, 30)
        bias = np.frombuffer(zf.read(f"{f_dir}/bias.f64le"), "<f8").reshape(1, 30)
        r_enc = np.frombuffer(zf.read(f"{r_dir}/encoder.f64le"), "<f8").reshape(30, 40, 4)
        r_dec = np.frombuffer(zf.read(f"{r_dir}/decoder.f64le"), "<f8").reshape(30, 4, 16)
        r_bias = np.frombuffer(zf.read(f"{r_dir}/bias.f64le"), "<f8").reshape(30, 16)
        bins = np.frombuffer(zf.read(f"{r_dir}/bins.u8"), "u1").reshape(30, 16)
        ext_atlas = np.frombuffer(zf.read(f"{r_dir}/atlas.u8"), "u1").reshape(-1, 8, 5)
        labels = ref["labels"]

    patches_m, rows_e, cols_e = atnn.slice_image_to_patches(photo_path, cols=cols, cell_w=5, cell_h=8, rgb=False)
    grp_m = ((patches_m @ enc) @ dec + bias).argmax(1)
    ids_m = np.array(
        [int(bins[grp_m[i], int(((patches_m[i : i + 1] @ r_enc[grp_m[i]]) @ r_dec[grp_m[i]] + r_bias[grp_m[i]]).argmax())]) for i in range(len(patches_m))],
        dtype=np.int64,
    )
    ext_lines = ["".join(labels[int(ids_m[r * cols_e + c])]["char"] for c in range(cols_e)) for r in range(rows_e)]
    ext_txt = OUT_DIR / f"creature_group_photo_ascii_{cols_e}col_extended_refiner.txt"
    ext_txt.write_text("\n".join(ext_lines) + "\n", encoding="utf-8")

    # Positive-polarity 109-glyph subset of Extended refiner for un-inverted terminal/chat display
    pos_idx = [i for i, lab in enumerate(labels) if not lab["reversed"]]
    a_pos = (ext_atlas[pos_idx].astype(np.float64) / 255.0).reshape(len(pos_idx), 40)
    w_pos, b_pos = 2.0 * a_pos.T, -(a_pos * a_pos).sum(1)[None, :]
    ids_pos = (patches_m @ w_pos + b_pos).argmax(1)
    pos_lines = ["".join(labels[pos_idx[int(ids_pos[r * cols_e + c])]]["char"] for c in range(cols_e)) for r in range(rows_e)]
    pos_txt = OUT_DIR / f"creature_group_photo_ascii_{cols_e}col_extended_text.txt"
    pos_txt.write_text("\n".join(pos_lines) + "\n", encoding="utf-8")

    patches_r, rr_e, cc_e = atnn.slice_image_to_patches(photo_path, cols=cols, cell_w=5, cell_h=8, rgb=True)
    grp_r = ((patches_r @ enc) @ dec + bias).argmax(1)
    ids_r = np.array(
        [int(bins[grp_r[i], int(((patches_r[i : i + 1] @ r_enc[grp_r[i]]) @ r_dec[grp_r[i]] + r_bias[grp_r[i]]).argmax())]) for i in range(len(patches_r))],
        dtype=np.int64,
    )
    ext_rgb = atnn.render_glyphs_via_stream_atlas_shader(ids_r, ext_atlas, rows=rr_e, cols=cc_e, cell_w=5, cell_h=8)
    ext_png = OUT_DIR / f"creature_group_photo_ascii_{cols_e}col_extended_refiner.png"
    Image.fromarray(ext_rgb).save(ext_png)
    outputs["Extended refiner"] = {
        "txt": str(ext_txt),
        "txt_terminal": str(pos_txt),
        "png": str(ext_png),
        "rows": rows_e,
        "cols": cols_e,
        "glyphs": len(labels),
        "shader_mode": "opengl_stream_atlas",
    }

    return {
        "creatures": len(chosen),
        "upright_count": sum(1 for y in captured_being_y if y >= 0.70),
        "min_being_y": round(float(min(captured_being_y)), 3),
        "mean_being_y": round(float(np.mean(captured_being_y)), 3),
        "photo_path": str(photo_path),
        "outputs": outputs,
        "row_roster": [[chosen[i][0] for i in r] for r in rows_idx],
    }


if __name__ == "__main__":
    reuse = "--reuse" in sys.argv
    res = capture_group_photo_and_ascii(cols=100, profile_name="Detailed", reuse_poses=reuse)
    print("[group-photo] Summary:", res, flush=True)
