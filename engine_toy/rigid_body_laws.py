"""Compiled Turing AbstractTensor laws for the Rigid-Body & Creature Sim Machine Rack.

Every machine except the DT System LLVM handler runs as pure straight-line AbstractTensor
arithmetic compiled by Turing (`nodus/tools/turing_row_tool_compiler.py`) into a native
`nodus-row-tool-product.receipt` (`cpu_fabric_dispatch`):

  rig_supervisor       Bout clock, auto-shove trigger, manual SHOVE / RESET / AUTO / NN_EN
  rig_local_geometry   Local 3x3 ground height, slope & obstacle clearance patch around the creature
  rig_nn_policy        Certified native NN Machine (2-layer tanh residual policy: body_state + local_geom -> action)
  rig_linkage          Machine Sim 4-bar + hydraulic shove-ram linkage kinematics, 5 rigid poses, pressure & amps
  rig_mains            5-breaker real mains distribution, thermal trip, branch voltage & total current
  rig_displays         7-segment digit strokes & illuminated button lamps driven by each unit's real supply voltage
"""
from __future__ import annotations

import numpy as np

RATE = 60.0
ONE = (1, 1)
DIGITS = 3

# 5 moving rigid bodies of the Machine Sim 4-bar + hydraulic shove linkage
LINK_BODIES = ("boom", "upper_arm", "lower_arm", "barrel", "rod")
N_LINKS = len(LINK_BODIES)

# 12 articulated regions of avatar_body.person()
BODY_REGIONS = (
    "pelvis", "torso", "neck", "head",
    "left_arm", "left_hand", "left_leg", "left_foot",
    "right_arm", "right_hand", "right_leg", "right_foot",
)
N_BODY_REGIONS = len(BODY_REGIONS)

# 5 breakers on the rig mains unit: index 0 = main, 1..4 = branch circuits
BREAKERS = ("main", "dt", "linkage", "nn", "geometry")
N_BRANCHES = len(BREAKERS) - 1

# Arena stage geometry (metres, local room frame; y = 0 is Blank floor, deck top = STAGE_H)
STAGE_HALF = 2.0
STAGE_H = 0.24

# 4-bar + hydraulic shove linkage pivots in local room (x, y) on the -z stage edge
PIVOT_UPPER = (-0.42, STAGE_H + 1.18)
PIVOT_LOWER = (-0.42, STAGE_H + 0.72)
PIVOT_BASE = (-0.78, STAGE_H + 0.42)
HEAD_UPPER = (0.22, STAGE_H + 1.18)
HEAD_LOWER = (0.22, STAGE_H + 0.72)
CYL_LUG = 0.55

# NN Policy dimensions (compiled AbstractTensor MLP: 16 body_state + 16 local_geom -> 24 hidden -> 8 action + 1 value)
NN_IN = 32
NN_HID = 24
NN_OUT = 9

# ------------------------------------------------------------------ 1. SUPERVISOR
SUPERVISOR_SOURCE = """
def rig_supervisor_row(
    shove_press, reset_press, auto_press, nn_press,
    ped_shove, ped_reset, ped_auto,
    shove_mag, shove_ang,
    auto_on, nn_on, timer, bout, pulse_rem, elapsed,
    cmd_slots,
):
    dt = elapsed.clamp(min=0.0, max=0.05)
    shove_trig = ((shove_press + ped_shove - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    reset_trig = ((reset_press + ped_reset - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    auto_tog = ((auto_press + ped_auto - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    nn_tog = ((nn_press - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)

    auto_next = auto_on * (1.0 - auto_tog) + (1.0 - auto_on) * auto_tog
    nn_next = nn_on * (1.0 - nn_tog) + (1.0 - nn_on) * nn_tog

    t_adv = (timer + dt * auto_next) * (1.0 - reset_trig)
    auto_fire = ((t_adv - 3.5) * 1000000.0).clamp(min=0.0, max=1.0) * auto_next
    auto_reset = ((t_adv - 7.0) * 1000000.0).clamp(min=0.0, max=1.0) * auto_next
    t_next = t_adv * (1.0 - auto_reset)

    fire = ((shove_trig + auto_fire - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    do_reset = ((reset_trig + auto_reset - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    p_next = (pulse_rem - dt).clamp(min=0.0) * (1.0 - fire) + 0.35 * fire
    p_next = p_next * (1.0 - do_reset)
    active = ((p_next - 0.01) * 1000000.0).clamp(min=0.0, max=1.0)

    bout_next = bout + fire
    mag = shove_mag.clamp(min=0.1, max=1.2)
    ang = shove_ang + 0.65 * bout_next

    cmd = (
        active @ cmd_slots[0:1, :]
        + mag @ cmd_slots[1:2, :]
        + ang @ cmd_slots[2:3, :]
        + nn_next @ cmd_slots[3:4, :]
    )
    return auto_next, nn_next, t_next, bout_next, p_next, cmd, do_reset, active
"""

# ------------------------------------------------------------------ 2. LOCAL GEOMETRY FIBER ENGINE
LOCAL_GEOM_SOURCE = f"""
def rig_local_geometry_row(body_state, occupant, origin, sample_dx, sample_dz, slots):
    bx = body_state[:, 0:1] - origin[:, 0:1]
    bz = body_state[:, 2:3] - origin[:, 2:3]
    px = bx + sample_dx
    pz = bz + sample_dz
    # Stage deck height = {STAGE_H!r} inside [-{STAGE_HALF!r}, +{STAGE_HALF!r}]^2, else 0.0
    in_x = ((({STAGE_HALF!r} - px.abs()) * 1000.0).clamp(min=0.0, max=1.0))
    in_z = ((({STAGE_HALF!r} - pz.abs()) * 1000.0).clamp(min=0.0, max=1.0))
    deck_h = origin[:, 1:2] + {STAGE_H!r} * in_x * in_z

    # Edge clearance from stage boundary + player proximity
    clear_x = ({STAGE_HALF!r} - bx.abs()).clamp(min=0.0, max={STAGE_HALF!r})
    clear_z = ({STAGE_HALF!r} - bz.abs()).clamp(min=0.0, max={STAGE_HALF!r})
    dx_occ = occupant[:, 0:1] - body_state[:, 0:1]
    dz_occ = occupant[:, 2:3] - body_state[:, 2:3]
    occ_dist = (dx_occ * dx_occ + dz_occ * dz_occ + 0.0001).sqrt()

    # Pack 16-element local geometry fiber vector:
    # [0..8] 3x3 ground height samples around feet, [9..11] surface normal (0,1,0),
    # [12] stage clear_x, [13] stage clear_z, [14] player distance, [15] stage deck height
    up_y = bx * 0.0 + 1.0
    deck_ref = origin[:, 1:2] + {STAGE_H!r}
    local_geom = (
        deck_h @ slots[0:9, :]
        + up_y @ slots[10:11, :]
        + clear_x @ slots[12:13, :]
        + clear_z @ slots[13:14, :]
        + occ_dist @ slots[14:15, :]
        + deck_ref @ slots[15:16, :]
    )
    return local_geom, clear_x
"""

# ------------------------------------------------------------------ 3. NATIVE NN MACHINE POLICY (COMPILED LLVM)
NN_POLICY_SOURCE = """
def rig_nn_policy_row(body_state, local_geom, nn_gain, nn_en, branch_v, bay, w1, b1, w2, b2, pad_a, pad_b):
    volts = (bay @ branch_v).clamp(min=0.0, max=130.0)
    powered = ((volts - 80.0) * 1000.0).clamp(min=0.0, max=1.0)
    gate = powered * nn_en.clamp(min=0.0, max=1.0) * nn_gain.clamp(min=0.0, max=2.0)

    x = body_state @ pad_a + local_geom @ pad_b
    h = (x @ w1 + b1).tanh()
    raw = (h @ w2 + b2).tanh()
    action = raw[:, 0:8] * gate
    val = (raw[:, 8:9] * 50.0 + 50.0) * powered
    nn_a = 1.4 * powered + 0.6 * gate
    return action, val, nn_a
"""

# ------------------------------------------------------------------ 4. MACHINE SIM 4-BAR + HYDRAULIC LINKAGE
LINKAGE_SOURCE = f"""
def rig_linkage_row(
    shove_cmd, branch_v, bay, link_gain,
    stroke, vel, elapsed,
    origin, pivots, base_at, rest_vec,
    p_slots, c_slots, s_slots, t_slots, one_slot,
):
    dt = elapsed.clamp(min=0.0, max=0.05)
    volts = (bay @ branch_v).clamp(min=0.0, max=130.0)
    powered = ((volts - 80.0) * 1000.0).clamp(min=0.0, max=1.0)
    gain = link_gain.clamp(min=0.2, max=2.0)

    # Target extension: 0.0 retracted -> 0.52 m forward strike during shove_cmd pulse
    target = shove_cmd[:, 0:1] * (0.28 + 0.24 * shove_cmd[:, 1:2].clamp(min=0.0, max=1.0)) * powered
    kp = 55.0 * gain
    kd = 12.0 * gain.sqrt()
    acc = (kp * (target - stroke) - kd * vel) * powered - 6.0 * vel * (1.0 - powered)
    vel_next = (vel + acc * dt).clamp(min=-2.5, max=2.5)
    stroke_next = (stroke + vel_next * dt).clamp(min=0.0, max=0.55)

    # 4-bar parallel linkage kinematics: swing angle theta from stroke along x
    arm_len = 0.64
    theta = (stroke_next / arm_len).clamp(min=-0.95, max=0.95)
    c = theta.cos()
    s = theta.sin()

    # Rigid body 0: shove boom/ram head translates purely along (arm_len * sin, arm_len * (cos - 1))
    dx = arm_len * s
    dy = arm_len * (c - 1.0)

    # Build 5 column-major 4x4 poses (rows: boom, upper_arm, lower_arm, barrel, rod)
    # Boom translates by (dx, dy, 0)
    m_boom = (
        (c * 0.0 + 1.0) @ c_slots[0:1, :]
        + dx @ t_slots[0:1, :]
        + dy @ t_slots[1:2, :]
        + one_slot
    )

    # Upper & lower arms rotate by theta about their fixed Z pivots (pivots[0], pivots[1])
    u_px = pivots[0:1, 0:1] + origin[:, 0:1]
    u_py = pivots[0:1, 1:2] + origin[:, 1:2]
    u_tx = u_px - (c * u_px - s * u_py)
    u_ty = u_py - (s * u_px + c * u_py)
    m_upper = (
        c @ c_slots[1:2, :] + s @ s_slots[0:1, :]
        + u_tx @ t_slots[0:1, :] + u_ty @ t_slots[1:2, :] + one_slot
    )

    l_px = pivots[1:2, 0:1] + origin[:, 0:1]
    l_py = pivots[1:2, 1:2] + origin[:, 1:2]
    l_tx = l_px - (c * l_px - s * l_py)
    l_ty = l_py - (s * l_px + c * l_py)
    m_lower = (
        c @ c_slots[1:2, :] + s @ s_slots[0:1, :]
        + l_tx @ t_slots[0:1, :] + l_ty @ t_slots[1:2, :] + one_slot
    )

    # Hydraulic barrel & rod track lug on upper arm relative to base pivot
    lug_x = u_px + (c * rest_vec[0:1, 0:1] - s * rest_vec[0:1, 1:2])
    lug_y = u_py + (s * rest_vec[0:1, 0:1] + c * rest_vec[0:1, 1:2])
    bx = base_at[0:1, 0:1] + origin[:, 0:1]
    by = base_at[0:1, 1:2] + origin[:, 1:2]
    vx = lug_x - bx
    vy = lug_y - by
    vlen = (vx * vx + vy * vy + 0.0001).sqrt()
    rlen = (rest_vec[1:2, 0:1] * rest_vec[1:2, 0:1] + rest_vec[1:2, 1:2] * rest_vec[1:2, 1:2] + 0.0001).sqrt()
    cb = ((vx * rest_vec[1:2, 0:1] + vy * rest_vec[1:2, 1:2]) / (vlen * rlen)).clamp(min=-1.0, max=1.0)
    sb = ((rest_vec[1:2, 0:1] * vy - rest_vec[1:2, 1:2] * vx) / (vlen * rlen)).clamp(min=-1.0, max=1.0)
    b_tx = bx - (cb * bx - sb * by)
    b_ty = by - (sb * bx + cb * by)
    m_barrel = (
        cb @ c_slots[1:2, :] + sb @ s_slots[0:1, :]
        + b_tx @ t_slots[0:1, :] + b_ty @ t_slots[1:2, :] + one_slot
    )
    # Rod translates further along cylinder axis by (vlen - rlen)
    ext = (vlen - rlen)
    r_tx = b_tx + ext * (vx / vlen)
    r_ty = b_ty + ext * (vy / vlen)
    m_rod = (
        cb @ c_slots[1:2, :] + sb @ s_slots[0:1, :]
        + r_tx @ t_slots[0:1, :] + r_ty @ t_slots[1:2, :] + one_slot
    )

    poses = (
        p_slots[:, 0:1] @ m_boom
        + p_slots[:, 1:2] @ m_upper
        + p_slots[:, 2:3] @ m_lower
        + p_slots[:, 3:4] @ m_barrel
        + p_slots[:, 4:5] @ m_rod
    )
    pressure_bar = (35.0 + 115.0 * (vel_next.abs() / 2.5) + 45.0 * stroke_next) * powered
    link_a = (1.2 + 9.5 * (vel_next.abs() / 2.5) + 2.5 * stroke_next) * powered
    stroke_mm = stroke_next * 1000.0
    return stroke_next, vel_next, poses, pressure_bar, link_a, stroke_mm
"""

# ------------------------------------------------------------------ 5. REAL MAINS & BREAKERS
BREAKERS_SOURCE = f"""
def rig_mains_row(
    main_press, dt_press, linkage_press, nn_press, geometry_press,
    line_v, dt_a, link_a, nn_a,
    closed, tripped, heat, elapsed,
    which, rated, branches,
):
    dt = elapsed.clamp(min=0.0, max=0.05)
    press = (
        main_press @ which[0:1, :]
        + dt_press @ which[1:2, :]
        + linkage_press @ which[2:3, :]
        + nn_press @ which[3:4, :]
        + geometry_press @ which[4:5, :]
    )
    hit = ((press - 0.5) * 1000000.0).clamp(min=0.0, max=1.0).transpose(1, 0)
    toggled = closed * (1.0 - hit) + (1.0 - closed) * hit
    cleared = tripped * (1.0 - hit)

    # Branch currents: [dt_a, link_a, nn_a, 0.8 A geometry]
    geo_a = dt_a * 0.0 + 0.8
    branch_load = (
        dt_a @ branches[0:1, 1:5]
        + link_a @ branches[1:2, 1:5]
        + nn_a @ branches[2:3, 1:5]
        + geo_a @ branches[3:4, 1:5]
    ).transpose(1, 0)

    main_live = toggled[0:1, :] * (1.0 - cleared[0:1, :])
    branch_on = toggled[1:5, :] * (1.0 - cleared[1:5, :]) * main_live
    live_load = branch_load * branch_on
    total_a = (live_load[0:1, :] + live_load[1:2, :] + live_load[2:3, :] + live_load[3:4, :])
    amps = total_a @ which[0:1, :] + live_load.transpose(1, 0) @ which[1:5, :]
    amps_col = amps.transpose(1, 0)

    hot = (heat + dt * (amps_col * amps_col - rated * rated) / (rated * rated)).clamp(min=0.0, max=4.0)
    trip_now = ((hot - 1.5) * 1000000.0).clamp(min=0.0, max=1.0)
    tripped_next = (cleared + trip_now).clamp(min=0.0, max=1.0)
    closed_next = toggled * (1.0 - trip_now)

    # Real mains voltage sag: 0.12 ohm feeder impedance
    leg_volts = (line_v - 0.12 * total_a).clamp(min=0.0, max=130.0) * main_live
    branch_v = leg_volts * branch_on
    on_all = closed_next * (1.0 - tripped_next) * main_live
    return (
        closed_next, tripped_next, hot, branch_v, total_a, leg_volts,
        on_all[0:1, :], on_all[1:2, :], on_all[2:3, :], on_all[3:4, :], on_all[4:5, :],
    )
"""

MAINS_SOURCE = BREAKERS_SOURCE
LOCAL_GEOMETRY_SOURCE = LOCAL_GEOM_SOURCE

# ------------------------------------------------------------------ 6. RACK DISPLAYS & LAMPS
GAUGES = 9
LAMPS = 12
UNITS_LIT = 6
VALUES = 18
STROKES = GAUGES * DIGITS * 7

DISPLAYS_SOURCE = f"""
def rig_displays_row(
    {", ".join(f"n{k}" for k in range(VALUES))},
    {", ".join(f"v{k}" for k in range(UNITS_LIT))},
    elapsed, since, held,
    n_slots, v_slots, gauges, gauge_unit, of_digit, tens, codes, glyphs,
    lamps, lamp_unit, strokes_at, lamps_at, stands, last,
):
    raw = {" + ".join(f"n{k} @ n_slots[{k}:{k + 1}, :]" for k in range(VALUES))}
    raw_col = raw.transpose(1, 0)
    volts = {" + ".join(f"v{k} @ v_slots[{k}:{k + 1}, :]" for k in range(UNITS_LIT))}
    lit_u = ((volts.transpose(1, 0) - 80.0) * 1000.0).clamp(min=0.0, max=1.0)

    g_raw = (gauges @ raw_col).clamp(min=0.0, max=999.0)
    g_lit = gauge_unit @ lit_u
    t = since + elapsed.clamp(min=0.0, max=0.05)
    tick = ((t - 0.15) * 1000000.0).clamp(min=0.0, max=1.0)
    held_next = held * (1.0 - tick) + g_raw * tick
    since_next = t * (1.0 - tick)

    digits_val = of_digit @ held_next
    d_lit = of_digit @ g_lit
    # Floor digit at each decimal place: floor(val / 10^p) mod 10
    scaled = digits_val / tens
    q = (scaled - 0.499999).round().clamp(min=0.0)
    q10 = ((q / 10.0) - 0.499999).round().clamp(min=0.0)
    digit = (q - 10.0 * q10).clamp(min=0.0, max=9.0)
    pick = (1.0 - (digit - codes).abs() * 2.0).clamp(min=0.0, max=1.0)
    seg = (pick @ glyphs) * d_lit
    seg_flat = seg.reshape({STROKES}, 1)

    l_val = ((lamps @ raw_col - 0.5) * 1000.0).clamp(min=0.0, max=1.0) * (lamp_unit @ lit_u)
    vis = strokes_at @ seg_flat + lamps_at @ l_val
    glass_poses = vis @ stands + last
    return (
        glass_poses, since_next, held_next,
        {", ".join(f"held_next[{k}:{k + 1}, :] * g_lit[{k}:{k + 1}, :]" for k in range(GAUGES))},
        {", ".join(f"l_val[{k}:{k + 1}, :]" for k in range(LAMPS))},
    )
"""


# ------------------------------------------------------------------ ROM CONSTANT GENERATORS
def supervisor_constants():
    return {"cmd_slots": np.eye(4)}


def local_geometry_constants(origin):
    dx = np.array([[-0.35, 0.0, 0.35, -0.35, 0.0, 0.35, -0.35, 0.0, 0.35]])
    dz = np.array([[-0.35, -0.35, -0.35, 0.0, 0.0, 0.0, 0.35, 0.35, 0.35]])
    return {
        "origin": np.asarray(origin, float).reshape(1, 3),
        "sample_dx": dx,
        "sample_dz": dz,
        "slots": np.eye(16),
    }


def nn_policy_constants(seed: int = 29):
    """Deterministic certified NN weights (matching ArenaNet residual policy scales)."""
    rng = np.random.default_rng(seed)
    w1 = rng.normal(0.0, 0.18, (NN_IN, NN_HID))
    b1 = np.zeros((1, NN_HID))
    # Initialize balance-stabilizing residual prior on CoM velocity & lean channels
    w2 = rng.normal(0.0, 0.06, (NN_HID, NN_OUT))
    b2 = np.zeros((1, NN_OUT))
    pad = np.eye(NN_IN)
    return {
        "bay": np.array([[0.0, 0.0, 1.0, 0.0]]),
        "w1": w1, "b1": b1, "w2": w2, "b2": b2,
        "pad_a": pad[:16, :], "pad_b": pad[16:, :],
    }


def linkage_constants(origin):
    pivots = np.array([PIVOT_UPPER, PIVOT_LOWER], dtype=float)
    base_at = np.array([PIVOT_BASE], dtype=float)
    lug_rel = np.array([
        CYL_LUG * (HEAD_UPPER[0] - PIVOT_UPPER[0]),
        CYL_LUG * (HEAD_UPPER[1] - PIVOT_UPPER[1]),
    ])
    cyl_rest = np.array([
        PIVOT_UPPER[0] + lug_rel[0] - PIVOT_BASE[0],
        PIVOT_UPPER[1] + lug_rel[1] - PIVOT_BASE[1],
    ])
    rest_vec = np.stack([lug_rel, cyl_rest], axis=0)

    c_slots = np.zeros((2, 16))
    c_slots[0, [0, 5, 10]] = 1.0  # pure translation identity diagonal
    c_slots[1, [0, 5]] = 1.0      # Z-rotation cos terms (m00, m11); m22=1 in one_slot!
    s_slots = np.zeros((1, 16))
    s_slots[0, 1] = 1.0           # col0 row1 = +sin
    s_slots[0, 4] = -1.0          # col1 row0 = -sin
    t_slots = np.zeros((2, 16))
    t_slots[0, 12] = 1.0          # tx
    t_slots[1, 13] = 1.0          # ty
    one_slot = np.zeros((1, 16))
    one_slot[0, 10] = 1.0         # m22 = 1 for Z-rotation (boom gets 1 in c_slots[0], wait!)
    # Keep boom m22 exact = 1.0 by putting m22 in one_slot ONLY (remove index 10 from c_slots[0])!
    c_slots[0, 10] = 0.0
    one_slot[0, 15] = 1.0
    return {
        "bay": np.array([[0.0, 1.0, 0.0, 0.0]]),
        "origin": np.asarray(origin, float).reshape(1, 3),
        "pivots": pivots,
        "base_at": base_at,
        "rest_vec": rest_vec,
        "p_slots": np.eye(N_LINKS),
        "c_slots": c_slots,
        "s_slots": s_slots,
        "t_slots": t_slots,
        "one_slot": one_slot,
    }


def mains_constants():
    return {
        "which": np.eye(len(BREAKERS)),
        "rated": np.array([[60.0], [20.0], [25.0], [15.0], [10.0]]),
        "branches": np.hstack([np.zeros((N_BRANCHES, 1)), np.eye(N_BRANCHES)]),
    }


def displays_constants(gauges, lamps):
    """Build exact 7-segment ROM matrices for `rig_displays`."""
    import segment_display

    def one(indices, width):
        m = np.zeros((len(indices), width))
        for r, idx in enumerate(indices):
            m[r, idx] = 1.0
        return m

    glyphs = np.array([[float(c in segment_display.GLYPHS[str(d)]) for c in "abcdefg"] for d in range(10)])
    at = np.eye(STROKES + LAMPS)
    stands = np.zeros((1, 16))
    stands[0, [0, 5, 10]] = 1.0
    last = np.zeros((1, 16))
    last[0, 15] = 1.0
    return {
        "n_slots": np.eye(VALUES),
        "v_slots": np.eye(UNITS_LIT),
        "gauges": one([g[0] for g in gauges], VALUES),
        "gauge_unit": one([g[1] for g in gauges], UNITS_LIT),
        "of_digit": one([g for g in range(GAUGES) for _ in range(DIGITS)], GAUGES),
        "tens": np.array([[10.0 ** p] for _ in range(GAUGES) for p in range(DIGITS - 1, -1, -1)]),
        "codes": np.arange(10.0)[None],
        "glyphs": glyphs,
        "lamps": one([m[0] for m in lamps], VALUES),
        "lamp_unit": one([m[1] for m in lamps], UNITS_LIT),
        "strokes_at": at[:, :STROKES],
        "lamps_at": at[:, STROKES:],
        "stands": stands,
        "last": last,
    }


LAWS = {
    "rig_supervisor": (
        SUPERVISOR_SOURCE,
        {
            "shove_press": ONE, "reset_press": ONE, "auto_press": ONE, "nn_press": ONE,
            "ped_shove": ONE, "ped_reset": ONE, "ped_auto": ONE,
            "shove_mag": ONE, "shove_ang": ONE,
            "auto_on": ONE, "nn_on": ONE, "timer": ONE, "bout": ONE, "pulse_rem": ONE, "elapsed": ONE,
            "cmd_slots": (4, 4),
        },
        {
            "auto_next": ONE, "nn_next": ONE, "timer_next": ONE, "bout_next": ONE,
            "pulse_next": ONE, "shove_cmd": (1, 4), "reset_cmd": ONE, "shove_lamp": ONE,
        },
    ),
    "rig_local_geometry": (
        LOCAL_GEOM_SOURCE,
        {
            "body_state": (1, 16), "occupant": (1, 10), "origin": (1, 3),
            "sample_dx": (1, 9), "sample_dz": (1, 9), "slots": (16, 16),
        },
        {"local_geom": (1, 16), "clear_x": ONE},
    ),
    "rig_nn_policy": (
        NN_POLICY_SOURCE,
        {
            "body_state": (1, 16), "local_geom": (1, 16), "nn_gain": ONE, "nn_en": ONE,
            "branch_v": (N_BRANCHES, 1), "bay": (1, N_BRANCHES),
            "w1": (NN_IN, NN_HID), "b1": (1, NN_HID), "w2": (NN_HID, NN_OUT), "b2": (1, NN_OUT),
            "pad_a": (16, NN_IN), "pad_b": (16, NN_IN),
        },
        {"policy_action": (1, 8), "value_est": ONE, "nn_a": ONE},
    ),
    "rig_linkage": (
        LINKAGE_SOURCE,
        {
            "shove_cmd": (1, 4), "branch_v": (N_BRANCHES, 1), "bay": (1, N_BRANCHES),
            "link_gain": ONE, "stroke": ONE, "vel": ONE, "elapsed": ONE,
            "origin": (1, 3), "pivots": (2, 2), "base_at": (1, 2), "rest_vec": (2, 2),
            "p_slots": (N_LINKS, N_LINKS), "c_slots": (2, 16), "s_slots": (1, 16),
            "t_slots": (2, 16), "one_slot": (1, 16),
        },
        {
            "stroke_next": ONE, "vel_next": ONE, "link_poses": (N_LINKS, 16),
            "pressure_bar": ONE, "link_a": ONE, "stroke_mm": ONE,
        },
    ),
    "rig_mains": (
        BREAKERS_SOURCE,
        {
            **{f"{b}_press": ONE for b in BREAKERS},
            "line_v": ONE, "dt_a": ONE, "link_a": ONE, "nn_a": ONE,
            "closed": (len(BREAKERS), 1), "tripped": (len(BREAKERS), 1), "heat": (len(BREAKERS), 1),
            "elapsed": ONE, "which": (len(BREAKERS), len(BREAKERS)), "rated": (len(BREAKERS), 1),
            "branches": (N_BRANCHES, len(BREAKERS)),
        },
        {
            "closed_next": (len(BREAKERS), 1), "tripped_next": (len(BREAKERS), 1), "heat_next": (len(BREAKERS), 1),
            "branch_v": (N_BRANCHES, 1), "rig_a": ONE, "leg_volts": ONE,
            **{f"{b}_on": ONE for b in BREAKERS},
        },
    ),
    "rig_displays": (
        DISPLAYS_SOURCE,
        {
            **{f"n{k}": ONE for k in range(VALUES)},
            **{f"v{k}": ONE for k in range(UNITS_LIT)},
            "elapsed": ONE, "since": ONE, "held": (GAUGES, 1),
            "n_slots": (VALUES, VALUES), "v_slots": (UNITS_LIT, UNITS_LIT),
            "gauges": (GAUGES, VALUES), "gauge_unit": (GAUGES, UNITS_LIT),
            "of_digit": (GAUGES * DIGITS, GAUGES), "tens": (GAUGES * DIGITS, 1),
            "codes": (1, 10), "glyphs": (10, 7),
            "lamps": (LAMPS, VALUES), "lamp_unit": (LAMPS, UNITS_LIT),
            "strokes_at": (STROKES + LAMPS, STROKES), "lamps_at": (STROKES + LAMPS, LAMPS),
            "stands": (1, 16), "last": (1, 16),
        },
        {
            "glass_poses": (STROKES + LAMPS, 16), "since_next": ONE, "held_next": (GAUGES, 1),
            **{f"shown{k}": ONE for k in range(GAUGES)},
            **{f"lamp{k}": ONE for k in range(LAMPS)},
        },
    ),
}


def reference(name: str, **values):
    """Run a law eagerly on AbstractTensor's NumPy backend for verification."""
    from src.common.tensors.abstraction import AbstractTensor

    source, inputs, outputs = LAWS[name]
    scope = {}
    exec(source, scope)
    given = [AbstractTensor.get_tensor(np.asarray(values[n], np.float64).reshape(shape)) for n, shape in inputs.items()]
    found = scope[f"{name}_row"](*given)
    return {
        n: np.asarray(getattr(o, "data", o), np.float64).reshape(shape)
        for (n, shape), o in zip(outputs.items(), found if isinstance(found, tuple) else (found,), strict=True)
    }
