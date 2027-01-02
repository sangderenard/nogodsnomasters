"""Finite opaque metal witness for the Stage optical delivery bundle."""
import numpy as np


# Rakić (1995), Table 2, room-temperature evaporated aluminium film.
# CC0 transcription: https://refractiveindex.info/?book=Al&page=Rakic&shelf=main
# https://doi.org/10.1364/AO.34.004755
# Wavelength in nm, real and imaginary index. This contiguous slice brackets
# the five installed UV/visible/NIR lines without extrapolating a visible F0.
_ALUMINIUM_NK = np.array([
    [364.66, .39877, 4.3957], [413.28, .52135, 5.0008],
    [442.80, .60790, 5.3676], [476.87, .72780, 5.7781],
    [516.60, .87340, 6.2418], [563.57, 1.0728, 6.7839],
    [619.93, 1.3660, 7.4052], [652.25, 1.5724, 7.7354],
    [688.81, 1.8301, 8.0601], [729.32, 2.1606, 8.3565],
    [774.91, 2.6154, 8.4914], [794.78, 2.7675, 8.3866],
    [815.69, 2.7668, 8.2573], [837.74, 2.6945, 8.1878],
    [885.61, 2.2802, 8.1134],
])
ALUMINIUM_DATA = "https://doi.org/10.1364/AO.34.004755"
MATERIALS = ("aluminium", "copper")


def metal_card(front_m, *, half_size_m, material="aluminium", normal=(-1., 0., 0.), up=(0., 1., 0.)):
    """Place the authored Studio square witness by its front face and outward normal."""
    from light_table_parts import _machine
    from light_table_scene import Placement, compose
    from studio_witness import mount, witness_node

    front, normal, up = (np.asarray(x, dtype=float) for x in (front_m, normal, up))
    if (any(x.shape != (3,) or not np.isfinite(x).all() for x in (front, normal, up))
            or not np.isfinite(half_size_m) or half_size_m <= 0. or material not in MATERIALS):
        raise ValueError("Use a finite card face, positive half-size and an optical metal")
    if np.linalg.norm(normal) <= 0.:
        raise ValueError("The card's front needs an outward normal")
    inward = -normal / np.linalg.norm(normal)
    up = up - inward * (up @ inward)
    if np.linalg.norm(up) <= 1.e-12:
        raise ValueError("The card's up vector must span the face")
    up /= np.linalg.norm(up)
    body = _machine("delivery-card", "Reflective thermal card", "Removable opaque metal witness")
    mount(body, material, float(half_size_m))
    rotation = np.column_stack((inward, up, np.cross(inward, up)))
    return witness_node(compose([Placement("witness", body, tuple(front), rotation)]))


def _conductor(material):
    if material == "aluminium":
        return _ALUMINIUM_NK, ALUMINIUM_DATA
    if material == "copper":
        from thick_lens_focus_lab import _CONDUCTOR_NK_CATALOG
        return _CONDUCTOR_NK_CATALOG["copper"], "Studio conductor n/k catalogue"
    raise ValueError("This card needs an opaque polished aluminium or copper witness")


def _front_hits(card, origin, rays):
    from camera_designer.parametric_surfaces import FlatSurface, MirrorSurface

    axes = np.asarray(card.get("box_axes", np.eye(3)), dtype=float)
    half = np.asarray(card["body_half_extent_m"], dtype=float)
    at = np.asarray(card["reference_position"], dtype=float)
    if (axes.shape != (3, 3) or half.shape != (3,) or at.shape != (3,)
            or not np.isfinite(half).all() or np.any(half <= 0.) or not np.isfinite(at).all()
            or not np.allclose(axes @ axes.T, np.eye(3)) or np.linalg.det(axes) <= 0.):
        raise ValueError("The sample needs the posed rigid rectangular card")
    face = at - half[0] * axes[0]
    outward = -axes[0]
    plane_frame = axes[[1, 2, 0]]
    plane = FlatSurface(r_max=float(np.hypot(*half[1:])))
    incoming = rays @ plane_frame.T
    # Native planar surface owns the intersection. Its circular bound first
    # encloses the drawn plate, then the plate's actual square clips the hit.
    with np.errstate(invalid="ignore"):
        dt, local, _ = plane.intersect_batch((origin - face) @ plane_frame.T, incoming)
    landing = (incoming[:, 2] > 0.) & np.isfinite(dt) & (np.abs(local[:, :2]) <= half[1:]).all(1)
    mirror = MirrorSurface()
    reflection = np.stack([mirror.reflect(basis, outward) for basis in np.eye(3)])
    return landing, local[:, :2], local[landing] @ plane_frame + face, reflection, incoming[:, 2]


def measure(card, *, wave_m, origin_m, direction, power_w, exposure_s, cool_s=0., channel=None,
            grid_shape=(3, 21, 21)):
    """Measure launched power at a passive card over one steady exposure.

    Inputs are individual exit packets in world metres, unit directions and
    assigned watts. Only intercepted packets with calibrated optical constants
    supply the insulated heat solver. An uncalibrated hit has unresolved
    energy. Smooth, unpolarized reflection represents the clean opaque metal
    model. Oxide, roughness, coatings and environmental heat loss are outside
    the specified fixture.
    """
    from camera_designer.studio_conductor_surface import conductor_fresnel
    from diagram_thermal import expose, thermal_card

    wave, origin, rays, power = (np.asarray(x, dtype=float) for x in (wave_m, origin_m, direction, power_w))
    if (wave.ndim != 1 or power.shape != wave.shape or origin.shape != (wave.size, 3)
            or rays.shape != origin.shape or not all(np.isfinite(x).all() for x in (wave, origin, rays, power))
            or not np.isfinite([exposure_s, cool_s]).all() or exposure_s <= 0. or cool_s < 0.
            or np.any(wave <= 0.) or np.any(power < 0.) or not np.allclose(np.linalg.norm(rays, axis=1), 1., atol=1.e-7)):
        raise ValueError("Expected finite exit packets, unit directions, nonnegative watts and valid exposure times")
    if len(grid_shape) != 3 or any(not isinstance(v, (int, np.integer)) or v < 2 for v in grid_shape):
        raise ValueError("A thermal grid needs at least two cells per dimension")
    labels = wave * 1.e9 if channel is None else np.asarray(channel)
    if labels.shape != wave.shape:
        raise ValueError("A channel label is required for every supplied packet")
    nk, source = _conductor(card["material"])
    landing, yz, world, bounce, cosine = _front_hits(card, origin, rays)
    nm = wave * 1.e9
    calibrated = landing & (nm >= nk[0, 0]) & (nm <= nk[-1, 0])
    n = np.interp(nm[calibrated], nk[:, 0], nk[:, 1])
    k = np.interp(nm[calibrated], nk[:, 0], nk[:, 2])
    reflected = np.zeros_like(power)
    heat = np.zeros_like(power)
    reflected[calibrated] = power[calibrated] * conductor_fresnel(n, k, cosine[calibrated])
    heat[calibrated] = power[calibrated] - reflected[calibrated]
    unresolved = landing & ~calibrated
    bands = []
    for label in np.unique(labels):
        belongs = labels == label
        bands.append(dict(channel=np.asarray(label).item(), wavelengths_nm=np.unique(nm[belongs]).tolist(),
                          exit_w=float(power[belongs].sum()), missed_w=float(power[belongs & ~landing].sum()),
                          incident_w=float(power[belongs & landing].sum()), reflected_w=float(reflected[belongs].sum()),
                          absorbed_w=float(heat[belongs].sum()), unresolved_w=float(power[belongs & unresolved].sum())))
    absorbed_j = float(heat.sum() * exposure_s)
    if absorbed_j > 0.:
        warm = heat > 0.
        assembly = thermal_card(card, grid_shape)
        state, = assembly.states.values()
        # The constant-property insulated equation is linear in temperature
        # rise. Advance that variable so small doses are not lost to rounding
        # when repeatedly adding increments to the room-temperature datum.
        state.temperature_k.fill(0.)
        thermal = expose(assembly, yz[warm], heat[warm],
                         absorbed_j=absorbed_j, exposure_s=exposure_s, cool_s=cool_s)
    else:
        thermal = dict(shape=list(grid_shape), material=card["material"], absorbed_j=0.,
                       exposure_s=exposure_s, cool_s=cool_s, peak_k=0., final_peak_k=0., stored_j=0.,
                       rise_k=np.zeros(grid_shape), watts=np.zeros(grid_shape))
    thermal["conservation_error_j"] = abs(thermal["stored_j"] - absorbed_j)
    luminous = reflected > 0.
    totals = dict(exit_w=float(power.sum()), incident_w=float(power[landing].sum()),
                  missed_w=float(power[~landing].sum()), reflected_w=float(reflected.sum()),
                  absorbed_w=float(heat.sum()), unresolved_w=float(power[unresolved].sum()))
    return dict(schema="delivery-metal-witness-v1", material=card["material"], optical_source=source,
                exposure_s=exposure_s, cool_s=cool_s, totals=totals, per_channel=bands, hit=landing, hit_m=world,
                thermal=thermal, reflected=dict(wave_m=wave[luminous], origin_m=world[luminous[landing]],
                direction=rays[luminous] @ bounce, power_w=reflected[luminous], channel=labels[luminous]))
