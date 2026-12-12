import numpy as np

import fft_spectrogram as fs
import lcd_display


def test_the_rows_config_follows_the_size_dial_window_and_overlap():
    w = fs.fftfree_config(2048, window="blackman", overlap=0.875)
    assert len(w) == 40 and w[0] == 1 and w[1] == 2048 and w[17] == 2048
    assert w[18] == 256 and w[31] == fs.WINDOW_KIND["blackman"]
    assert w[19] == 0 and w[21] == 1 and w[23] == 1 and w[29] == 1 and w[30] == 0
    try:
        fs.fftfree_config(1000)
    except ValueError:
        pass
    else:
        raise AssertionError("a size off the dial's powers of two is refused")


def test_a_full_scale_sine_reads_one_in_its_bin():
    size, rate = 1024, 48000.0
    k = 64
    t = np.arange(size) / rate
    m = fs.analyse(np.sin(2 * np.pi * k * rate / size * t), "hann")
    assert len(m) == size // 2 + 1 and abs(m[k] - 1.0) < 1e-6


def test_a_push_scrolls_the_picture_and_writes_one_column_of_stripes():
    s = fs.demo_screen(16, 12, size=512)
    before = s.texture.copy()
    s.push(np.full(257, 0.5))
    assert np.array_equal(s.texture[:, :-fs.SUBPIXEL], before[:, fs.SUBPIXEL:])
    block = s.texture[:, -fs.SUBPIXEL:]
    assert not block[:, 3].any() and not block[3::fs.SUBPIXEL].any()       # the gaps stay dark
    for c in range(3):                                                     # each stripe one colour
        assert not np.delete(block[:, c], c, axis=1).any()
    avg = s.average()
    assert avg.shape == (3,) and (0.0 <= avg).all() and (avg <= 1.0).all()


def test_the_analyser_shows_its_display_and_turns_its_size_through_powers_of_two():
    g = lcd_display.fft_analyser().build_graph()
    nodes = {n["identity"]: n for n in g["nodes"]}
    screen = nodes["fft-analyser.display_screen"]
    d = screen["display"]
    assert d["pixels"] == [64, 64] and d["filter"] == "nearest" and set(d["modes"]) == {"texture", "mono"}
    dial = nodes["fft-analyser.knob_fft_size"]
    sizes = [int(p) for p in dial["control_positions"]]
    assert all(n & (n - 1) == 0 for n in sizes) and sizes == sorted(sizes)
    board = next(n for n in g["nodes"] if (n.get("law") or {}).get("module") == "fft_spectrogram")
    assert board["law"]["nodus_row"]["row"] == "nodus.fftfree"
    assert board["law"]["nodus_row"]["config"] == fs.fftfree_config(2048, window="hann", overlap=0.75)
