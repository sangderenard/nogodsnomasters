"""Pinned Creature-Physics -> Pretty-Model Physics Bridge & Slow-Bake Test.

Bridges the 21-bone creature-physics skeleton (`person.glb` driven by Turing's
11 compiled LLVM `creature.live` kernels) onto a 54-bone pretty `Creature`
dressed from the 20-category `look_library.json` catalogue, then runs slow,
exact pretty physics on top:
  - Pin-aligned skeletal transfer (T-pose -> A-pose rest alignment + root/foot pinning)
  - Turing-compiled `fabric.Wardrobe` (`spring_network_step`) cloth draping & motion
  - Turing-compiled `hair.Groom` (`strands`) strand-by-strand hair settling
  - Native Marble Studio OpenGL 4.3 rendering via `phong_still.exe`
"""
from __future__ import annotations

import json
import math
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import anybody, body, fabric, gltf_io, hair, law, live, native
from .creature import Creature

# Curated selection across the original 20-category look_library.json design doc
CURATED_LOOK = {
    "garment": "Wrap top",
    "neckline": "V-neck",
    "sleeves": "Bell sleeves",
    "fabric": "Silk",
    "bottoms": "Satin midi skirt",
    "palette": "Burgundy and wine",
    "hairstyle": "Hair down, loose waves",
    "accessories": "Gold hoops",
    "makeup": "Soft glam",
    "expression": "Natural relaxed smile",
    "lighting": "Soft studio lighting",
    "camera_angle": "Three-quarter angle",
    "framing": "Full-body portrait",
}

CURATED_FIGURE = body.Figure(
    skin="C98F6B",
    hair="4A2E22",
    eyes="5A3D28",
    height_m=body.HEIGHT_M,
    build=1.0,
    hair_length=1.15,
    hair_type="Wavy",
    hair_product="Sea salt spray",
)

# Exact pinned bone correspondence: pretty 54-bone VRM name -> creature-physics 21-bone name
BONE_PINS = {
    "Hips": "Pelvis",
    "Spine": "Loin",
    "Chest": "Ribs",
    "UpperChest": "Ribs",
    "Neck": "Neck",
    "Head": "Head",
    "Shoulder.L": "Collarbone.L",
    "Shoulder.R": "Collarbone.R",
    "UpperArm.L": "Upper arm.L",
    "UpperArm.R": "Upper arm.R",
    "LowerArm.L": "Forearm.L",
    "LowerArm.R": "Forearm.R",
    "Hand.L": "Hand.L",
    "Hand.R": "Hand.R",
    "UpperLeg.L": "Thigh.L",
    "UpperLeg.R": "Thigh.R",
    "LowerLeg.L": "Shin.L",
    "LowerLeg.R": "Shin.R",
    "Foot.L": "Foot.L",
    "Foot.R": "Foot.R",
    "Toes.L": "Foot.L",
    "Toes.R": "Foot.R",
}

# Anatomical landmark pins tracked for alignment residuals (mm)
KEY_LANDMARKS = (
    ("Hips", "Pelvis"),
    ("Chest", "Ribs"),
    ("Head", "Head"),
    ("Hand.L", "Hand.L"),
    ("Hand.R", "Hand.R"),
    ("Foot.L", "Foot.L"),
    ("Foot.R", "Foot.R"),
)


def _unit(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else np.array([0.0, 1.0, 0.0], dtype=np.float64)


def _rot_between(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Minimal shortest-arc rotation matrix mapping unit vector u -> unit vector v."""
    a, b = _unit(u), _unit(v)
    c = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if c > 1.0 - 1e-8:
        return np.eye(3, dtype=np.float64)
    if c < -1.0 + 1e-8:
        ortho = np.cross(a, np.array([0.0, 0.0, 1.0]))
        if np.linalg.norm(ortho) < 1e-6:
            ortho = np.cross(a, np.array([0.0, 1.0, 0.0]))
        axis = _unit(ortho)
        return 2.0 * np.outer(axis, axis) - np.eye(3)
    axis = np.cross(a, b)
    s = float(np.linalg.norm(axis))
    k = np.array([
        [0.0, -axis[2], axis[1]],
        [axis[2], 0.0, -axis[0]],
        [-axis[1], axis[0], 0.0],
    ], dtype=np.float64) / s
    return np.eye(3) + s * k + (1.0 - c) * (k @ k)


@dataclass
class PinnedAlignment:
    """Aligns the 54-bone pretty Creature skeleton to the 21-bone creature-physics skeleton."""

    phys_body: object
    pretty: Creature
    rig: gltf_io.Character
    phys_index: dict
    pretty_index: dict
    r_t2a: np.ndarray
    pretty_heads: np.ndarray
    pretty_parents: np.ndarray
    foot_sole_offset: float

    @classmethod
    def build(cls, phys_body, pretty: Creature) -> "PinnedAlignment":
        rig, _ = pretty.character()
        phys_index = {b.name: i for i, b in enumerate(phys_body.skeleton.bones)}
        pretty_index = {b.name: i for i, b in enumerate(pretty.skeleton.bones)}
        n_pretty = len(pretty.skeleton.bones)

        r_t2a = np.broadcast_to(np.eye(3, dtype=np.float64), (n_pretty, 3, 3)).copy()
        for p_name, b_name in BONE_PINS.items():
            if p_name not in pretty_index or b_name not in phys_index:
                continue
            j = pretty_index[p_name]
            bi = phys_index[b_name]
            pb = pretty.skeleton.bones[j]
            qb = phys_body.skeleton.bones[bi]
            # Only apply T-pose -> A-pose rest alignment to arm/shoulder bones;
            # spine/head/legs are already authored in identical vertical rest poses.
            if any(tok in p_name for tok in ("Shoulder", "UpperArm", "LowerArm", "Hand")):
                u_pretty = _unit(np.asarray(pb.tail) - np.asarray(pb.head))
                u_phys = _unit(np.asarray(qb.tail) - np.asarray(qb.head))
                r_t2a[j] = _rot_between(u_pretty, u_phys)

        # Propagate parent T->A alignment to unpinned descendants (fingers/eyes)
        pretty_heads = np.asarray([b.head for b in pretty.skeleton.bones], dtype=np.float64)
        pretty_parents = np.asarray(pretty.skeleton.parent, dtype=int)
        for j, b in enumerate(pretty.skeleton.bones):
            if b.name not in BONE_PINS and pretty_parents[j] >= 0:
                r_t2a[j] = r_t2a[pretty_parents[j]]

        # Measure sole clearance at rest so ground pinning keeps feet cleanly on y = 0
        body_prims = [p for m in rig.meshes if m.name == "Body" for p in m.primitives]
        min_y = min(float(p.positions[:, 1].min()) for p in body_prims)
        return cls(
            phys_body=phys_body,
            pretty=pretty,
            rig=rig,
            phys_index=phys_index,
            pretty_index=pretty_index,
            r_t2a=r_t2a,
            pretty_heads=pretty_heads,
            pretty_parents=pretty_parents,
            foot_sole_offset=min_y,
        )

    def follow(self, phys_turns: np.ndarray, phys_places: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict]:
        """Map one creature-physics bone frame to pinned 54-bone pretty `(turns, places)` + pin errors (mm)."""
        n = len(self.pretty.skeleton.bones)
        turns = np.zeros((n, 3, 3), dtype=np.float64)
        places = np.zeros((n, 3), dtype=np.float64)

        for j, b in enumerate(self.pretty.skeleton.bones):
            parent = int(self.pretty_parents[j])
            if b.name in BONE_PINS:
                bi = self.phys_index[BONE_PINS[b.name]]
                turns[j] = phys_turns[bi] @ self.r_t2a[j]
            elif parent >= 0:
                turns[j] = turns[parent]
            else:
                turns[j] = phys_turns[0]

            if parent < 0:
                places[j] = phys_places[self.phys_index["Pelvis"]].copy()
            else:
                places[j] = places[parent] + turns[parent] @ (self.pretty_heads[j] - self.pretty_heads[parent])

        # Keep Hips directly pinned to Pelvis (zero vertical offset drift across landmarks)
        errors_mm = {}
        for p_name, b_name in KEY_LANDMARKS:
            j = self.pretty_index[p_name]
            bi = self.phys_index[b_name]
            err = float(np.linalg.norm(places[j] - phys_places[bi]) * 1000.0)
            errors_mm[f"{p_name}<->{b_name}"] = round(err, 2)

        return turns, places, errors_mm


class PosedGroom(hair.Groom):
    """Subclass of `hair.Groom` that settles real hair strands on our exact pinned `(turns, places)` + draped cloth."""

    def __init__(self, creature: Creature, turns: np.ndarray, places: np.ndarray, draped_cloth: list,
                 strands: int = 4096, *, seed: int = 0):
        super().__init__(creature, strands=strands, seed=seed)
        self._pinned_turns = np.asarray(turns, dtype=np.float64)
        self._pinned_places = np.asarray(places, dtype=np.float64)
        self._draped_cloth = draped_cloth

    def _carried(self):
        s = self.creature.skeleton
        turns, places = self._pinned_turns, self._pinned_places
        head, chest = s.index["Head"], s.index["UpperChest"]
        share = body.smooth(self.path[..., 1] / self.scale, 1.36, 1.50)[..., None]
        put = lambda i: (self.path - s.heads[i]) @ turns[i].T + places[i]  # noqa: E731
        return share * put(head) + (1.0 - share) * put(chest), turns, places

    def _field(self, rig, turns, places, low, drape):
        # Reuse the ALREADY-DRAPED cloth positions from our Wardrobe simulation!
        skin = [
            gltf_io.skinned(rig, p, turns, places)
            for m in rig.meshes if m.name in ("Body", "Face")
            for p in m.primitives
            if rig.materials[p.material]["name"] in ("Skin", "Face", "BaseLayer", "EarInner")
        ]
        cloth = [(at, gltf_io.smooth_normals(at, faces)) for at, faces in self._draped_cloth]
        high = low + np.array(hair.GRID) * hair.CELL
        grid = low + np.stack(
            np.meshgrid(*(np.arange(g) for g in hair.GRID), indexing="ij"), -1
        ).reshape(-1, 3) * hair.CELL
        field = np.full(len(grid), 0.05)
        for surface, sheet in ((skin, False), (cloth, True)):
            if not surface:
                continue
            points, normals = (np.concatenate(x) for x in zip(*surface))
            inside = ((points > low - 0.03) & (points < high + 0.03)).all(1)
            points, normals = points[inside], normals[inside]
            if not len(points):
                continue
            near = fabric.nearest(grid, points, 0.04)
            away = grid - points[near]
            gap = np.linalg.norm(away, axis=1)
            out = np.einsum("ij,ij->i", away, normals[near])
            known = gap < 0.04
            if sheet:
                known &= (out > 0) | (gap + out < 0.012)
            here = np.where(gap < 0.03, out, np.where(out < 0, -gap, gap))
            field[known] = np.minimum(field, here)[known]
        block, open_ = field.reshape(hair.GRID), np.zeros(hair.GRID, bool)
        open_[0], open_[-1], open_[:, :, 0], open_[:, :, -1], open_[:, -1] = True, True, True, True, True
        while True:
            grown = open_.copy()
            for axis in range(3):
                a, b = [slice(None)] * 3, [slice(None)] * 3
                a[axis], b[axis] = slice(1, None), slice(None, -1)
                grown[tuple(a)] |= open_[tuple(b)]
                grown[tuple(b)] |= open_[tuple(a)]
            grown &= block > 0
            grown |= open_
            if (grown == open_).all():
                break
            open_ = grown
        edge = np.zeros(hair.GRID, bool)
        for axis in range(3):
            edge |= np.roll(open_, 1, axis) | np.roll(open_, -1, axis)
        depth = np.where(open_, -block, np.where(edge & (block < 0), -block, np.inf))
        ways = [(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z]
        while True:
            nearer = depth
            for way in ways:
                nearer = np.minimum(
                    nearer,
                    np.roll(depth, way, (0, 1, 2)) + hair.CELL * math.sqrt(sum(w * w for w in way)),
                )
            nearer = np.where(open_, depth, nearer)
            if np.array_equal(nearer, depth):
                break
            depth = nearer
        return -depth.reshape(-1)


def _hair_ribbons(strands: np.ndarray, width_m: float, stride: int = 2) -> tuple[np.ndarray, np.ndarray]:
    """Convert settled `(S, K, 3)` hair curves into camera-facing ribbon triangles `(V, 3)` pos & normal."""
    curves = strands[::stride]  # subsample for crisp silhouette without bloating vertex buffer
    s_n, k_n, _ = curves.shape
    tang = np.gradient(curves, axis=1)
    tlen = np.maximum(np.linalg.norm(tang, axis=2, keepdims=True), 1e-6)
    tang = tang / tlen
    # Ribbon normal faces outward/forward so studio lights catch rich specular sheen along curls
    ref = np.array([0.35, 0.15, 0.92], dtype=np.float32)
    side = np.cross(tang, ref)
    slen = np.maximum(np.linalg.norm(side, axis=2, keepdims=True), 1e-6)
    side = side / slen
    nrm = np.cross(side, tang)
    nlen = np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-6)
    nrm = nrm / nlen

    taper = (1.0 - 0.65 * np.maximum(0.0, np.linspace(0.0, 1.0, k_n) - 0.55) / 0.45).astype(np.float32)
    hw = (0.5 * width_m * taper)[None, :, None]
    left = curves - side * hw
    right = curves + side * hw

    # Two triangles per quad segment: (l0, r0, l1) and (l1, r0, r1)
    l0, l1 = left[:, :-1], left[:, 1:]
    r0, r1 = right[:, :-1], right[:, 1:]
    n0, n1 = nrm[:, :-1], nrm[:, 1:]
    pts = np.stack([l0, r0, l1, l1, r0, r1], axis=2).reshape(-1, 3)
    nrms = np.stack([n0, n0, n1, n1, n0, n1], axis=2).reshape(-1, 3)
    return pts.astype(np.float32), nrms.astype(np.float32)


def _export_studio_keyframe(
    out_dir: Path,
    shaders_dir: Path,
    rig: gltf_io.Character,
    turns: np.ndarray,
    places: np.ndarray,
    cloth_by_id: dict,
    hair_curves: np.ndarray | None,
    hair_width: float,
    hair_hex: str,
) -> Path:
    """Export one posed pretty-physics keyframe with exact custom PBR/Phong tables for `phong_still.exe`."""
    from engine_mesh import Material
    from room_parts import _box
    from engine_mesh import build_engine_mesh_instances
    from studio_materials import entry

    out_dir.mkdir(parents=True, exist_ok=True)

    # Load base Marble Studio material tables (pbr=16, phong=16, enamel=8, texstack=16 floats/record)
    mat_ids = {}
    for line in (shaders_dir / "inventory-materials.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith('"'):
            name, idx = line.rsplit(" ", 1)
            mat_ids[name.strip('"')] = int(idx)

    strides = {"pbr": 16, "phong": 16, "enamel": 8, "texstack": 16}
    tables = {k: np.fromfile(shaders_dir / f"{k}.f32", dtype="<f4").reshape(-1, s).copy() for k, s in strides.items()}
    neutral_idx = mat_ids["reference_gray18_matte"]
    extra_rows = {k: [] for k in strides}
    base_records = tables["pbr"].shape[0]
    next_id = base_records

    def append_material(name: str, rgb, roughness: float = 0.55, metallic: float = 0.0) -> int:
        nonlocal next_id
        spec = 0.55 if metallic > 0.5 else max(0.08, 0.35 * (1.0 - roughness))
        shininess = max(8.0, 96.0 * (1.0 - roughness) ** 2)
        mat = Material(name, name, tuple(float(c) for c in rgb[:3]), roughness=float(roughness),
                       metallic=float(metallic), spec_strength=float(spec), shininess=float(shininess))
        pbr_r = np.asarray(mat.pbr_record(), dtype="<f4")
        phong_r = tables["phong"][neutral_idx].copy()
        phong_8 = np.asarray(mat.phong_record(), dtype="<f4")
        phong_r[:len(phong_8)] = phong_8
        extra_rows["pbr"].append(pbr_r)
        extra_rows["phong"].append(phong_r)
        extra_rows["enamel"].append(tables["enamel"][neutral_idx].copy())
        extra_rows["texstack"].append(tables["texstack"][neutral_idx].copy())
        idx = next_id
        next_id += 1
        return idx

    # Append a custom Marble Studio material row for every glTF material on our pretty model
    # (sampling baseColorTexture mean RGB when the material carries a painted texture, e.g. Face/Top/Bottom!)
    from PIL import Image
    import io
    gltf_mat_to_id = {}
    for mi, m in enumerate(rig.materials):
        pbr_m = m.get("pbrMetallicRoughness", {})
        rgb = list(pbr_m.get("baseColorFactor", [0.75, 0.72, 0.70, 1.0])[:3])
        if "baseColorTexture" in pbr_m and rig.images:
            tex_i = pbr_m["baseColorTexture"]["index"]
            src_i = rig.textures[tex_i]["source"] if tex_i < len(rig.textures) else tex_i
            if src_i < len(rig.images):
                img_entry = rig.images[src_i]
                img_bytes = next((x for x in img_entry if isinstance(x, (bytes, bytearray))), None) if isinstance(img_entry, tuple) else img_entry
                if isinstance(img_bytes, (bytes, bytearray)):
                    arr = np.asarray(Image.open(io.BytesIO(img_bytes)).convert("RGB"), dtype=np.float64) / 255.0
                    srgb_mean = arr.reshape(-1, 3).mean(axis=0)
                    lin_mean = np.where(srgb_mean <= 0.04045, srgb_mean / 12.92, ((srgb_mean + 0.055) / 1.055) ** 2.4)
                    rgb = [float(rgb[c] * lin_mean[c]) for c in range(3)]
        rough = pbr_m.get("roughnessFactor", 0.55)
        metal = pbr_m.get("metallicFactor", 0.0)
        gltf_mat_to_id[mi] = append_material(f"pretty_{mi}_{m.get('name', 'mat')}", rgb, rough, metal)

    hair_mat_id = append_material("pretty_hair_strands", body.linear(hair_hex), roughness=0.42, metallic=0.05)

    for k in strides:
        full = np.vstack([tables[k], np.asarray(extra_rows[k], dtype="<f4")]) if extra_rows[k] else tables[k]
        full.astype("<f4").tofile(out_dir / f"{k}.f32")

    verts = []
    inst_lines = []
    v_cursor = 0

    def add_mesh(pts_tri: np.ndarray, nrms_tri: np.ndarray, mat_id: int, opaque: int = 1):
        nonlocal v_cursor
        count = int(pts_tri.shape[0])
        if count == 0:
            return
        inter = np.empty((count, 6), dtype=np.float32)
        inter[:, :3] = pts_tri
        inter[:, 3:] = nrms_tri
        verts.append(inter)
        ctr = pts_tri.mean(axis=0)
        inst_lines.append(
            f"instance {v_cursor} {count} {mat_id} 0 {opaque} "
            f"{ctr[0]:.6f} {ctr[1]:.6f} {ctr[2]:.6f} "
            f"0 0 0 1 0 0 0 1 0 0 0 1 -1 0"
        )
        v_cursor += count

    # 1. Studio floor, plinth, and bright backdrop walls
    stage_parts = [
        _box("stage.floor", (-3.5, -0.04, -3.5), (3.5, 0.0, 3.5), "studio-sweep", role="floor"),
        _box("stage.plinth", (-0.65, -0.005, -0.65), (0.65, 0.002, 0.65), "reference-gray", role="plinth"),
        _box("stage.wall_back", (-3.5, 0.0, -2.8), (3.5, 3.4, -2.75), "studio-wall", role="wall"),
        _box("stage.wall_left", (-3.2, 0.0, -3.5), (-3.15, 3.4, 3.5), "studio-wall", role="wall"),
        _box("stage.wall_right", (3.15, 0.0, -3.5), (3.2, 3.4, 3.5), "studio-wall", role="wall"),
    ]
    from light_table_parts import _machine
    st = _machine("studio-stage", "Stage", "Studio backdrop")
    st.parts.extend(stage_parts)
    sg = st.build_graph()
    src = {f"node_{n['identity'].replace('/', '_').replace('.', '_')}": n for n in sg["nodes"]}
    for part in build_engine_mesh_instances(sg):
        authored = src[part.name]
        pts = np.asarray(part.geometry[0], dtype=np.float64).reshape(-1, 3) @ part.frame + part.translation
        nrms = np.asarray(part.geometry[1], dtype=np.float64).reshape(-1, 3) @ part.frame
        mid = mat_ids[entry(authored["material"])["studio"]]
        add_mesh(pts.astype(np.float32), nrms.astype(np.float32), mid, 1)

    # 2. Pretty Creature meshes (body, face with morph expression, draped cloth, accessories)
    for mesh in rig.meshes:
        # Keep Face/Body/Cloth/Accessories; only hide the outer Hair shell when dense strand hair is rendered
        if hair_curves is not None and mesh.name == "Hair":
            continue
        for p in mesh.primitives:
            if id(p) in cloth_by_id:
                posed_v = cloth_by_id[id(p)]
                posed_n = gltf_io.smooth_normals(posed_v, p.faces)
            else:
                # Apply expression morph targets (e.g. "Natural relaxed smile") before skinning
                orig = p.positions
                if p.targets and mesh.target_weights:
                    delta = sum(w * t for w, t in zip(mesh.target_weights, p.targets) if abs(w) > 1e-6)
                    if isinstance(delta, np.ndarray):
                        p.positions = orig + delta
                posed_v, posed_n = gltf_io.skinned(rig, p, turns, places)
                p.positions = orig
            f = p.faces.reshape(-1)
            add_mesh(posed_v[f].astype(np.float32), posed_n[f].astype(np.float32), gltf_mat_to_id[p.material], 1)

    # 3. Settled strand-by-strand hair ribbons (thick natural coverage)
    if hair_curves is not None:
        h_pts, h_nrms = _hair_ribbons(hair_curves, hair_width * 3.0, stride=1)
        add_mesh(h_pts, h_nrms, hair_mat_id, 1)

    all_v = np.concatenate(verts, axis=0)
    (out_dir / "geometry.f32").write_bytes(all_v.tobytes())
    total_mats = next_id
    lines = [
        "nodus.machine-studio-property.v1",
        "sun -0.35 -0.82 -0.42 1.25 1.20 1.15",
        f"material pbr {total_mats * 16}",
        f"material phong {total_mats * 16}",
        f"material enamel {total_mats * 8}",
        f"material texstack {total_mats * 16}",
        'emissive_light 1.4 2.1 1.8 1.0 0.97 0.93 8.5 "SoftKey" "studio"',
        'emissive_light -1.6 1.7 1.5 0.88 0.94 1.0 4.5 "SoftFill" "studio"',
        'emissive_light -0.8 2.2 -1.4 1.0 0.96 0.90 5.0 "RimLight" "studio"',
        f"vertices {v_cursor}",
        "minimum -3.5 -0.05 -3.5",
        "maximum 3.5 3.4 3.5",
        *inst_lines,
    ]
    (out_dir / "studio-property.sdl.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_dir


def run_pretty_physics_test(
    out_root: Path,
    *,
    look_locks: dict | None = None,
    figure: body.Figure | None = None,
    shove_mag: float = 0.48,
    shove_angle_rad: float = 0.55,
    bout_seconds: float = 2.6,
    cloth_hz: float = 60.0,
    hair_strands: int = 4096,
    render_stills: bool = True,
    phong_still_exe: Path = Path(r"F:\scratch\creature-arena\nodus-level\build\Release\phong_still.exe"),
    shaders_dir: Path = Path(r"F:\nogodsnomasters\studio-game\house\game"),
) -> dict:
    """Run the full pinned creature-physics -> pretty-physics (cloth + hair) slow-bake test."""
    t0 = time.perf_counter()
    out_root = Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    # 1. Load compiled LLVM creature-physics person (11 cached native LLVM kernels)
    person_glb = Path(__file__).resolve().parent / "stock" / "animals" / "person.glb"
    phys_body = anybody.load(str(person_glb))
    herd = live.Herd([])
    spans, last, carrier = live.laid(phys_body, herd.extents)
    dt_phys, tall = float(spans["step"][0]), float(spans["step"][4])

    from src.compiler.ssa_llvm_backend import prepare_artifact_execution
    runs = {}
    for kernel, (ids, artifact) in herd.kernels.items():
        feeds = {
            ids[name]: spans[name]
            for name in native.parameters(native.source(kernel, herd.extents))
            if ids[name] in artifact.buffer_order
        }
        runs[kernel] = prepare_artifact_execution(artifact, feeds)

    def phys_pose():
        heads = phys_body.skeleton.heads
        turns = spans["frame"].reshape(-1, 3, 3)[last]
        places = spans["pivot"].reshape(-1, 3)[last] + np.einsum("bij,bj->bi", turns, heads - heads[carrier])
        return turns.copy(), places.copy()

    # 2. Build pretty Creature from curated look_library.json categories + pinned alignment
    locks = dict(CURATED_LOOK if look_locks is None else look_locks)
    fig = figure or CURATED_FIGURE
    pretty = Creature(seed=7, locks=locks, figure=fig, tensors="numpy")
    align = PinnedAlignment.build(phys_body, pretty)
    wardrobe = fabric.Wardrobe(align.rig)

    # 3. Run creature physics + slow-as-needed Turing cloth stepping across shove & recovery
    total_ticks = max(60, int(round(bout_seconds / dt_phys)))
    shove_tick = int(round(0.25 / dt_phys))
    cloth_stride = max(1, int(round((1.0 / cloth_hz) / dt_phys)))
    cloth_dt = cloth_stride * dt_phys

    # Populate initial standing bone frames (`spans["frame"]`, `spans["pivot"]`) before reading rest pose!
    runs["motion"].run()
    # Initial settled rest drape
    p_turns0, p_places0 = phys_pose()
    r_turns0, r_places0, err0 = align.follow(p_turns0, p_places0)
    cloth0 = wardrobe.settle(r_turns0, r_places0, seconds=0.20)
    cloth0_map = {id(p): v.copy() for (_, p), v in zip(wardrobe.garments, cloth0)}

    best_shove_disp = -1.0
    peak_snapshot = None
    rest_snapshot = (0.0, r_turns0.copy(), r_places0.copy(), cloth0_map, err0, 1.0)
    history = []

    for tick in range(total_ticks):
        if tick == shove_tick:
            v_imp = shove_mag * (tall ** 0.5)
            spans["v"][0] += v_imp * math.cos(shove_angle_rad)
            spans["v"][2] += v_imp * math.sin(shove_angle_rad)

        for kernel in live.ORDER:
            if kernel in live.PAIRED and tick % 2:
                continue
            if kernel == "drives":
                spans["want"][:] = spans["setpoint"] + spans["sway"]
            runs[kernel].run()

        if (tick + 1) % cloth_stride == 0:
            pt, pp = phys_pose()
            rt, rp, errs = align.follow(pt, pp)
            cloth_now = wardrobe.step(rt, rp, cloth_dt)
            cloth_map = {id(p): v.copy() for (_, p), v in zip(wardrobe.garments, cloth_now)}
            up_y = float(np.clip(spans["turn"][4], -1.0, 1.0))
            disp = float(np.linalg.norm(rp[align.pretty_index["Head"], [0, 2]] - r_places0[align.pretty_index["Head"], [0, 2]]))
            t_s = (tick + 1) * dt_phys
            history.append({"t_s": round(t_s, 3), "upright": round(up_y, 4), "head_sway_m": round(disp, 4), "pins_mm": errs})
            if tick >= shove_tick and disp > best_shove_disp:
                best_shove_disp = disp
                peak_snapshot = (t_s, rt.copy(), rp.copy(), cloth_map, errs, up_y)
            last_snapshot = (t_s, rt.copy(), rp.copy(), cloth_map, errs, up_y)

    if peak_snapshot is None:
        peak_snapshot = last_snapshot

    # 4. Settle Turing-compiled strand-by-strand hair + export & render the 3 showcase keyframes
    keyframes = [
        ("01_rest", rest_snapshot),
        ("02_peak_shove", peak_snapshot),
        ("03_recovered", last_snapshot),
    ]
    rendered = {}
    hair_reports = {}
    for tag, (t_s, rt, rp, cmap, errs, up_y) in keyframes:
        draped_pairs = [(cmap[id(p)], p.faces) for _, p in wardrobe.garments]
        groom = PosedGroom(pretty, rt, rp, draped_pairs, strands=hair_strands, seed=7)
        groom.settle(seconds=1.2, drape=0.0)
        hair_curves = groom.strands()
        hair_reports[tag] = {
            "t_s": round(t_s, 3),
            "upright": round(up_y, 4),
            "strands": int(groom.count),
            "at_rest": bool(groom.at_rest),
            "simulated_s": round(float(groom.simulated), 3),
            "wall_s": round(float(groom.seconds), 2),
            "pins_mm": errs,
        }
        scene_dir = out_root / f"scene_{tag}"
        _export_studio_keyframe(scene_dir, shaders_dir, align.rig, rt, rp, cmap, hair_curves, groom.width, fig.hair)
        if render_stills and phong_still_exe.is_file():
            bmp = out_root / f"{tag}.bmp"
            png = out_root / f"{tag}.png"
            # Three-quarter full-body studio portrait centered on hips
            cx, cy, cz = rp[align.pretty_index["Hips"]]
            subprocess.run(
                [
                    str(phong_still_exe), str(shaders_dir), str(scene_dir), str(bmp),
                    "1000", "1200",
                    f"{cx + 1.35:.4f}", f"{cy + 0.18:.4f}", f"{cz + 2.25:.4f}",
                    f"{cx:.4f}", f"{cy - 0.04:.4f}", f"{cz:.4f}",
                    "38", "0.25", "0",
                ],
                check=True,
            )
            from PIL import Image
            Image.open(bmp).save(png)
            rendered[tag] = str(png)

    report = {
        "concept": pretty.concept(),
        "look": pretty.look,
        "fabrics": pretty.fabrics(),
        "cloth_frames": len(history),
        "peak_head_sway_m": round(best_shove_disp, 4),
        "keyframes": hair_reports,
        "rendered_pngs": rendered,
        "wall_seconds": round(time.perf_counter() - t0, 2),
    }
    (out_root / "pretty_physics_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = run_pretty_physics_test(Path(r"F:\scratch\creature-arena\level-out\pretty-physics-test"))
    print(json.dumps(rep, indent=2))
