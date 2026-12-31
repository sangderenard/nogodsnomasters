"""SymPy -> AbstractTensor radiative transfer equations for adaptive volumetric light.

Follows the exact Grand Tensor Press compilation pattern
(``grand_tensor_press_material.py``): every physical law is authored once in
SymPy, lowered through ``compile_sympy_equations`` and
``symbolic_abstract_tensor_source`` into ``AbstractTensor`` operations, and then
composed into fixed-bin batched brick kernels for native LLVM execution.

Physical references:
  * Henyey & Greenstein (1941): anisotropic scattering phase function p(mu, g).
  * Jarosz et al. (2011): photon-beam Gaussian cross-section with Beer-Lambert
    transmittance along finite beam segments.
  * Hillaire (SIGGRAPH 2015, Frostbite): energy-conserving analytic slab
    integration ``(1 - exp(-sigma_t * ds)) / sigma_t`` and neighborhood
    variance-clamped temporal EMA.
"""
from __future__ import annotations

from functools import lru_cache
import math


@lru_cache(maxsize=1)
def volumetric_stages():
    """Materialize the authored SymPy radiative-transfer equations as AbstractTensor ops."""
    import sympy as sp
    from src.common.tensors import AbstractTensor
    from src.compiler.symbolic_equation_compiler import SymbolicPublication, compile_sympy_equations
    from src.compiler.vehicle_python_compilation import symbolic_abstract_tensor_source

    (
        cos_theta, g,
        flux, beam_r2, d_perp2, beam_s, sigma_t, albedo, phase,
        lamp_power, dist2, dist, cone_gain,
        accum_rad, accum_trans, inscatter, ds,
        prev_rad, curr_rad, mean_rad, std_rad, gamma, alpha_ema,
    ) = sp.symbols(
        "cos_theta g "
        "flux beam_r2 d_perp2 beam_s sigma_t albedo phase "
        "lamp_power dist2 dist cone_gain "
        "accum_rad accum_trans inscatter ds "
        "prev_rad curr_rad mean_rad std_rad gamma alpha_ema",
        real=True,
    )

    four_pi = sp.Float(4.0 * math.pi)
    pi_val = sp.Float(math.pi)
    eps = sp.Float(1e-9)

    # 1. Henyey-Greenstein phase function (exact normalized over 4*pi steradians).
    hg_denom = sp.Pow(1 + g * g - 2 * g * cos_theta + eps, sp.Rational(3, 2))
    hg_expr = (1 - g * g) / (four_pi * hg_denom)

    # 2. Analytic collimated laser / photon-beam volumetric in-scattering at one voxel.
    #    Gaussian beam profile normalized to unit integral across the beam cross-section:
    #    I(d_perp) = flux / (pi * r_b^2) * exp(-d_perp^2 / r_b^2)
    beam_expr = (
        (flux / (pi_val * (beam_r2 + eps)))
        * sp.exp(-d_perp2 / (beam_r2 + eps))
        * sp.exp(-sigma_t * beam_s)
        * (albedo * sigma_t)
        * phase
    )

    # 3. Point / cone Studio lamp single-scattering contribution at one voxel.
    lamp_expr = (
        (lamp_power * cone_gain / (four_pi * (dist2 + eps)))
        * sp.exp(-sigma_t * dist)
        * (albedo * sigma_t)
        * phase
    )

    # 4. Hillaire (SIGGRAPH 2015) energy-conserving analytic slab step transmittance
    #    and scattered radiance increment. Uses exact (1 - exp(-tau)) / sigma_t with
    #    smooth small-tau Taylor continuation when sigma_t * ds is tiny.
    tau = sigma_t * ds
    trans_step_expr = sp.exp(-tau)
    # Exact analytical ratio (1 - exp(-tau)) / (sigma_t + eps) matches ds as sigma_t -> 0
    # when guarded by the first-order Pade/series factor: ds / (1 + 0.5*tau + tau^2/6)
    # matches (1 - exp(-tau))/sigma_t to <1e-5 for tau < 0.05 and we use exact form via
    # smooth switch weight w = tau^2 / (tau^2 + 1e-8).
    exact_len = (1 - trans_step_expr) / (sigma_t + eps)
    taylor_len = ds * (1 - sp.Rational(1, 2) * tau + sp.Rational(1, 6) * tau * tau)
    w_exact = (tau * tau) / (tau * tau + sp.Float(1e-8))
    eff_len = w_exact * exact_len + (1 - w_exact) * taylor_len
    rad_next_expr = accum_rad + accum_trans * inscatter * eff_len
    trans_next_expr = accum_trans * trans_step_expr

    # 5. Smooth temporal EMA update (history clamping happens in AbstractTensor clamp
    #    using neighborhood mean +/- gamma * std before calling blend).
    ema_expr = (1 - alpha_ema) * prev_rad + alpha_ema * curr_rad

    equations = (
        ("hg_phase", hg_expr),
        ("beam_inscatter", beam_expr),
        ("lamp_inscatter", lamp_expr),
        ("slab_rad_next", rad_next_expr),
        ("slab_trans_next", trans_next_expr),
        ("temporal_ema", ema_expr),
    )

    stages, sources = {}, []
    for name, expression in equations:
        entry = f"vol_{name}"
        output = f"{entry}_out"
        equation = sp.Eq(sp.Symbol(output, real=True), expression, evaluate=False)
        compilation = compile_sympy_equations(
            (equation,),
            name=entry,
            dtype="float64",
            publications=(SymbolicPublication(output, f"optics.volumetric.{name}"),),
        )
        parameters = tuple(compilation.function.metadata["argument_names"])
        source = symbolic_abstract_tensor_source(compilation, entry)
        namespace = {"AbstractTensor": AbstractTensor}
        exec(source, namespace)
        stages[name] = (namespace[entry], parameters)
        sources.append(source)
    return stages, "\n".join(sources)


def apply_volumetric_stage(stages, name: str, **ports):
    """Evaluate one compiled SymPy->AbstractTensor radiative transfer stage."""
    stage, parameters = stages[name]
    return stage(*(ports[parameter] for parameter in parameters))


def beam_brick_batch_law(
    vx, vy, vz,
    cam_x, cam_y, cam_z,
    p0x, p0y, p0z,
    dx, dy, dz,
    beam_len, beam_r2,
    flux_r, flux_g, flux_b,
    sigma_t, albedo, g,
    *,
    stages,
):
    """Whole-batch adaptive brick beam-scattering kernel in pure AbstractTensor ops.

    All tensor shapes are static for one compiled ``(batch_bricks, voxels_per_brick,
    beams_per_brick)`` bin, matching the Grand Press compiled-bin architecture:
      * ``vx, vy, vz``: ``(B, V, 1)`` voxel centres in world metres
      * ``cam_x, cam_y, cam_z``: ``(1, 1, 1)`` camera eye in world metres
      * ``p0x..dz, beam_len, beam_r2, flux_r..b``: ``(B, 1, K)`` beam segments
      * ``sigma_t, albedo, g``: ``(B, V, 1)`` local participating medium parameters

    Returns ``(rad_r, rad_g, rad_b)`` each of shape ``(B, V)``: in-scattered
    spectral radiance density ``sigma_s * L_i`` in ``W / (m^3 * sr)`` summed across
    the ``K`` beams intersecting each brick.
    """
    # Vector from beam origin p0 to voxel centre v.
    rx = vx - p0x
    ry = vy - p0y
    rz = vz - p0z

    # Axial coordinate s along the finite beam segment [0, beam_len].
    s_raw = rx * dx + ry * dy + rz * dz
    s = s_raw.clamp(min=0.0)
    # Upper clamp s <= beam_len using AbstractTensor clamp-free min identity:
    # min(s, L) = L - clamp(L - s, min=0)
    s = beam_len - (beam_len - s).clamp(min=0.0)

    # Perpendicular squared distance from voxel to beam centreline.
    qx = rx - s * dx
    qy = ry - s * dy
    qz = rz - s * dz
    d_perp2 = qx * qx + qy * qy + qz * qz

    # Unit view direction from voxel toward camera (for Henyey-Greenstein cos_theta).
    tox = cam_x - vx
    toy = cam_y - vy
    toz = cam_z - vz
    inv_to = 1.0 / (tox * tox + toy * toy + toz * toz + 1e-12).sqrt()
    cos_theta = dx * (tox * inv_to) + dy * (toy * inv_to) + dz * (toz * inv_to)

    phase = apply_volumetric_stage(stages, "hg_phase", cos_theta=cos_theta, g=g)
    rad_r = apply_volumetric_stage(
        stages, "beam_inscatter",
        flux=flux_r, beam_r2=beam_r2, d_perp2=d_perp2, beam_s=s,
        sigma_t=sigma_t, albedo=albedo, phase=phase,
    ).sum(dim=2)
    rad_g = apply_volumetric_stage(
        stages, "beam_inscatter",
        flux=flux_g, beam_r2=beam_r2, d_perp2=d_perp2, beam_s=s,
        sigma_t=sigma_t, albedo=albedo, phase=phase,
    ).sum(dim=2)
    rad_b = apply_volumetric_stage(
        stages, "beam_inscatter",
        flux=flux_b, beam_r2=beam_r2, d_perp2=d_perp2, beam_s=s,
        sigma_t=sigma_t, albedo=albedo, phase=phase,
    ).sum(dim=2)
    return rad_r, rad_g, rad_b


def temporal_variance_clamp(prev_rad, curr_rad, mean_rad, std_rad, gamma, alpha_ema, *, stages):
    """Neighborhood variance-clamped EMA (Hillaire / Wronski volumetric TAA)."""
    lo = mean_rad - gamma * std_rad
    hi = mean_rad + gamma * std_rad
    # clamp(prev, lo, hi) = hi - clamp(hi - (lo + clamp(prev - lo, 0)), 0)
    clamped = lo + (prev_rad - lo).clamp(min=0.0)
    clamped = hi - (hi - clamped).clamp(min=0.0)
    return apply_volumetric_stage(
        stages, "temporal_ema",
        prev_rad=clamped, curr_rad=curr_rad, alpha_ema=alpha_ema,
    )


__all__ = [
    "apply_volumetric_stage",
    "beam_brick_batch_law",
    "temporal_variance_clamp",
    "volumetric_stages",
]
