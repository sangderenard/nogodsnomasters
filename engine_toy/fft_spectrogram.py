"""A rolling spectrogram on a pixel screen: what the FFT analyser's LCD shows.

The transform is Nodus's `nodus.fftfree` row (nodus docs/FFTFREE_TOOL_ROW):
a native 1-D FFT/STFT service configured by a U64[40] tensor and driven by
work tokens. `fftfree_config` writes that tensor from the analyser's controls
(its SIZE dial, a power of two; its window; its overlap), and `analyse` is
this module's reference for one frame of the row's output, the half spectrum's
magnitudes, so a page or a test can show and check the same picture without
the row.

The screen is drawn as expediently as possible: a `SpectrogramScreen` holds
the screen's picture as an RGB-stripe texture, each pixel `SUBPIXEL` texels
square (a red, a green and a blue stripe and the dark gap between pixels, the
look of a composite LED screen at its pixel pitch, kept by enlarging the
texture nearest-neighbour), and `push` scrolls it one column and writes the
newest frame's column; nothing else is redrawn. Where a texture cannot be
drawn fast enough, the screen falls back to a monochrome display: one
emissive material whose colour `average` keeps at the picture's mean.
"""
from __future__ import annotations

import numpy as np

#: the SIZE dial's positions: the FFT sizes, powers of two
FFT_SIZES = tuple(2 ** k for k in range(6, 15))           # 64 .. 16384
#: the WINDOW switch's positions, and their fftfree analysis-window kinds
#: (the loaded fftfree build's enum: Nodus forwards these unchanged)
WINDOWS = ("rect", "hann", "hamming", "blackman")
WINDOW_KIND = {"rect": 0, "hann": 1, "hamming": 2, "blackman": 3}
#: a pixel's texels: three colour stripes and a gap column, three lit rows
#: and a gap row
SUBPIXEL = 4
#: the floor and ceiling of the colour scale, dB below full scale
FLOOR_DB, CEIL_DB = -72.0, -6.0


def fftfree_config(size, *, window="hann", overlap=0.75, threads=1, lanes=1, inverse=False, magnitudes=True,
                   overlap_add=False):
    """The nodus.fftfree row's U64[40] configuration for frames of `size` samples (a power of two), its
    `window`, hopping by size * (1 - overlap), over `lanes` signals at once. The analyser's (the defaults): a
    real forward transform, magnitudes reduced, half spectrum, windows applied, no overlap-add (an analyser does
    not resynthesise). A band splitter's forward keeps the complex half spectrum (magnitudes=False); its inverse
    (inverse=True, overlap_add=True) resynthesises each lane by overlap-add, the synthesis window the analysis
    window, normalised for constant overlap-add."""
    if size not in FFT_SIZES:
        raise ValueError(f"the SIZE dial turns to powers of two {FFT_SIZES}, not {size}")
    hop = max(1, int(round(size * (1.0 - overlap))))
    words = [0] * 40
    words[0] = 1                                   # schema version
    words[1:8] = [size, threads, lanes, int(inverse), 0, 2, 0]  # size, threads, lanes, inverse, kernel, radix, pattern
    words[16] = 0                                  # padding
    words[17] = size                               # window size
    words[18] = hop                                # hop
    words[19] = 0                                  # reserved (was stft_mode)
    words[20] = 1                                  # transform
    words[21] = int(magnitudes)                    # reduce magnitude
    words[22] = 0                                  # store polar
    words[23] = 1                                  # half spectrum
    words[29] = 1                                  # apply windows
    words[30] = int(overlap_add)                   # overlap-add
    words[31] = WINDOW_KIND[window]                # analysis-window kind
    if overlap_add:
        words[34] = WINDOW_KIND[window]            # synthesis-window kind
        words[37] = 0                              # window normalisation: raw (FFT_WINDOW_NORM_NONE)
        words[38] = 1                              # FFT_COLA_NORMALIZE
    return words


def window_samples(size, window="hann"):
    n = np.arange(size)
    if window == "rect":
        return np.ones(size)
    if window == "hann":
        return 0.5 - 0.5 * np.cos(2 * np.pi * n / size)
    if window == "hamming":
        return 0.54 - 0.46 * np.cos(2 * np.pi * n / size)
    return 0.42 - 0.5 * np.cos(2 * np.pi * n / size) + 0.08 * np.cos(4 * np.pi * n / size)


def analyse(frame, window="hann"):
    """One frame's half-spectrum magnitudes (size/2 + 1 bins), scaled so a
    full-scale sine reads 1: the row's output for this frame."""
    frame = np.asarray(frame, float)
    w = window_samples(len(frame), window)
    return np.abs(np.fft.rfft(frame * w)) * (2.0 / w.sum())


def frames(signal, size, overlap=0.75):
    """The successive analysis frames of `signal` at the row's hop."""
    hop = max(1, int(round(size * (1.0 - overlap))))
    count = max(0, (len(signal) - size) // hop + 1)
    return [signal[k * hop:k * hop + size] for k in range(count)]


def rows_from_bins(magnitudes, rows, rate, *, low_hz=40.0):
    """A frame's magnitudes gathered into the screen's `rows`, low at the
    bottom, on a log frequency scale from `low_hz` to Nyquist: each row the
    loudest bin it covers, in dB, scaled 0..1 between FLOOR_DB and CEIL_DB."""
    m = np.asarray(magnitudes, float)
    nyquist = 0.5 * rate
    hz = np.linspace(0.0, nyquist, len(m))
    edges = np.geomspace(low_hz, nyquist, rows + 1)
    out = np.zeros(rows)
    for r in range(rows):
        sel = (hz >= edges[r]) & (hz < edges[r + 1])
        if not sel.any():                          # a row narrower than a bin: the nearest bin
            sel = np.zeros(len(m), bool)
            sel[int(np.argmin(np.abs(hz - np.sqrt(edges[r] * edges[r + 1]))))] = True
        db = 20.0 * np.log10(max(float(m[sel].max()), 1e-12))
        out[r] = np.clip((db - FLOOR_DB) / (CEIL_DB - FLOOR_DB), 0.0, 1.0)
    return out


#: the colour scale: black through violet, red and amber to white
SCALE = np.array([[0.0, 0.0, 0.0], [0.20, 0.02, 0.35], [0.70, 0.08, 0.30], [0.98, 0.45, 0.05],
                  [1.0, 0.85, 0.25], [1.0, 1.0, 0.95]])


def colour(level):
    """0..1 levels to RGB on SCALE."""
    t = np.clip(np.asarray(level, float), 0.0, 1.0) * (len(SCALE) - 1)
    k = np.minimum(t.astype(int), len(SCALE) - 2)
    f = (t - k)[..., None]
    return SCALE[k] * (1 - f) + SCALE[k + 1] * f


class SpectrogramScreen:
    """A `cols` x `rows` pixel screen holding a rolling spectrogram as an
    RGB-stripe texture (rows * SUBPIXEL high, cols * SUBPIXEL wide, uint8),
    newest column at the right."""

    def __init__(self, cols, rows, rate):
        self.cols, self.rows, self.rate = int(cols), int(rows), float(rate)
        self.levels = np.zeros((self.rows, self.cols))
        self.texture = np.zeros((self.rows * SUBPIXEL, self.cols * SUBPIXEL, 3), np.uint8)

    def push(self, magnitudes):
        """Scroll one column left and draw the newest frame's column: the
        only texels written are one pixel column's."""
        col = rows_from_bins(magnitudes, self.rows, self.rate)
        self.levels = np.roll(self.levels, -1, axis=1)
        self.levels[:, -1] = col
        self.texture = np.roll(self.texture, -SUBPIXEL, axis=1)
        rgb = (colour(col[::-1]) * 255.0 + 0.5).astype(np.uint8)   # row 0 the top
        block = self.texture[:, -SUBPIXEL:]
        block[:] = 0
        for c in range(3):                         # the stripes; the gap column and row stay dark
            for r in range(SUBPIXEL - 1):
                block[r::SUBPIXEL, c, c] = rgb[:, c]
        return col

    def average(self):
        """The picture's mean colour, 0..1 (the monochrome fallback's
        emissive colour): taken over the lit stripes, as the eye would."""
        return colour(self.levels).reshape(-1, 3).mean(axis=0)

    def png(self, path):
        """The texture as a PNG at its own size (the renderer enlarges it
        nearest-neighbour)."""
        import struct
        import zlib
        h, w, _ = self.texture.shape
        raw = b"".join(b"\x00" + self.texture[y].tobytes() for y in range(h))
        chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))  # noqa: E731
        data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(data)
        return path


def demo_signal(rate=48000.0, seconds=3.0):
    """A picture worth looking at: the triple oscillator's chord (110, 220,
    330 Hz with their harmonics), a tone sweeping up through three octaves,
    a tick every half second and a little noise."""
    t = np.arange(int(rate * seconds)) / rate
    rng = np.random.default_rng(7)
    x = sum(0.18 / h * np.sin(2 * np.pi * f * h * t) for f in (110.0, 220.0, 330.0) for h in (1, 2, 3, 5))
    sweep = 500.0 * 8.0 ** (t / seconds)
    x += 0.25 * np.sin(2 * np.pi * np.cumsum(sweep) / rate)
    x += 0.3 * np.exp(-((t % 0.5) * 900.0)) * rng.standard_normal(len(t))
    x += 0.0005 * rng.standard_normal(len(t))
    return x


def demo_screen(cols, rows, size=1024, window="hann", rate=48000.0):
    """A screen filled with the demo signal's last `cols` frames."""
    screen = SpectrogramScreen(cols, rows, rate)
    fs = frames(demo_signal(rate), size)
    step = max(1, len(fs) // cols)
    for frame in fs[::step][-cols:]:
        screen.push(analyse(frame, window))
    return screen
