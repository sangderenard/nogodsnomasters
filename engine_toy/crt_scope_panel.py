"""The CRT's panel controls and its tube's default operating point.

Values as the desktop launcher (E:/SpeakToMe/temp/crt-scope/launcher/
crt_scope_launcher.py, 2026-12-03) ran its law, now the law modules of the
CRT's modules (oscilloscope_parts): every PARAMS key is a column of one of
them.
`oscilloscope_parts` draws the tube from these same numbers, so the mesh and
the physics describe one tube.

CONTROLS rows are (name, step, multiplicative, label). Each is carried by
one module (a part's `controls`), so a product's fascia has a knob for each
control of the modules installed in it; `exposure` is the display's and
`station_pixel_rate` the TV station's (oscilloscope_parts.DISPLAY_CONTROLS).
"""

QE = 1.602176634e-19
#: beam samples per frame; the faceplate's radius (round tube) or half side
#: (rectangular), and the phosphor coat's, 2 mm inside it
SAMPLES = 1024
FACE_RADIUS = 0.075
PHOSPHOR_RADIUS = FACE_RADIUS - 0.002
#: the phosphor grid and the span it covers (m): the whole coat, so the
#: screen is everything the faceplate shows
GRID, SPAN = 128, 2 * PHOSPHOR_RADIUS
TEXEL = SPAN/GRID

PARAMS = dict(
    mode=0.0, phase=0.0, signal=0.0, signal_previous=0.0, trigger_level=0.0, trigger_slope=1.0,
    xy_mode=0.0, x_signal=0.0,
    # the trigger source switch: 0 INT (CH1), 1 EXT (the EXT TRIG jack)
    trigger_source=0.0, ext_trigger=0.0, ext_trigger_previous=0.0,
    sweep_time=1e-2, flyback_time=5e-4, sweep_amplitude=1.0, dt=1e-6,
    # plate amplifier gains: 200 V on the plates per input volt puts the sweep's
    # +-1 V across most of the screen (the launcher drove the yoke, at gain 0)
    x_plate=0.0, x_plate_rate=0.0, y_plate=0.0, y_plate_rate=0.0, x_gain=200.0, y_gain=200.0,
    decay_rate=4e4, ringing_frequency=2e5, slew_limit=3e7, x_position_voltage=0.0, y_position_voltage=0.0,
    supply_voltage=3000.0, supply_resistance=1e6, anode_voltage=2990.0, grid_voltage=-20.0,
    blanking_voltage=200.0,
    # the Z-axis input: volts at the jack (0 when nothing is plugged in) and
    # the Z amplifier's grid volts per input volt (+5 V cuts the beam off)
    z_axis=0.0, z_axis_gain=30.0, preamp_gain=0.05, gun_perveance=2e-8, amplification_factor=20.0, glass_permittivity=6.0,
    coating_area=0.03, glass_thickness=0.003, focus_voltage=1170.0, lens_radius=0.004,
    crossover_distance=0.03, astigmatism_voltage=0.0, quad_radius=0.003, quad_length=0.01,
    aperture_radius=3e-4, crossover_radius=3e-5, cathode_temperature=1100.0,
    y_plate_length=0.02, y_plate_gap=0.004, y_plate_z=0.10, x_plate_length=0.025, x_plate_gap=0.006,
    x_plate_z=0.13, neck_radius=0.012, h_current=0.0, v_current=0.0, h_turns=50.0, v_turns=50.0,
    yoke_radius=0.02, yoke_length=0.05, yoke_z=0.18, yoke_dx=0.0, yoke_dy=0.0, yoke_dz=0.0,
    yoke_pitch=0.0, yoke_yaw=0.0, yoke_roll=0.0, ferrite_mu=1000.0, ferrite_radius=0.03,
    earth_bx=2e-5, earth_by=-4e-5, earth_bz=3e-5, shield_factor=5.0, rotation_turns=200.0,
    rotation_current=0.0, rotation_length=0.3, screen_z=0.45, faceplate_radius=0.6,
    faceplate_thickness=0.006, glass_index=1.52, lens_z=0.05, aluminium_thickness=1e-7,
    aluminium_z=13.0, aluminium_a=26.98e-3, aluminium_density=2700.0, aluminium_excitation=166*QE,
    sample_interval=1e-6, texel_area=TEXEL**2, screen_previous_x=0.0, screen_previous_y=0.0, fast_population=0.0, slow_population=0.0, dose=0.0,
    hit_time=0.0, frame_interval=SAMPLES*1e-6, fast_lifetime=40e-6, bimolecular_rate=1e-9,
    trap_branching=0.3, center_count=1e12, excitation_energy=9*QE, initial_efficiency=0.2,
    aging_coefficient=0.0, texel_x=0.0, texel_y=0.0,
    # video station (a 64 x 48 slow-scan raster: 80-pixel lines at 48 kHz are
    # a 600 Hz line rate; 54-line fields are 11.1 Hz) and its levels, volts of
    # a 1 V composite: sync tip, blanking, black, white
    station_pixel=0.0, station_line=0.0, station_video=0.0, station_pixel_rate=48000.0,
    station_pixels=64.0, station_front_porch=2.0, station_sync_width=6.0, station_back_porch=8.0,
    station_lines=48.0, station_blank_lines=6.0, station_vsync_start=1.0, station_vsync_lines=3.0,
    sync_tip_level=0.0, blanking_level=0.3, black_level=0.35, white_level=1.0,
    # TV receiver board, tuned to that raster: each hold free-runs slightly
    # slow (a 70.6-pixel trace against the 68 between syncs; 54.5 lines
    # against 51) so sync fires it inside its pull window; the horizontal
    # retrace (12 pixels) ends before the next active line, the vertical one
    # (3 lines) inside the blanking; black sits just above the gun's cutoff
    # (about -Va/amplification = -150 V) and the sync tip well below it.
    tv_input=0.0, tv_sync=0.0, tv_v_integrator=0.0, tv_h_mode=0.0, tv_h_phase=0.0,
    tv_v_mode=0.0, tv_v_phase=0.0, tv_sync_threshold=0.15,
    tv_h_hold=680.0, tv_h_retrace=2.5e-4, tv_h_window=0.1,
    tv_v_hold=11.0, tv_v_retrace=5e-3, tv_v_window=0.12, tv_v_integrator_time=1.5e-3, tv_v_threshold=0.5,
    tv_height=0.6, tv_v_center=0.0, tv_brightness=-135.0, tv_contrast=150.0,
    h_centre_current=0.0, v_centre_current=0.0,
    # yoke driver board (crt_yoke_driver), sized for this yoke and raster: the
    # sweep's +-0.7 A. Horizontal: Lh = 1 mH, so trace across 1.4 A in the
    # 1.42 ms between syncs needs Vs = Lh*dI/dt ~ 1 V on the S capacitor (the
    # WIDTH control, as B+ is in a set); a 12-pixel (0.25 ms) retrace is half
    # a period of Lh with Cr = 6.4 uF, a ~9 V flyback pulse. Vertical: a 1 ohm
    # sense resistor makes 1 A per input volt; Lv = 10 mH on 30 V rails
    # retraces 1.4 A in about 0.5 ms. Free-running (the scope), the flyback
    # stage's own oscillator runs at h_frequency; the TV board drives it.
    h_mode=0.0, h_yoke_current=0.0, h_retrace_elapsed=0.0, h_launch_current=0.0, h_retrace_time=2.5e-4,
    osc_phase=0.0, h_frequency=600.0, h_external_drive=0.0, h_drive_edge_time=1.0,
    s_cap_voltage=1.0, h_yoke_inductance=1e-3, h_yoke_resistance=0.1, retrace_capacitance=6.4e-6,
    v_input=0.0, v_yoke_current=0.0, amp_gain=100.0, amp_rail=30.0, sense_resistance=1.0,
    v_yoke_inductance=1e-2, v_yoke_resistance=2.0,
)
#: the controls that are switches: their positions in order (position i
#: sets the control to i) and the angle the pointer turns through
SWITCHES = {
    # the horizontal source: the scope's own timebase sweeps X, or CH2 drives
    # it (X-Y), as a lab scope's TIME/DIV switch has an X-Y position
    "xy_mode": (("SWEEP", "X-Y"), 60.0),
    "trigger_source": (("INT", "EXT"), 60.0),
}
# (name, step, multiplicative, label)
CONTROLS = [
    ("sweep_time", 1.06, True, "TIME/DIV sweep s"),
    ("trigger_level", 0.05, False, "trigger level"),
    ("trigger_slope", 2.0, False, "trigger slope +/-"),
    ("trigger_source", 1.0, False, "TRIG SOURCE"),
    ("xy_mode", 1.0, False, "HORIZ"),
    ("y_gain", 1.06, True, "VOLTS/DIV y gain"),
    ("y_position_voltage", 2.0, False, "y position V"),
    ("x_gain", 1.06, True, "x gain"),
    ("x_position_voltage", 2.0, False, "x position V"),
    ("grid_voltage", 1.0, False, "INTENSITY grid V"),
    ("focus_voltage", 5.0, False, "FOCUS V"),
    ("astigmatism_voltage", 0.25, False, "ASTIG V"),
    ("rotation_current", 0.002, False, "TRACE ROTATION A"),
    ("yoke_roll", 0.02, False, "yoke roll rad"),
    ("yoke_pitch", 0.01, False, "yoke pitch rad"),
    ("yoke_yaw", 0.01, False, "yoke yaw rad"),
    ("yoke_dz", 0.002, False, "yoke slide m"),
    ("shield_factor", 1.1, True, "mu-metal shield factor"),
    ("supply_resistance", 1.1, True, "HV supply R ohm"),
    ("slew_limit", 1.1, True, "amp slew V/s"),
    ("ringing_frequency", 1.06, True, "amp ringing rad/s"),
    ("decay_rate", 1.06, True, "amp damping 1/s"),
    ("fast_lifetime", 1.1, True, "phosphor lifetime s"),
    ("exposure", 1.1, True, "display exposure"),
    ("tv_h_hold", 1.005, True, "TV H HOLD Hz"),
    ("tv_v_hold", 1.01, True, "TV V HOLD Hz"),
    ("s_cap_voltage", 1.03, True, "TV WIDTH (S-cap V)"),
    ("tv_height", 1.05, True, "TV HEIGHT V"),
    ("h_centre_current", 0.01, False, "TV H CENTRE A"),
    ("v_centre_current", 0.01, False, "TV V CENTRE A"),
    ("tv_brightness", 2.0, False, "TV BRIGHTNESS grid V"),
    ("tv_contrast", 1.05, True, "TV CONTRAST V"),
    ("tv_sync_threshold", 0.02, False, "TV sync separator V"),
    ("station_pixel_rate", 1.05, True, "station pixel clock /s"),
]
WAVES = ("sine", "square", "triangle", "saw", "sine+harmonic")
