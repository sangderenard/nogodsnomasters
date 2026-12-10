"""The A/V sampler's RGB video signal drives the raster scan generator: the
generator separates the sync from G, locks its ramps to it, and draws the
sampler's frame store pixel for pixel, each colour on its own gun's Z and
the channel CHANNEL picks on Z OUT; the receiver's Y OUT is the luma."""
import pytest
import sympy as sp

import crt_raster_source as raster
import crt_sampler as sampler
import crt_video
from crt_law_kit import s


def _stepper(module, stage):
    eqs = module.stage_laws()[stage]
    names = sorted({str(f) for e in eqs for f in e.rhs.free_symbols})
    fns = [(str(e.lhs), sp.lambdify([s(n) for n in names], e.rhs, "math")) for e in eqs]

    def step(values):
        args = [values[n] for n in names]
        return {name: float(fn(*args)) for name, fn in fns}
    return step


DT = 1.0 / 48000.0


def _picture(px, ln, w="g"):
    """A test picture: each channel by pixel and line, never the same twice."""
    k = {"r": 3, "g": 7, "b": 11, "key": 5}[w]
    return ((int(px) * k + int(ln) * 13) % 64) / 64.0


def _luma(px, ln):
    return 0.299 * _picture(px, ln, "r") + 0.587 * _picture(px, ln, "g") + 0.114 * _picture(px, ln, "b")


def _run(steps, video_on=True, **raster_over):
    src = {**sampler.PARAMS, "dt": DT}
    ras = {**raster.PARAMS, "dt": DT, **raster_over}
    play, draw = _stepper(sampler, "sampler"), _stepper(raster, "raster_scan")
    out = []
    for _ in range(steps):
        for w in crt_video.WIRES:
            src[f"video_picture_{w}"] = _picture(src["video_pixel"], src["video_line"], w)
        here = (src["video_pixel"], src["video_line"])
        a = play(src)
        for c in crt_video.COLOURS:
            ras[f"raster_video_{c}"] = a[f"video_{c}_next"] if video_on else 0.0
        b = draw(ras)
        out.append((here, a, b))
        for k, v in a.items():
            src[k[:-5] if k.endswith("_next") else k] = v
        for k, v in b.items():
            ras[k[:-5] if k.endswith("_next") else k] = v
    return out


def test_the_sampler_sends_rgb_and_key_with_sync_on_green():
    out = _run(80)
    (px, ln), a, _ = out[5]
    for w in crt_video.WIRES:
        assert a[f"video_{w}_next"] == pytest.approx(float(crt_video.WHITE) * _picture(px, ln, w))
    retrace = out[66][1]                                    # pixel 66: the line retrace
    assert retrace["video_g_next"] == pytest.approx(float(crt_video.SYNC))
    assert retrace["video_r_next"] == retrace["video_b_next"] == retrace["video_key_next"] == 0.0


def test_the_raster_locks_to_the_sync_and_draws_the_picture():
    frame = 52 * 72
    out = _run(3 * frame)
    a, b = raster.PARAMS["raster_x_amplitude"], raster.PARAMS["raster_y_amplitude"]
    zb, zw = raster.PARAMS["raster_z_black"], raster.PARAMS["raster_z_white"]
    # after the first vertical sync: every traced pixel lands where its pixel and line say, its brightness its own
    checked = 0
    for (px, ln), _src, ras in out[2 * frame:]:
        if px < 64 and ln < 48:
            assert ras["raster_x_next"] == pytest.approx(-a + 2 * a * px / 64.0, abs=1e-9)
            expected_y = b - 2 * b * (ln * 72 + px) / (48 * 72)
            assert ras["raster_y_next"] == pytest.approx(expected_y, abs=1e-9)
            assert ras["raster_z_next"] == pytest.approx(zb + (zw - zb) * _luma(px, ln), abs=1e-9)
            for c in crt_video.COLOURS:
                assert ras[f"raster_z_{c}_next"] == pytest.approx(zb + (zw - zb) * _picture(px, ln, c), abs=1e-9)
            checked += 1
        else:
            assert ras["raster_z_next"] == raster.PARAMS["raster_z_blank"]
            assert all(ras[f"raster_z_{c}_next"] == raster.PARAMS["raster_z_blank"] for c in crt_video.COLOURS)
    assert checked == 64 * 48


def test_nothing_on_video_in_free_runs_blank():
    out = _run(3 * 52 * 72, video_on=False)
    xs = [b["raster_x_next"] for _p, _a, b in out]
    assert max(xs) > 0.4 and min(xs) < -0.4                # the line ramp runs on its own
    assert all(b["raster_z_next"] == raster.PARAMS["raster_z_black"] for _p, _a, b in out[:50])


def test_scan_off_passes_the_inputs_through():
    out = _run(3, raster_scan=0.0, raster_x_input=0.3, raster_y_input=-0.2)
    b = out[-1][2]
    assert (b["raster_x_next"], b["raster_y_next"], b["raster_z_next"]) == pytest.approx((0.3, -0.2, 0.0))


@pytest.mark.parametrize("channel, colour", [(1.0, "r"), (2.0, "g"), (3.0, "b")])
def test_channel_puts_one_colour_on_z_out(channel, colour):
    out = _run(80, raster_channel=channel)
    zb, zw = raster.PARAMS["raster_z_black"], raster.PARAMS["raster_z_white"]
    (px, ln), _a, b = out[70]                               # the second line, traced
    assert b["raster_z_next"] == pytest.approx(b[f"raster_z_{colour}_next"])
    assert b["raster_z_next"] != pytest.approx(zb + (zw - zb) * _luma(px, ln))


def test_the_receivers_y_out_is_luma_with_sync():
    import crt_amplifier
    step = _stepper(crt_amplifier, "receiver")
    values = {**crt_amplifier.PARAMS, "dt": DT, "video_1_r": 0.7, "video_1_g": 0.35, "video_1_b": 0.0}
    out = step(values)
    assert out["video_y"] == pytest.approx(0.7 * (0.299 + 0.587 * 0.5))
    assert out["video_output_g"] == 0.35
    out = step({**values, "video_1_r": 0.0, "video_1_g": float(crt_video.SYNC)})
    assert out["video_y"] == pytest.approx(float(crt_video.SYNC))


def test_the_receivers_tape_monitor_loop():
    """REC OUT carries the source and never MONITOR IN; MONITOR picks what the speakers hear."""
    import crt_amplifier
    step = _stepper(crt_amplifier, "receiver")
    values = {**crt_amplifier.PARAMS, "dt": DT, "audio_1_left": 0.2, "monitor_in_left": 0.5, "level_left": 2.0}
    source = step(values)
    assert source["rec_left"] == pytest.approx(0.2) and source["drive_left"] == pytest.approx(0.4)
    monitor = step({**values, "monitor": 1.0})
    assert monitor["rec_left"] == pytest.approx(0.2) and monitor["drive_left"] == pytest.approx(1.0)
