"""The oscilloscope's front panel and its tube's default operating point.

Values and controls as the desktop launcher (E:/SpeakToMe/temp/crt-scope/
launcher/crt_scope_launcher.py, 2026-12-03) runs `crt_scope_law`: every
PARAMS key is a column of that law. `oscilloscope_parts` draws the tube from
these same numbers, so the mesh and the physics describe one tube.

CONTROLS rows are (name, step, multiplicative, label). Names that are not
law columns (audio_gain, h_sweep, exposure) are the launcher's own: the
audio-to-yoke drive, the flyback sweep current and the display exposure.
"""

QE = 1.602176634e-19
#: beam samples per frame, the phosphor grid and the screen span it covers (m)
SAMPLES = 1024
GRID, SPAN = 128, 0.12
TEXEL = SPAN/GRID

PARAMS = dict(
    mode=0.0, phase=0.0, signal=0.0, signal_previous=0.0, trigger_level=0.0, trigger_slope=1.0,
    sweep_time=1e-2, flyback_time=5e-4, sweep_amplitude=1.0, dt=1e-6,
    x_plate=0.0, x_plate_rate=0.0, y_plate=0.0, y_plate_rate=0.0, x_gain=0.0, y_gain=0.0,
    decay_rate=4e4, ringing_frequency=2e5, slew_limit=3e7, x_position_voltage=0.0, y_position_voltage=0.0,
    supply_voltage=3000.0, supply_resistance=1e6, anode_voltage=2990.0, grid_voltage=-20.0,
    blanking_voltage=200.0, gun_perveance=2e-8, amplification_factor=20.0, glass_permittivity=6.0,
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
    sample_interval=1e-6, texel_area=TEXEL**2, fast_population=0.0, slow_population=0.0, dose=0.0,
    hit_time=0.0, frame_interval=SAMPLES*1e-6, fast_lifetime=40e-6, bimolecular_rate=1e-9,
    trap_branching=0.3, center_count=1e12, excitation_energy=9*QE, initial_efficiency=0.2,
    aging_coefficient=0.0, texel_x=0.0, texel_y=0.0,
)
# (name, step, multiplicative, label)
CONTROLS = [
    ("audio_gain", 1.1, True, "AUDIO -> V yoke A"),
    ("h_sweep", 1.1, True, "flyback sweep A"),
    ("sweep_time", 1.06, True, "TIME/DIV sweep s"),
    ("trigger_level", 0.05, False, "trigger level"),
    ("trigger_slope", 2.0, False, "trigger slope +/-"),
    ("y_gain", 1.06, True, "VOLTS/DIV y gain"),
    ("y_position_voltage", 2.0, False, "y position V"),
    ("x_gain", 1.06, True, "x gain"),
    ("x_position_voltage", 2.0, False, "x position V"),
    ("grid_voltage", 1.0, False, "INTENSITY grid V"),
    ("focus_voltage", 5.0, False, "FOCUS V"),
    ("astigmatism_voltage", 0.25, False, "ASTIG V"),
    ("rotation_current", 0.002, False, "TRACE ROTATION A"),
    ("h_current", 0.002, False, "yoke H offset A"),
    ("v_current", 0.002, False, "yoke V offset A"),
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
]
WAVES = ("sine", "square", "triangle", "saw", "sine+harmonic")

