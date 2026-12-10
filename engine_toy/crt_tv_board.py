"""TV receiver board and video station: SymPy laws for a generic set on this tube.

One row = one board instance advancing one sample interval dt. Every port is a
column named for what it connects to, so the boards compose by name in a dt
system (`examples/llvm_dt_system.dt_system`, pieces in causal order, the
sequential schedule) or by FIFOs on a Nodus canvas. An output `x_next` is the
value of column `x` from that point of the step on: the dt system writes it
to the column at once, so a later piece reads it in the same step (state
carried to the next step is the same rule). The station writes `tv_input`;
the receiver reads it and writes the yoke driver's inputs
(`h_drive_edge_time`, `v_input`, crt_yoke_driver) and the tube's (`blank`,
`grid_voltage`, crt_emitter `crt_supply`); the yoke coupling turns the
driver's coil currents into the tube's `h_current` / `v_current`.

The raster is a 64 x 48 slow-scan one, the size the simulation runs in real
time; every time constant and pot is scaled with it (crt_scope_panel.PARAMS).

Station: a picture encoded as composite video. A line is `station_pixels` of
active video, a front porch, the sync tip (below black: blacker than black)
and a back porch; a field is `station_lines` active lines and
`station_blank_lines` of vertical blanking, `station_vsync_lines` of them broad
sync pulses (sync level the whole line except its front porch, so their
falling edges keep the horizontal timing). The position advances by
pixel_rate * dt. `station_video` is the picture's luminance (0..1) at this
position: the caller's lookup, from the last step's position outputs.

Receiver: a direct-sync set. Sync separator (a threshold below black); a
horizontal and a vertical relaxation oscillator, each free-running at its
HOLD frequency and fired early by sync only inside a pull window at the end
of its trace, so a hold set too fast tears the picture and too slow lets it
roll; vertical sync is the separated sync through an RC integrator, which
only the broad pulses charge past threshold. The horizontal oscillator's edge
opens the flyback stage's switch (`h_drive_edge_time`, seconds into the
interval; 2 dt when it does not fire); the vertical oscillator's ramp is the
vertical amplifier's input (`v_input`, volts). Retrace blanking comes from the
flyback stage's retrace (`h_mode`) and the vertical oscillator's. The video
amplifier is DC-restored to the black level and drives the grid.

Yoke coupling: the coil currents plus the DC centring currents through the
yoke (`h_centre_current`, `v_centre_current`).
"""
import sympy as sp

V = {}
SYSTEM = []


def sym(name):
    if name not in V:
        V[name] = sp.Symbol(name, real=True)
    return V[name]


def let(name, expr):
    SYSTEM.append(sp.Eq(sym(name), expr, evaluate=False))
    return sym(name)


s = sym
dt = s("dt")

# ------------------------------------------------------------------ station
xpos, lpos = s("station_pixel"), s("station_line")
n_px, fp = s("station_pixels"), s("station_front_porch")
sync_w, bp = s("station_sync_width"), s("station_back_porch")
line_len = n_px + fp + sync_w + bp
field_len = s("station_lines") + s("station_blank_lines")
x_adv = xpos + dt*s("station_pixel_rate")
wrap = x_adv >= line_len
let("station_pixel_next", sp.Piecewise((x_adv - line_len, wrap), (x_adv, True)))
let("station_line_next", sp.Piecewise((sp.Piecewise((0, lpos + 1 >= field_len), (lpos + 1, True)), wrap),
                                      (lpos, True)))
front = sp.And(xpos >= n_px, xpos < n_px + fp)
hsync = sp.And(xpos >= n_px + fp, xpos < n_px + fp + sync_w)
vstart = s("station_lines") + s("station_vsync_start")
vsync = sp.And(lpos >= vstart, lpos < vstart + s("station_vsync_lines"))
video = sp.Min(sp.Max(s("station_video"), 0), 1)
let("tv_input_next", sp.Piecewise(
    (s("sync_tip_level"), sp.Or(hsync, sp.And(vsync, sp.Not(front)))),
    (s("black_level") + video*(s("white_level") - s("black_level")),
     sp.And(xpos < n_px, lpos < s("station_lines"))),
    (s("blanking_level"), True)))

# ----------------------------------------------------------------- receiver
tv_in = s("tv_input")
sync = sp.Piecewise((1, tv_in < s("tv_sync_threshold")), (0, True))
let("tv_sync_next", sync)
edge = sp.And(sp.Eq(sync, 1), sp.Eq(s("tv_sync"), 0))
k_int = 1 - sp.exp(-dt/s("tv_v_integrator_time"))
integ = let("tv_v_integrator_next", s("tv_v_integrator") + (sync - s("tv_v_integrator"))*k_int)


def oscillator(axis, hold, retrace, fired_by):
    """A relaxation oscillator: trace at `hold` Hz, recovery over `retrace` s."""
    ph, md = s(f"tv_{axis}_phase"), s(f"tv_{axis}_mode")
    trace = ph + dt*s(hold)
    back = ph + dt/s(retrace)
    natural = trace >= 1
    pulled = sp.And(fired_by, trace >= 1 - s(f"tv_{axis}_window"))
    fire = sp.Or(natural, pulled)
    done = back >= 1
    let(f"tv_{axis}_mode_next", sp.Piecewise((sp.Piecewise((1, fire), (0, True)), sp.Eq(md, 0)),
                                             (sp.Piecewise((0, done), (1, True)), True)))
    let(f"tv_{axis}_phase_next", sp.Piecewise((sp.Piecewise((0, fire), (trace, True)), sp.Eq(md, 0)),
                                              (sp.Piecewise((0, done), (back, True)), True)))
    when = sp.Piecewise(((1 - ph)/s(hold), sp.And(sp.Eq(md, 0), natural)),
                        (0, sp.And(sp.Eq(md, 0), pulled)), (2*dt, True))
    ramp = sp.Piecewise((2*ph - 1, sp.Eq(md, 0)), (1 - 2*ph, True))   # trace across, retrace back
    return when, ramp, md


h_when, _h_ramp, _h_md = oscillator("h", "tv_h_hold", "tv_h_retrace", edge)
_v_when, v_ramp, v_md = oscillator("v", "tv_v_hold", "tv_v_retrace", integ > s("tv_v_threshold"))
let("h_drive_edge_time_next", h_when)
let("v_input_next", s("tv_v_center") - s("tv_height")*v_ramp)        # top line first
let("blank_next", sp.Piecewise((1, sp.Or(sp.Eq(s("h_mode"), 1), sp.Eq(v_md, 1))), (0, True)))
let("grid_voltage_next", s("tv_brightness") + s("tv_contrast")*(tv_in - s("black_level")))

# ------------------------------------------------------------ yoke coupling
let("h_current_next", s("h_yoke_current") + s("h_centre_current"))
let("v_current_next", s("v_yoke_current") + s("v_centre_current"))

STAGES = (
    ("tv_station", ["station_pixel_next", "station_line_next", "tv_input_next"]),
    ("tv_receiver", ["tv_sync_next", "tv_v_integrator_next", "tv_h_mode_next", "tv_h_phase_next",
                     "tv_v_mode_next", "tv_v_phase_next", "h_drive_edge_time_next", "v_input_next",
                     "blank_next", "grid_voltage_next"]),
    ("tv_yoke_coupling", ["h_current_next", "v_current_next"]),
)


def stage_laws():
    definitions = {eq.lhs: eq.rhs for eq in SYSTEM}
    laws, earlier = {}, set()
    for stage, outputs in STAGES:
        memo = {}

        def expand(symbol):
            if symbol not in definitions or str(symbol) in earlier:
                return symbol
            if symbol not in memo:
                rhs = definitions[symbol]
                memo[symbol] = rhs.xreplace({f: expand(f) for f in rhs.free_symbols})
            return memo[symbol]

        laws[stage] = tuple(sp.Eq(sym(n), expand(sym(n)), evaluate=False) for n in outputs)
        earlier |= set(outputs)
    return laws
