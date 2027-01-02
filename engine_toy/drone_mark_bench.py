"""Optical qualification of the two fitted 850 nm survey marks."""
from __future__ import annotations

import argparse
from contextlib import ExitStack, closing
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.stats import qmc

from camera_designer import volume_march as vm
from drone_coincidence import WAVE, witness
from drone_rgb_finder import SIDE, absorption, check_field
from scatter_return import _mesh


def _image_file(output, values):
    np.save(output.with_suffix(".npy"), values)
    top = np.percentile(values[values > 0.], 99) if np.any(values) else 1.
    Image.fromarray(np.uint8(255 * np.clip(values / top, 0., 1.))).save(output.with_suffix(".png"))


def _part(nodes, role):
    record, = (node for node in nodes if node.get("part_role") == role)
    return record


def _unit(vectors):
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)


def _direct(body, glass, points, direction, axis, seed):
    result = vm.march(body, vm.glass(glass), points, direction, np.full(len(points), WAVE), seed=seed)
    through = ((result["ending"] == vm.LEFT) & (result["entries"] == 1)
               & (result["faces"] == 2) & (result["direction"] @ axis > 0.))
    return result["position_m"], result["direction"], result["power"], through


def _pair(doc, power):
    """Illuminate each real scrim on a separate bench exposure."""
    nodes = doc["nodes"]
    sun = qmc.Sobol(4, scramble=True, seed=531).random_base2(power)
    pupils = np.sqrt(sun[:, 2:3]) * np.column_stack((np.cos(2*np.pi*sun[:, 3]), np.sin(2*np.pi*sun[:, 3])))
    cups = sorted((p for p in nodes if p.get("part_role") == "mark-projector"), key=lambda node: node["side"])
    if len(cups) != 2 or any(cup["mode"] != "qr" or cup["dot_only"] for cup in cups):
        raise ValueError("Fit the standard paired QR cups")
    axis = np.asarray(cups[0]["lathe_axis"])
    across = _unit(np.subtract(cups[1]["reference_position"], cups[0]["reference_position"]))
    frame = np.stack((across, np.cross(axis, across)))
    cover = next((n for n in nodes if n.get("part_role") == "accessory-window"), None)
    guards = {"window-divider", "cowl-face", "window-bezel", "shutter-shield", "window-gasket",
              "window-retainer", "accessory-barrel"}
    guard_parts = [_mesh(doc, node) for node in nodes if node.get("part_role") in guards]
    with ExitStack() as stack:
        guard = stack.enter_context(closing(vm.Body(np.concatenate(guard_parts), closed=False))) if guard_parts else None
        if cover:
            cap = stack.enter_context(closing(vm.Body(_mesh(doc, cover))))
        for cup in cups:
            group = cup["identity"].rsplit("fixed.", 1)[0]
            marker = "mark" + str(cup["side"]) + "."
            parts = [n for n in nodes if n["identity"].startswith((group + marker, group + "fixed." + marker))]
            mask = _part(parts, "projector-scrim")
            die = _part(parts, "mark-illuminator")["emitter"]
            if not np.isclose(die["probe_nm"], WAVE * 1.e9):
                raise ValueError("The fitted mark die needs its declared 850 nm line")
            objective = _part(parts, "mark-objective")
            glass = _part(parts, "scrim-substrate")
            stop = _part(parts, "mark-pupil")
            blocked_by = [n for n in parts if n.get("part_role") in ("reticle-print", "projector-scrim")]
            dark = np.concatenate([_mesh(doc, n) for n in blocked_by])
            pole = np.asarray(cup["reference_position"])
            start = np.asarray(mask["reference_position"]) + ((sun[:, :2] - .5) * mask["clear_width_m"]) @ frame
            # Start just in front of the opaque print. Test the sampled
            # flight backwards through that print, substrate and finite die.
            start += 3.e-6 * axis
            entry = pole - objective["optic"]["center_thickness_m"] * axis + stop["aperture_m"] * pupils @ frame
            direction = _unit(entry - start)
            with closing(vm.Body(dark, closed=False)) as ink:
                face, _ = ink.nearest(start, -direction)
            clear = face < 0
            start, direction = start[clear], direction[clear]
            with closing(vm.Body(_mesh(doc, glass))) as substrate:
                behind, backward, through, passed = _direct(substrate, glass["material"], start, -direction, -axis, 532)
            delta = np.asarray(die["face_center_m"]) - behind
            t = (delta @ axis) / (backward @ axis)
            spot = (t[:, None] * backward - delta) @ frame.T
            illuminator = _part(parts, "mark-illuminator")
            half = np.asarray(illuminator["body_half_extent_m"])[1:]
            cosine = -backward @ axis
            passed &= (t > 0.) & (np.abs(spot) <= half).all(1) & (cosine >= np.sqrt(1 - die["numerical_aperture"]**2))
            start, direction = start[passed], direction[passed]
            weights = through[passed] * cosine[passed] ** 2
            with closing(vm.Body(_mesh(doc, objective))) as lens:
                hit, ray, throughput, passed = _direct(lens, objective["optic"]["glass"], start, direction, axis, 533)
            passed &= abs((hit - pole) @ axis) < 2.e-7
            for depth, _ in stop["lathe_profile_m"]:
                t = (depth - (hit - pole) @ axis) / (ray @ axis)
                passed &= np.linalg.norm((hit - pole + t[:, None] * ray) @ frame.T, axis=1) <= stop["aperture_m"]
            hit, ray, weights = hit[passed], ray[passed], weights[passed] * throughput[passed]
            receipt = {"side": cup["side"], "sampled": len(sun), "clear_print": int(clear.sum()),
                       "reached_die": len(start), "through_pupil": len(hit), "wavelength_nm": WAVE * 1.e9,
                       "authored_illuminator_gain": die["gain"]}
            if guard and len(hit):
                face, _ = guard.nearest(hit + 2.e-6 * ray, ray)
                passed = face < 0
                hit, ray, weights = hit[passed], ray[passed], weights[passed]
                receipt["through_guard"] = len(hit)
            if cover and len(hit):
                hit, ray, gain, passed = _direct(cap, cover["optic"]["glass"], hit, ray, axis, 534)
                hit, ray, weights = hit[passed], ray[passed], weights[passed] * gain[passed]
                receipt["through_cover"] = len(hit)
            yield hit, ray, weights / len(sun), receipt


def element(doc, out):
    """Measured centre and field rays plus the actual print's transmission."""
    cups = [n for n in doc["nodes"] if n.get("part_role") == "mark-projector"]
    distance, = {n["range_mm"] for n in cups}
    return {"conjugate": witness(doc["nodes"], distance_mm=distance, samples=13),
            "samples": [result[-1] for result in out]}


def _witness_films(doc, packets, distance_mm, output):
    cups = sorted((n for n in doc["nodes"] if n.get("part_role") == "mark-projector"),
                  key=lambda node: node["side"])
    poles = np.asarray([cup["reference_position"] for cup in cups])
    axis = np.asarray(cups[0]["lathe_axis"])
    across = _unit(poles[1] - poles[0])
    frame = np.stack((across, np.cross(axis, across)))
    centre = poles.mean(0) + distance_mm * 1.e-3 * axis
    # Identical measuring plate on both channels. The coordinates only
    # select the witness area and never enter camera readout.
    bounds = distance_mm * 1.e-4 * np.array([-1., 1.])
    for start, ray, power, receipt in packets:
        t = ((centre - start) @ axis) / (ray @ axis)
        x, y = ((start + t[:, None] * ray - centre) @ frame.T).T
        film, _, _ = np.histogram2d(-y, x, bins=96, range=(bounds, bounds), weights=power)
        _image_file(output / f"witness-{receipt['side']:+d}", film)


def image_centre(film):
    """Brightness centroid in detector coordinates, or none for a dark readout."""
    if film.sum() <= 0.:
        return None
    row, col = np.indices(film.shape)
    return [float((film * (axis + .5)).sum() / film.sum()) for axis in (col, row)]


def acquire(doc, packets, stage, info, *, product_deg=-40., hull_deg=0.):
    """Cast emitted light into the actual room and feed its first return to the fitted finders."""
    from drone_dock_survey import IN_SOCKET, environment
    from drone_studio import UP
    from drone_thruster_pack import _turn
    from drone_imaging import BANDS_NM

    triangles, albedo = environment(stage, product_deg, info)
    band, = np.flatnonzero(BANDS_NM == 850.)
    finite = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1) > 0
    hull = _turn(UP, hull_deg)
    basis = hull @ info["frame"] @ IN_SOCKET
    pivot = hull @ info["pivot_m"]
    eyes = [node for node in doc["nodes"] if node.get("part_role") == "finder-objective"]
    if {eye.get("eye") for eye in eyes} != {"through", "pickoff"}:
        raise ValueError("Use the fitted twin finders")
    with closing(vm.Body(triangles, closed=False)) as room:
        for starts, rays, power, receipt in packets:
            origins = starts @ basis.T + pivot
            hit, distance = room.nearest(origins, rays @ basis.T)
            valid = hit >= 0
            # Body drops zero-area triangles. Keep the associated material and
            # normal in the same order as the native ray hit's triangle index.
            rho = albedo[finite, band][hit[valid]]
            normals = room.normals[hit[valid]]
            points = starts[valid] + rays[valid] * distance[valid, None]
            incoming = power[valid]
            receipt["room_hits"] = int(valid.sum())
            receipt["room_range_quantiles_m"] = np.quantile(distance[valid], [.05, .5, .95]).tolist() if valid.any() else []
            finite_return = np.isfinite(rho) & (rho > 0.)
            receipt["diffuse_hits"] = int(finite_return.sum())
            points, normals, incoming, rho = (x[finite_return] for x in (points, normals @ basis, incoming, rho))
            images = {}
            for eye in eyes:
                name = eye["eye"]
                chip, = (node for node in doc["nodes"] if node.get("part_role") == "optical-detector"
                         and node.get("eye") == name)
                iris, = (node for node in doc["nodes"] if node.get("part_role") == "finder-iris"
                         and node.get("eye") == name)
                image = np.zeros((SIDE, SIDE))
                if chip["sensor"].get("shutter_closed", False):
                    images[name] = image
                    continue
                pole, look = (np.asarray(eye["optic"][key]) for key in ("vertex_m", "axis"))
                to_eye = pole - points
                distance = np.linalg.norm(to_eye, axis=1)
                direction = to_eye / distance[:, None]
                visible = direction @ look < 0.
                visible &= np.einsum("ij,ij->i", direction, normals) > 0.
                offset = 2.e-6
                _, obstruction = room.nearest((points + offset * direction) @ basis.T + pivot, direction @ basis.T)
                visible &= obstruction > distance - 2 * offset
                picked = np.flatnonzero(visible)
                for batch in np.array_split(picked, max(1, int(np.ceil(len(picked) / 256)))):
                    if not len(batch):
                        continue
                    weights = incoming[batch] * rho[batch] * (iris["aperture_m"] / distance[batch])**2
                    weights *= -(direction[batch] @ look) * np.einsum("ij,ij->i", direction[batch], normals[batch])
                    xy, glass = check_field(doc, points[batch], np.full(len(batch), WAVE), samples=True, eye=name)
                    uv = np.floor(xy).astype(int)
                    valid = ((uv >= 0) & (uv < SIDE)).all(2) & (glass > 0.)
                    row, col = np.nonzero(valid)
                    np.add.at(image, (SIDE - 1 - uv[row, col, 1], SIDE - 1 - uv[row, col, 0]),
                              glass[row, col] * weights[row])
                images[name] = image * float(absorption(np.array([WAVE]), chip["sensor"]["active_depth_m"])[0])
            yield images, receipt


def head(source, settings):
    """Reconstruct the fitted front cassette from the current stage's existing authoring inputs."""
    from drone_five_projector import Projector
    from drone_survey_head import package

    data = json.loads((source / "experiment.json").read_bytes())
    drawing = json.loads((source / "bake.json").read_bytes())["notes"]["drawing"]
    opts = {key: settings[key] for key in ("wheels", "protected", "cap", "index", "route", "closed",
                "splitter", "common_um", "spacing_um", "mark_mm", "marks")}
    doc = package(data["bank"], data["optics"], projector=Projector(**drawing), **opts)
    return dict(doc, calibration_origin_m=np.zeros(3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("dock", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--hull", type=float, default=0.)
    parser.add_argument("--power", type=int, choices=range(8, 16), default=12, help="log2 of samples per lamp")
    parser.add_argument("--elements", action="store_true", help="measure the parts before attempting a room return")
    args = parser.parse_args()
    feedback = args.dock / "feedback"
    config = json.loads((feedback / "stage-settings.json").read_bytes())
    source = Path((feedback / "stage-folder.txt").read_text().strip())
    info = json.loads((args.dock / "encoders.json").read_bytes())
    from drone_camera_drum import HEIGHT, RADIUS
    info["pivot_m"] = np.array([0., HEIGHT, RADIUS])
    doc = head(source, config)
    packets = list(_pair(doc, args.power))
    summary = {
        "fixture": str(source), "stage": str(args.stage), "hull_deg": args.hull,
        "source": "Unit-relative bench illumination at the fitted 850 nm die",
        "room_model": "Direct diffuse return using the original stage material table",
        "finder_model": "Fitted eye optics and bare-silicon absorption ceiling. The shared exterior cap is traced outbound.",
        **element(doc, packets),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    _witness_films(doc, packets, summary["conjugate"]["distance_mm"], args.output)
    (args.output / "elements.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if args.elements:
        return
    for images, receipt in acquire(doc, packets, args.stage, info, hull_deg=args.hull):
        for eye, film in images.items():
            output = args.output / f"{receipt['side']:+d}-{eye}"
            _image_file(output, film)
        receipt["pixel_samples"] = {eye: int(np.count_nonzero(film)) for eye, film in images.items()}
        receipt["pixel_centre"] = {eye: image_centre(film) for eye, film in images.items()}
        receipt["relative_film_power"] = {eye: float(film.sum()) for eye, film in images.items()}
        print(receipt, flush=True)
    (args.output / "room.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
