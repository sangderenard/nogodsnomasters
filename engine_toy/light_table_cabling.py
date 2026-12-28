"""Routed five-volt light-table leads in the existing Machine electrical graph.

The route is a uniform inextensible cable's catenary, lying on its support
where it reaches it. Its
sampled length, rather than endpoint distance, is the copper length supplied
to electrical_hardware.build_cable. The programmer/supply/load circuit must
still connect these declared terminals before any laser gain is derived from
voltage or current.
"""

from __future__ import annotations

import math
import os

import numpy as np

import graph_physics  # puts turing on sys.path
from src.common.tensors.abstraction import AbstractTensor

from assembly_ports import PartPort
from electrical_hardware import build_cable
from hardware_catalogue import flexible_power
from hardware_construction import authored, route_length_m


def _bisect(f, lo, hi, *, steps=200):
    """The root of f between lo and hi, where f changes sign."""
    flo = f(lo)
    for _ in range(steps):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if (fm < 0) == (flo < 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _catenary_parameter(span, height, length):
    """The catenary parameter a (horizontal tension over weight per length) of
    a cable `length` long hung across a horizontal `span` with a `height`
    difference: sqrt(L^2 - h^2) = 2 a sinh(span / 2a)."""
    want = math.sqrt(length * length - height * height)
    # in u = span / 2a: sinh(u) / u = want / span, increasing in u from 1
    ratio = want / span
    hi = 1.0
    while math.sinh(hi) / hi < ratio:
        hi *= 2.0
    u = _bisect(lambda u: math.sinh(u) / u - ratio, 1e-12, hi)
    return span / (2.0 * u)


def relaxed_cable_route(a, b, *, slack_fraction=0.12, samples=24, floor_y=None, boxes=()):
    """Return a hanging cable's centreline between two terminals, its length
    the chord's plus the authored slack.

    The cable is uniform, flexible and inextensible, so it hangs as a
    catenary in the vertical plane through its ends: its parameter comes from
    the span, the height difference and the length, and its lowest point
    lies toward the lower end. With a support surface (`floor_y`) the cable
    that would hang below it lies on it instead: two catenary arcs, each
    meeting the surface level at its touchdown, and the length between them
    lying straight along the span; when there is more cable than dropping
    straight down and running straight across takes, that floor run bows
    sideways on the surface (a circular arc). Ends on one vertical line hang
    as a fold. Points are evenly spaced along the cable, and the curve is
    solved for the length that makes the sampled polyline itself the
    authored length, so the electrical and the drawn route agree exactly.

    `boxes` are obstacles, each an axis-aligned box (lo xyz, hi xyz): a
    machine's case, a plug standing off a panel. When the hanging route runs
    through one, the cable drapes instead (`drape_cable`): it is relaxed
    under gravity from that route with its links' lengths held, kept out of
    every box and above the support.
    """
    a, b = tuple(float(v) for v in a), tuple(float(v) for v in b)
    if len(a) != 3 or len(b) != 3 or not all(map(math.isfinite, a + b)):
        raise ValueError("Cable endpoints need finite XYZ metres")
    if not math.isfinite(slack_fraction) or not 0 <= slack_fraction <= 1:
        raise ValueError("Cable slack fraction must be 0..1")
    if isinstance(samples, bool) or not isinstance(samples, int) or not 4 <= samples <= 128:
        raise ValueError("Cable samples must be 4..128")
    if floor_y is not None and (not math.isfinite(floor_y) or min(a[1], b[1]) < floor_y):
        raise ValueError("Cable endpoints must be above the finite floor")
    chord = math.dist(a, b)
    if chord <= 0:
        raise ValueError("Cable endpoints must be separate")
    target = chord * (1 + slack_fraction)
    if slack_fraction == 0:
        return tuple(tuple(a[k] + (b[k] - a[k]) * i / samples for k in range(3))
                     for i in range(samples + 1))
    # the sampled chords are shorter than the arc: solve the arc's length so
    # the polyline is the target
    lo, hi = target, 1.5 * target
    while route_length_m(_cable_points(a, b, hi, samples, floor_y)) < target:
        hi = 2.0 * hi
    length = _bisect(lambda n: route_length_m(_cable_points(a, b, n, samples, floor_y)) - target,
                     lo, hi, steps=80)
    points = _cable_points(a, b, length, samples, floor_y)
    boxes = [(np.asarray(lo, np.float64), np.asarray(hi, np.float64)) for lo, hi in boxes]
    if any(_inside(np.asarray(p), boxes) is not None for p in points[1:-1]):
        points = drape_cable(points, boxes, floor_y=floor_y)
    return points


def _inside(p, boxes, margin=0.0):
    """The first box `p` is inside (by more than `margin`), or None."""
    for k, (lo, hi) in enumerate(boxes):
        if np.all(p > lo - margin) and np.all(p < hi + margin):
            return k
    return None


def drape_cable(points, boxes, *, floor_y=None, iterations=2500, clearance=0.002, target=None):
    """Lay a cable from above onto obstacles: the polyline `points` gives its
    ends, its sample count and its length.

    Position-based, as a cable is paid out: it starts taut between its ends
    and its links lengthen to their share of the full length while gravity
    pulls the free points down; after each step the points are projected
    back onto the constraints: each link its current length, the ends on
    their terminals, no point inside a box (`clearance` off the nearest face
    it can leave by, which is never the bottom: it came from above) or
    below the support. What is left is the cable resting on what it met,
    its length the authored one.

    The relaxation itself is `drape_relax`, written in AbstractTensor's
    operations only; what is here is the set-up of its columns. `target` is
    "native" (the compiled kernel for this cable's point and box counts,
    built once and kept in `baked/`) or "python" (the same function run
    eagerly); CABLE_DRAPE_TARGET chooses when it is not given."""
    given = np.asarray(points, np.float64)
    count = len(given)
    rest_full = float(np.linalg.norm(np.diff(given, axis=0), axis=1).sum()) / (count - 1)
    a, b = given[0].copy(), given[-1].copy()
    rest_taut = float(np.linalg.norm(b - a)) / (count - 1)
    t = np.linspace(0.0, 1.0, count)[:, None]
    lo = np.array([q[0] for q in boxes], np.float64).reshape(-1, 3) - clearance
    hi = np.array([q[1] for q in boxes], np.float64).reshape(-1, 3) + clearance
    if not len(lo):
        # no obstacle: one box of no size, which no point is strictly inside
        lo = hi = np.zeros((1, 3))
    interior = np.ones((count, 1))
    interior[0] = interior[-1] = 0.0
    columns = {
        "p": a + (b - a) * t, "a": a[None], "b": b[None], "lo": lo, "hi": hi,
        "interior": interior,
        "up": np.array([[0.0, 1.0, 0.0]]),
        # the underside of a box is never the way out: its gap is barred
        "bottom": np.array([[0.0, DRAPE_BARRED, 0.0, 0.0, 0.0, 0.0]]),
        "box_slot": np.arange(len(lo), dtype=np.float64)[None],
        "face_slot": np.arange(6, dtype=np.float64)[None],
    }
    scalars = {
        "box_miss": float(len(lo)), "rest_taut": rest_taut, "rest_full": rest_full,
        # no support: a floor no point can be below
        "floor_y": -math.inf if floor_y is None else float(floor_y),
    }
    target = target or os.environ.get("CABLE_DRAPE_TARGET", "native")
    if target == "native":
        p = _native_drape(count, len(lo))(columns, scalars, int(iterations))
    elif target == "python":
        from cable_bake import _tensors
        _AT, T = _tensors()
        p = np.asarray(drape_relax(
            *(T(columns[name]) for name in DRAPE_COLUMNS),
            *(scalars[name] for name in DRAPE_SCALARS), int(iterations)).tolist())
    else:
        raise ValueError(f"unknown cable drape target {target!r}")
    return tuple(tuple(float(v) for v in q) for q in p)


#: the relaxation's tensor columns and scalars, in its parameter order
DRAPE_COLUMNS = ("p", "a", "b", "lo", "hi", "interior", "up", "bottom", "box_slot", "face_slot")
DRAPE_SCALARS = ("box_miss", "rest_taut", "rest_full", "floor_y")
#: a gap no real one exceeds
DRAPE_BARRED = 1e300


def drape_relax(p, a, b, lo, hi, interior, up, bottom, box_slot, face_slot,
                box_miss, rest_taut, rest_full, floor_y, iterations):
    """The draping of `drape_cable`, in AbstractTensor operations only
    (slices, concatenation, elementwise arithmetic, masks and reductions)
    and scalar control flow, so it compiles.

    `p` (n, 3) starts taut between `a` and `b` (1, 3 each); `lo`, `hi`
    (B, 3) are the boxes grown by the clearance; `interior` (n, 1) is 1 on
    every point but the two ends; `up` is the y axis; `bottom` bars a box's
    underside; `box_slot` (1, B) and `face_slot` (1, 6) number the boxes and
    a box's faces, and `box_miss` is the number of boxes.

    Each point inside a box leaves the first such box by its nearest
    allowed face. Being inside, and which face is nearest, are masks: a
    one-hot row picks the box, another the face, and the point's coordinate
    on that face's axis is replaced by the face's."""
    pay = int(0.6 * iterations)
    settle = iterations // 4
    for step in range(iterations):
        rest = rest_taut + (rest_full - rest_taut) * min(1.0, step / pay)
        if step < iterations - settle:
            p = p - up * interior * (0.2 * rest)
        for _ in range(6 if step < iterations - settle else 16):
            d = p[1:] - p[:-1]
            n = (d * d).sum(dim=1).sqrt().unsqueeze(1)
            half = d * ((n - rest) / n.clamp(min=1e-15) * (n > 0.0).float()) * 0.5
            none = half[:1] * 0.0
            p = p + (AbstractTensor.cat([half, none], dim=0) - AbstractTensor.cat([none, half], dim=0))
            p = AbstractTensor.cat([a, p[1:-1], b], dim=0)
            q = p.unsqueeze(1)                                              # (n, 1, 3)
            inside = ((q > lo).float() * (q < hi).float()).min(dim=2)       # (n, B)
            order = box_slot * inside + box_miss * (1.0 - inside)
            pick = (order <= order.min(dim=1).unsqueeze(1)).float() * inside   # the first box a point is in
            hit = pick.sum(dim=1).unsqueeze(1) * interior                   # (n, 1): the ends stay
            which = pick.unsqueeze(2)                                       # (n, B, 1)
            box_lo = (which * lo).sum(dim=1)                                # (n, 3)
            box_hi = (which * hi).sum(dim=1)
            gaps = AbstractTensor.cat([p - box_lo, box_hi - p], dim=1) + bottom     # (n, 6)
            tied = (gaps <= gaps.min(dim=1).unsqueeze(1)).float()
            slot = face_slot * tied + 6.0 * (1.0 - tied)
            face = (slot <= slot.min(dim=1).unsqueeze(1)).float() * tied    # the nearest allowed face
            wall = AbstractTensor.cat([box_lo, box_hi], dim=1) * face
            axis = (face[:, :3] + face[:, 3:]) * hit
            p = p * (1.0 - axis) + (wall[:, :3] + wall[:, 3:]) * hit
            p = AbstractTensor.cat([p[:, :1], p[:, 1:2].clamp(min=floor_y), p[:, 2:]], dim=1)
    return p


def drape_source():
    """`drape_relax` as written: what the source compiler is handed, and the
    identity of the kernel built from it."""
    import inspect
    return inspect.getsource(drape_relax)


def _drape_shapes(count, boxes):
    return {"p": (count, 3), "a": (1, 3), "b": (1, 3), "lo": (boxes, 3), "hi": (boxes, 3),
            "interior": (count, 1), "up": (1, 3), "bottom": (1, 6), "box_slot": (1, boxes),
            "face_slot": (1, 6)}


class NativeDrape:
    """`drape_relax` compiled for one cable length and one obstacle count.

    The same idiom as `orbital_allocator_native.NativeBoundedLeastSquares`: the
    columns are the kernel's own buffers, prepared once and written in place.
    """

    def __init__(self, count, boxes, artifact, input_ids, result_id, compiler):
        self.count, self.boxes = int(count), int(boxes)
        self.artifact, self.input_value_ids = artifact, dict(input_ids)
        self.result_id, self.compiler = int(result_id), compiler
        self._execution = None

    def prepare(self):
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution
        if self._execution is None:
            shapes = _drape_shapes(self.count, self.boxes)
            feeds = {}
            for name, value_id in self.input_value_ids.items():
                if value_id not in self.artifact.buffer_order:
                    continue
                feeds[value_id] = (np.zeros(shapes[name], np.float64) if name in shapes
                                   else np.array(0, np.int64) if name == "iterations"
                                   else np.array(0.0, np.float64))
            self._execution = prepare_artifact_execution(self.artifact, feeds)
        return self

    def __call__(self, columns, scalars, iterations):
        self.prepare()
        buffers = self._execution.buffers
        for name, value in (*columns.items(), *scalars.items(), ("iterations", int(iterations))):
            value_id = self.input_value_ids.get(name)
            if value_id in buffers:
                buffers[value_id][...] = value
        self._execution.run()
        return np.array(buffers[self.result_id], np.float64).reshape(self.count, 3)


def compile_drape(directory, count, boxes):
    """Lower, emit and compile `drape_relax` for one fixed shape."""
    from compile_contract import contract
    from src.common.tensors.accelerator_backends.c_backend_llvm_ssa import (
        c_backend_repository_ssa_reference)
    from src.compiler.fortran_c_shell import lower_ast_source_to_ssa
    from src.compiler.native_law_kernels import route_compiler_record
    from src.compiler.ssa_llvm_backend import compile_artifact, emit_ssa_function_to_llvm

    count, boxes = int(count), int(boxes)
    name = f"cable_drape_n{count}_b{boxes}"
    shapes = _drape_shapes(count, boxes)
    policy = contract()
    abi = policy.program_abi.receipt()
    abi.setdefault("values", []).extend(
        [{"function": "drape_relax", "parameter": column, "storage": "span", "dtype": "float64",
          "rank": 2, "shape": list(shapes[column]),
          "python_type": "src.common.tensors.abstraction.AbstractTensor"} for column in DRAPE_COLUMNS]
        + [{"function": "drape_relax", "parameter": scalar, "storage": "scalar", "dtype": "float64",
            "python_type": "builtins.float"} for scalar in DRAPE_SCALARS]
        + [{"function": "drape_relax", "parameter": "iterations", "storage": "scalar",
            "dtype": "int64", "python_type": "builtins.int"}])

    def report(message):
        if os.environ.get("CABLE_DRAPE_PROGRESS"):
            print(f"[cable-drape] {name}: {message}", flush=True)
    print(f"[cable-drape] {name}: lowering", flush=True)
    module, _outputs, _exports = lower_ast_source_to_ssa(
        drape_source(), "drape_relax", name=name,
        extraction_contract=policy.with_program_abi(abi),
        python_bindings={"AbstractTensor": AbstractTensor},
        tensor_ssa_reference=c_backend_repository_ssa_reference(),
        runtime_closure_only=True, progress=report)
    qualified = f"{name}__drape_relax"
    function = module.functions[qualified]
    ids = {str(parameter): int(value_id)
           for parameter, value_id in function.metadata["parameter_names"]}
    returned = [instruction for block in function.blocks.values()
                for instruction in block.instrs if instruction.op == "Ret"]
    if len(returned) != 1:
        raise RuntimeError(f"{name}: expected one return, lowered {len(returned)}")
    result_id = int(returned[0].args[0].id)
    artifact = emit_ssa_function_to_llvm(module, qualified, entry_name=name)
    if artifact.shortfalls:
        raise RuntimeError(f"{name}: LLVM shortfalls {artifact.shortfalls!r}")
    if result_id not in artifact.buffer_order:
        raise RuntimeError(f"{name}: the returned cable is not a buffer of the kernel")
    artifact = compile_artifact(artifact, directory=directory)
    return NativeDrape(count, boxes, artifact, ids, result_id, route_compiler_record())


_NATIVE_DRAPES = {}


def _native_drape(count, boxes, *, prebuilt_only=False):
    """The kernel for this shape: this process's, else the one baked under the
    source's digest by the same compiler, else built now and baked."""
    import hashlib
    import json
    from pathlib import Path
    from src.compiler.native_law_kernels import (
        PieceCompilerRecord, piece_staleness, post_piece_book)
    from src.compiler.ssa_llvm_backend import LLVMFunctionArtifact

    count, boxes = int(count), int(boxes)
    if not prebuilt_only and (count, boxes) in _NATIVE_DRAPES:
        return _NATIVE_DRAPES[count, boxes]
    key = hashlib.sha256(drape_source().encode("utf-8")).hexdigest()[:16]
    directory = (Path(__file__).resolve().parent / "baked"
                 / f"cable_drape_{key}" / f"n{count}_b{boxes}")
    manifest = directory / "contract.json"
    if manifest.is_file():
        saved = json.loads(manifest.read_text(encoding="utf-8"))
        compiler = PieceCompilerRecord(saved["compiler"]["digest"],
                                       tuple(tuple(r) for r in saved["compiler"]["modules"]))
        artifact = LLVMFunctionArtifact(
            name=saved["entry"], llvm_ir=saved["llvm_ir"],
            buffer_order=tuple(saved["buffer_order"]),
            buffer_shapes=tuple(tuple(r) for r in saved["buffer_shapes"]),
            buffer_dtypes=tuple(saved["buffer_dtypes"]),
            extent_order=tuple(tuple(r) for r in saved["extent_order"]),
            shortfalls=(), library_path=(directory / saved["library"]).resolve())
        kernel = NativeDrape(count, boxes, artifact, saved["input_ids"], saved["result_id"], compiler)
        changed = piece_staleness(kernel)
        if not changed and artifact.library_path.is_file():
            _NATIVE_DRAPES[count, boxes] = kernel
            return kernel
        if prebuilt_only or os.environ.get("CABLE_DRAPE_REQUIRE_PREBUILT") == "1":
            reason = f"stale compiler modules {changed[:8]}" if changed else "missing native library"
            raise RuntimeError(f"{artifact.name}: {reason}, compilation disabled")
        if changed:
            print(f"[cable-drape] rebuilding {artifact.name}: compiler changed {changed[:8]}", flush=True)
            post_piece_book(directory, artifact.name, 1, key, stale=changed,
                            stale_record=compiler, decision="rebuild_required")
    if prebuilt_only or os.environ.get("CABLE_DRAPE_REQUIRE_PREBUILT") == "1":
        raise RuntimeError(f"cable_drape_n{count}_b{boxes}: no native receipt, compilation disabled")
    directory.mkdir(parents=True, exist_ok=True)
    kernel = compile_drape(directory, count, boxes)
    a = kernel.artifact
    manifest.write_text(json.dumps({
        "entry": a.name, "library": Path(a.library_path).name, "llvm_ir": a.llvm_ir,
        "buffer_order": list(a.buffer_order),
        "buffer_shapes": [list(r) for r in a.buffer_shapes],
        "buffer_dtypes": list(a.buffer_dtypes),
        "extent_order": [list(r) for r in a.extent_order],
        "input_ids": kernel.input_value_ids, "result_id": kernel.result_id,
        "compiler": {"digest": kernel.compiler.digest,
                     "modules": kernel.compiler.modules}}), encoding="utf-8")
    post_piece_book(directory, a.name, 1, key, built=kernel)
    _NATIVE_DRAPES[count, boxes] = kernel
    return kernel


def _cable_points(a, b, length, samples, floor_y):
    """`samples + 1` points evenly along a cable `length` long between a and b."""
    span = math.hypot(b[0] - a[0], b[2] - a[2])
    rise = b[1] - a[1]
    # the vertical plane through the ends: along (horizontal), sideways on the floor
    along = ((b[0] - a[0]) / span, (b[2] - a[2]) / span) if span > 1e-12 else (1.0, 0.0)
    side = (-along[1], along[0])

    def lift(x, y, z=0.0):
        """A point (x along the span, height y, z sideways) to world."""
        return (a[0] + along[0] * x + side[0] * z, y, a[2] + along[1] * x + side[1] * z)

    pieces = []   # (length, f(s) -> point) in order along the cable
    if span <= 1e-12 or length * length - rise * rise <= 1e-18:
        # ends on one vertical line (or taut): straight down from each end to
        # the fold, or to the floor
        bottom = 0.5 * (a[1] + b[1] - length)
        lying = 0.0
        if floor_y is not None and bottom < floor_y:
            lying = length - (a[1] - floor_y) - (b[1] - floor_y)
            bottom = floor_y
        down, up = a[1] - bottom, b[1] - bottom
        pieces.append((down, lambda s: lift(0.0, a[1] - s)))
        if lying > 0:
            r = lying / (2.0 * math.pi)
            pieces.append((lying, lambda s: lift(r * math.sin(s / r), bottom,
                                                  r * (1.0 - math.cos(s / r)))))
        pieces.append((up, lambda s: lift(span, bottom + s)))
    else:
        c = _catenary_parameter(span, rise, length)
        # the vertex's x: the arc's height difference across the span is `rise`
        x0 = 0.5 * span - c * math.asinh(rise / (2.0 * c * math.sinh(0.5 * span / c)))
        low = a[1] + c * (math.cosh((min(max(x0, 0.0), span) - x0) / c) - math.cosh(x0 / c))
        if floor_y is None or low >= floor_y:
            s0 = c * math.sinh(-x0 / c)

            def free(s):
                x = x0 + c * math.asinh((s + s0) / c)
                return lift(x, a[1] + c * (math.cosh((x - x0) / c) - math.cosh(x0 / c)))
            pieces.append((length, free))
        else:
            h1, h2 = a[1] - floor_y, b[1] - floor_y
            straight = h1 + h2 + span   # dropping straight down and running across
            if length >= straight:
                # no tension: straight drops, the rest bowed sideways on the floor
                lying = length - h1 - h2
                pieces.append((h1, lambda s: lift(0.0, a[1] - s)))
                if lying - span > 1e-12:
                    # a circular arc of length `lying` across the chord `span`
                    k = lying / span
                    t = _bisect(lambda t: t / math.sin(t) - k, 1e-9, math.pi - 1e-12)
                    r = 0.5 * span / math.sin(t)
                    cy = -r * math.cos(t)   # the circle's centre, sideways

                    def bow(s, r=r, t=t, cy=cy):
                        phi = -t + s / r
                        return lift(0.5 * span + r * math.sin(phi), floor_y, cy + r * math.cos(phi))
                    pieces.append((lying, bow))
                else:
                    pieces.append((lying, lambda s: lift(s, floor_y)))
                pieces.append((h2, lambda s: lift(span, floor_y + s)))
            else:
                # two arcs whose vertices touch the floor, the rest lying along the span
                def arcs(c):
                    x1, x2 = c * math.acosh(1 + h1 / c), c * math.acosh(1 + h2 / c)
                    l1, l2 = math.sqrt(h1 * h1 + 2 * c * h1), math.sqrt(h2 * h2 + 2 * c * h2)
                    return x1, x2, l1, l2
                def excess(c):
                    x1, x2, l1, l2 = arcs(c)
                    return l1 + l2 + (span - x1 - x2) - length
                hi = c
                c = _bisect(excess, 1e-12, hi)
                x1, x2, l1, l2 = arcs(c)
                lie = span - x1 - x2
                pieces.append((l1, lambda s: (lambda x: lift(x, floor_y + c * (math.cosh((x - x1) / c) - 1)))(
                    x1 - c * math.asinh((l1 - s) / c))))
                if lie > 1e-12:
                    pieces.append((lie, lambda s: lift(x1 + s, floor_y)))
                pieces.append((l2, lambda s: (lambda x: lift(x, floor_y + c * (math.cosh((x - span + x2) / c) - 1)))(
                    span - x2 + c * math.asinh(s / c))))
    total = sum(n for n, _ in pieces)
    points = []
    for i in range(samples + 1):
        s = total * i / samples
        for n, f in pieces:
            if s <= n or f is pieces[-1][1]:
                points.append(tuple(float(v) for v in f(min(s, n))))
                break
            s -= n
    points[0], points[-1] = a, b
    return tuple(points)


def laser_lead(identity, supply_ports, load_ports, *, slack_fraction=0.12,
               floor_y=None, temperature_c=20.0):
    """Make the actual two-core Machine cable between named electrical ports.

    Each endpoint is a mapping of ``positive`` and ``return`` to graph port
    records with world-space positions in metres. The cable keeps all four
    terminal identities; it does not pretend to solve the supply/diode circuit.
    """
    return _routed_lead(identity, supply_ports, load_ports, ("positive", "return"),
                        slack_fraction=slack_fraction, floor_y=floor_y,
                        temperature_c=temperature_c)


def pot_lead(identity, programmer_ports, pot_ports, *, slack_fraction=0.12,
             floor_y=None, temperature_c=20.0):
    """The three-core Machine cable from a programmer pot port to its wiper."""
    return _routed_lead(identity, programmer_ports, pot_ports,
                        ("reference", "wiper", "return"),
                        slack_fraction=slack_fraction, floor_y=floor_y,
                        temperature_c=temperature_c)


def pose_control_lead(identity, programmer_ports, mount_ports, *, slack_fraction=0.12,
                      floor_y=None, temperature_c=20.0):
    """One routed four-core Machine cable: supply pair and differential data pair."""
    return _routed_lead(identity, programmer_ports, mount_ports,
                        ("power-positive", "power-negative", "data-a", "data-b"),
                        slack_fraction=slack_fraction, floor_y=floor_y,
                        temperature_c=temperature_c,
                        service_identity="light-table.5v-control-data")


def mains_lead(identity, outlet_ports, inlet_ports, *, slack_fraction=0.2, floor_y=None,
               boxes=(), temperature_c=20.0, line_voltage_v=120.0, frequency_hz=60.0):
    """A three-core 18 AWG mains cord from an outlet's line, neutral and
    protective-earth contacts to an instrument inlet's."""
    service = authored({"identity": "rack.mains", "arrangement": "single-phase",
                        "line_voltage_v": line_voltage_v, "frequency_hz": frequency_hz,
                        "line_neutral_voltage_v": line_voltage_v}, "electrical-service",
                       "The rack's strip feeds each instrument from one branch circuit")
    return _routed_lead(identity, outlet_ports, inlet_ports, MAINS_CORES,
                        slack_fraction=slack_fraction, floor_y=floor_y, boxes=boxes,
                        temperature_c=temperature_c, service=service, sector="home", awg=18,
                        preview_radius_m=0.0035)


#: a single-phase cord's cores
MAINS_CORES = ("line", "neutral", "protective-earth")


def _routed_lead(identity, source_ports, load_ports, roles, *, slack_fraction,
                 floor_y, temperature_c, service_identity="light-table.5vdc",
                 arrangement="dc-two-wire", service=None, sector="industrial", awg=20,
                 preview_radius_m=0.002, boxes=()):
    for end in (source_ports, load_ports):
        if set(end) != set(roles):
            raise ValueError(f"{identity}: lead needs {roles} contacts at both ends")
        for port in end.values():
            if port.get("kind") != "electrical-contact" or not port.get("identity") or len(port.get("position", ())) != 3:
                raise ValueError(f"{identity}: lead endpoints need named electrical contacts")
    midpoint = lambda end: tuple(sum(float(end[role]["position"][k]) for role in roles)/len(roles)  # noqa: E731
                                 for k in range(3))
    points = relaxed_cable_route(midpoint(source_ports), midpoint(load_ports),
                                 slack_fraction=slack_fraction, floor_y=floor_y, boxes=boxes)
    if service is None:
        service = authored({"identity": service_identity, "arrangement": arrangement,
                            "line_voltage_v": 5.0, "frequency_hz": 0.0,
                            "line_neutral_voltage_v": None}, "electrical-service",
                           "Existing bench supply feeds the stage programmer")
    specimen = flexible_power(identity, sector, awg, roles, service)
    cable = build_cable(specimen, identity=identity, points=points,
                        preview_radius_m=preview_radius_m, temperature_c=temperature_c)
    for part, end in zip(cable.parts, (source_ports, load_ports)):
        first = part.ports[0]
        first.position = np.asarray(end[roles[0]]["position"], dtype=float)
        first.connected_to = end[roles[0]]["identity"]
        for role in roles[1:]:
            part.ports.append(PartPort(f"{part.identity}.{role}", part.identity,
                                       "electrical-cable-end",
                                       np.asarray(end[role]["position"], dtype=float),
                                       first.direction.copy(), first.radius_m, False,
                                       connected_to=end[role]["identity"],
                                       fluid="electricity"))
    return cable
