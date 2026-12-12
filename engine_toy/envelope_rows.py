"""The envelope unit's screen: a Nodus row (AbstractTensor, compiled with the row-tool compiler) that draws the
envelope from the knobs into the 4.3-inch TFT's pixels, once a display frame.

The picture: a dark ground with a faint grid; the envelope's curve in cyan over a dimmer fill, on the screen's time
axis (envelope_law: attack, decay and release share four fifths of the width by their times, the sustain holds the
last fifth's place); the four handles a finger drags, amber, the grabbed one larger; the playhead, a white line at
PLAY. Every pixel is a function of its column and row and the knobs, so the row is plain tensor arithmetic over
the [ROWS, COLS] grid (no gather): a segment's level at column x is blended from the three segments' curves by
steps at their boundaries, and a pixel is lit by its distance from the curve.

Columns (ROWS x COLS the panel, 272 x 480):
  in   attack, decay, sustain, release, curve, play, grab [1, 1]; col [1, COLS], row [ROWS, 1] (constants)
  out  red, green, blue [ROWS, COLS] (0 .. 1, the frame the display controller scans out)
"""
COLS, ROWS = 480, 272
FRAME_HZ = 30.0
#: the curve's top and bottom rows (a margin round it), the grid's pitch in pixels
TOP, BOTTOM, GRID = 24.0, 252.0, 40.0

ENVELOPE_SCREEN_SOURCE = f'''
def envelope_screen_row(attack, decay, sustain, release, curve, play, grab, col, row):
    total = attack + decay + release
    wa = 0.8 * attack / total * {float(COLS)}
    wd = 0.8 * decay / total * {float(COLS)}
    ws = 0.2 * {float(COLS)}
    wr = 0.8 * release / total * {float(COLS)}
    p = (curve * -1.3862943611198906).exp()
    uaa = ((col - 0.5) / wa).clamp(min=0.0, max=1.0)
    uda = (((col - 0.5) - wa) / wd).clamp(min=0.0, max=1.0)
    ura = (((col - 0.5) - wa - wd - ws) / wr).clamp(min=0.0, max=1.0)
    s1a = (((col - 0.5) - wa) * 1000000.0).clamp(min=0.0, max=1.0)
    s2a = (((col - 0.5) - wa - wd) * 1000000.0).clamp(min=0.0, max=1.0)
    s3a = (((col - 0.5) - wa - wd - ws) * 1000000.0).clamp(min=0.0, max=1.0)
    levela = (((uaa).clamp(min=0.000001, max=1.0).log() * p).exp() * ((uaa) * 1000000.0).clamp(min=0.0, max=1.0)) * (1.0 - s1a) + (1.0 - (1.0 - sustain) * ((uda).clamp(min=0.000001, max=1.0).log() * p).exp() * ((uda) * 1000000.0).clamp(min=0.0, max=1.0)) * s1a * (1.0 - s2a) + sustain * s2a * (1.0 - s3a) + sustain * (1.0 - ((ura).clamp(min=0.000001, max=1.0).log() * p).exp() * ((ura) * 1000000.0).clamp(min=0.0, max=1.0)) * s3a
    ya = {BOTTOM} - ({BOTTOM - TOP}) * levela
    uab = ((col + 0.5) / wa).clamp(min=0.0, max=1.0)
    udb = (((col + 0.5) - wa) / wd).clamp(min=0.0, max=1.0)
    urb = (((col + 0.5) - wa - wd - ws) / wr).clamp(min=0.0, max=1.0)
    s1b = (((col + 0.5) - wa) * 1000000.0).clamp(min=0.0, max=1.0)
    s2b = (((col + 0.5) - wa - wd) * 1000000.0).clamp(min=0.0, max=1.0)
    s3b = (((col + 0.5) - wa - wd - ws) * 1000000.0).clamp(min=0.0, max=1.0)
    levelb = (((uab).clamp(min=0.000001, max=1.0).log() * p).exp() * ((uab) * 1000000.0).clamp(min=0.0, max=1.0)) * (1.0 - s1b) + (1.0 - (1.0 - sustain) * ((udb).clamp(min=0.000001, max=1.0).log() * p).exp() * ((udb) * 1000000.0).clamp(min=0.0, max=1.0)) * s1b * (1.0 - s2b) + sustain * s2b * (1.0 - s3b) + sustain * (1.0 - ((urb).clamp(min=0.000001, max=1.0).log() * p).exp() * ((urb) * 1000000.0).clamp(min=0.0, max=1.0)) * s3b
    yb = {BOTTOM} - ({BOTTOM - TOP}) * levelb
    y_lo = 0.5 * (ya + yb - (ya - yb).abs())
    y_hi = 0.5 * (ya + yb + (ya - yb).abs())
    y = 0.5 * (ya + yb)
    near = (1.6 - (y_lo - row).clamp(min=0.0) - (row - y_hi).clamp(min=0.0)).clamp(min=0.0, max=1.0)
    fill = ((row - y) * 1000000.0).clamp(min=0.0, max=1.0) * (({BOTTOM} - row) * 1000000.0).clamp(min=0.0, max=1.0) * 0.22
    grid = (((col * 6.283185307179586 / {GRID}).cos() - 0.985) * 70.0).clamp(min=0.0, max=1.0)
    grid = grid + (((row * 6.283185307179586 / {GRID}).cos() - 0.985) * 70.0).clamp(min=0.0, max=1.0)
    grid = grid.clamp(min=0.0, max=1.0) * 0.18
    hx1 = wa
    hx2 = wa + wd
    hy2 = {BOTTOM} - ({BOTTOM - TOP}) * sustain
    hx3 = wa + wd + ws
    hx4 = wa + wd + ws + wr - 1.0
    k1 = ((4.5 + 2.5 * (1.0 - ((grab - 1.0).abs()).clamp(min=0.0, max=1.0))) - ((col - hx1) * (col - hx1) + (row - {TOP}) * (row - {TOP}) + 0.0001).sqrt()).clamp(min=0.0, max=1.0)
    k2 = ((4.5 + 2.5 * (1.0 - ((grab - 2.0).abs()).clamp(min=0.0, max=1.0))) - ((col - hx2) * (col - hx2) + (row - hy2) * (row - hy2) + 0.0001).sqrt()).clamp(min=0.0, max=1.0)
    k3 = ((4.5 + 2.5 * (1.0 - ((grab - 3.0).abs()).clamp(min=0.0, max=1.0))) - ((col - hx3) * (col - hx3) + (row - hy2) * (row - hy2) + 0.0001).sqrt()).clamp(min=0.0, max=1.0)
    k4 = ((4.5 + 2.5 * (1.0 - ((grab - 4.0).abs()).clamp(min=0.0, max=1.0))) - ((col - hx4) * (col - hx4) + (row - {BOTTOM}) * (row - {BOTTOM}) + 0.0001).sqrt()).clamp(min=0.0, max=1.0)
    knobs = (k1 + k2 + k3 + k4).clamp(min=0.0, max=1.0)
    playhead = (1.0 - (col - play * {float(COLS)}).abs()).clamp(min=0.0, max=1.0) * 0.8
    lit = (near + playhead).clamp(min=0.0, max=1.0)
    base_r = 0.02 + grid * 0.5
    base_g = 0.03 + grid * 0.8 + fill * 0.6
    base_b = 0.06 + grid * 1.0 + fill * 0.7
    red = (base_r * (1.0 - lit) + near * 0.2 + playhead) * (1.0 - knobs) + knobs * 1.0
    green = (base_g * (1.0 - lit) + near * 0.9 + playhead) * (1.0 - knobs) + knobs * 0.7
    blue = (base_b * (1.0 - lit) + near * 1.0 + playhead) * (1.0 - knobs) + knobs * 0.1
    return red.clamp(min=0.0, max=1.0), green.clamp(min=0.0, max=1.0), blue.clamp(min=0.0, max=1.0)
'''
INPUTS = ("attack", "decay", "sustain", "release", "curve", "play", "grab", "col", "row")
OUTPUTS = ("red", "green", "blue")
SHAPES = {**{n: [1, 1] for n in INPUTS[:7]}, "col": [1, COLS], "row": [ROWS, 1],
          **{n: [ROWS, COLS] for n in OUTPUTS}}


def row_request(output_dir, *, turing_root=None, backend="llvm"):
    """Write the screen row's request for nodus/tools/turing_row_tool_compiler.py -> its path."""
    import hot_light_rows
    return hot_light_rows.write_row_request("envelope_screen_row", ENVELOPE_SCREEN_SOURCE, INPUTS, OUTPUTS, 1,
                                            output_dir, turing_root=turing_root, backend=backend, shapes=SHAPES)


def reference(**knobs):
    """The row's picture computed with numpy through AbstractTensor's numpy backend (the reference the compiled
    row is held to): {red, green, blue} as [ROWS, COLS] arrays."""
    import numpy as np
    from src.common.tensors.abstraction import AbstractTensor as AT
    namespace = {}
    exec(ENVELOPE_SCREEN_SOURCE, namespace)
    t = lambda v: AT.get_tensor(np.asarray(v, np.float64))  # noqa: E731
    values = {"attack": 0.01, "decay": 0.2, "sustain": 0.6, "release": 0.4, "curve": 0.0, "play": 0.0,
              "grab": 0.0, **knobs}
    args = [t([[values[n]]]) for n in INPUTS[:7]]
    out = namespace["envelope_screen_row"](*args, t(np.arange(COLS, dtype=np.float64)[None, :]),
                                           t(np.arange(ROWS, dtype=np.float64)[:, None]))
    return {n: np.asarray(o.data if hasattr(o, "data") else o) for n, o in zip(OUTPUTS, out)}


def preview_screen(path, **knobs):
    """The screen as the display shows it, for a photograph: the reference frame laid out in the display's RGB
    stripes (fft_spectrogram's texture: each pixel SUBPIXEL texels square, a stripe per colour, the gap dark),
    written as a PNG at `path` -> the frame's mean colour (the mono fallback's emissive colour)."""
    import numpy as np
    import fft_spectrogram as fs
    img = reference(**knobs)
    rgb = np.stack([img["red"], img["green"], img["blue"]], -1)
    screen = fs.SpectrogramScreen(COLS, ROWS, FRAME_HZ)
    n = fs.SUBPIXEL
    for c in range(3):
        for r in range(n - 1):
            screen.texture[r::n, c::n, c] = (255 * rgb[:, :, c]).astype(np.uint8)
    screen.png(path)
    return rgb.reshape(-1, 3).mean(axis=0)
