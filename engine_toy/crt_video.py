"""The bench's video signal: RGB with sync on green, as workstation monitors
and SCART's RGB took it. Three wires, R, G and B, each a colour's level
(after the EIA-170 levels, scaled so blanking is 0 V):

  SYNC   -0.3 V   on G only: the sync tip, a line's sync through its
                  horizontal retrace, and the whole line through each line
                  of the vertical retrace (a long sync the receiver tells
                  from a line's by its length); R and B are blank then;
  BLANK   0 V     blanking and black (no setup);
  WHITE   0.7 V   the colour at full.

A fourth wire, KEY, carries the picture's alpha the same way (0 V clear ..
0.7 V opaque, blank through the retraces, no sync): a graphics source's
"fill and key", the picture and the matte a keyer composites it over a
background with. A screen has no use for it.

A colour tube's three guns fire together from one scan: each takes its own
colour's level. A mono tube takes luma, Y = LUMA . (R, G, B) (Rec. 601);
`luma` makes it, with the sync kept, the signal a monochrome monitor takes.

A source scans a frame store (`scan_laws`) and drives the three wires from
it; a receiver of the signal (the raster scan generator, crt_raster_source)
separates the sync from G by level and locks its own line and frame ramps
to it, so any source drives any screen. Nothing connected is 0 V: blank, no
sync, the receiver's ramps free-run.
"""
import sympy as sp

from crt_law_kit import s

SYNC, BLANK, WHITE = sp.Rational(-3, 10), sp.Integer(0), sp.Rational(7, 10)
#: the sync separator's slicing level, half way down to the sync tip
SYNC_SLICE = SYNC / 2
#: the colours, in wire order; then the key (alpha)
COLOURS = ("r", "g", "b")
WIRES = (*COLOURS, "key")
#: luma's weights for R, G and B (Rec. 601)
LUMA = (sp.Rational(299, 1000), sp.Rational(587, 1000), sp.Rational(114, 1000))


def level(signal):
    """A colour wire's level, 0 black .. 1 full, from its volts."""
    return sp.Min(sp.Max((signal - BLANK)/(WHITE - BLANK), 0), 1)


def in_sync(g):
    """G (sync on green) is in sync."""
    return g < SYNC_SLICE


def luma(r, g, b):
    """The monochrome signal of an RGB one: luma through the trace, the sync
    tip in sync."""
    return sp.Piecewise((SYNC, in_sync(g)),
                        (BLANK + (WHITE - BLANK)*sum(w*level(c) for w, c in zip(LUMA, (r, g, b))), True))


def scan_laws(law, prefix, pictures, signal):
    """A frame-store scan into the law `law`: `<prefix>_pixel` and
    `<prefix>_line` walk `<prefix>_pixels` by `<prefix>_lines` at
    `<prefix>_pixel_rate` pixels a second, each line followed by a horizontal
    retrace of `<prefix>_h_retrace` pixel times, each frame by a vertical
    retrace of `<prefix>_v_retrace` line times; `<signal>_<w>_next` is wire
    w's signal (`WIRES`: the colours, then the key): `pictures[w]` (0 .. 1,
    the frame store's channel at this step's position) through the trace;
    through both retraces the sync tip on G, blank on the others. Returns
    the columns it defines."""
    px, ln = s(f"{prefix}_pixel"), s(f"{prefix}_line")
    n_px, n_ln = s(f"{prefix}_pixels"), s(f"{prefix}_lines")
    line_len = n_px + s(f"{prefix}_h_retrace")
    frame_len = n_ln + s(f"{prefix}_v_retrace")
    advanced = px + s("dt")*s(f"{prefix}_pixel_rate")
    wrap = advanced >= line_len
    law.let(f"{prefix}_pixel_next", sp.Piecewise((advanced - line_len, wrap), (advanced, True)))
    law.let(f"{prefix}_line_next", sp.Piecewise(
        (sp.Piecewise((0, ln + 1 >= frame_len), (ln + 1, True)), wrap), (ln, True)))
    traced = sp.And(px < n_px, ln < n_ln)
    out = []
    for c in WIRES:
        lit = BLANK + (WHITE - BLANK)*sp.Min(sp.Max(pictures[c], 0), 1)
        law.let(f"{signal}_{c}_next", sp.Piecewise((lit, traced), (SYNC if c == "g" else BLANK, True)))
        out.append(f"{signal}_{c}_next")
    return [*out, f"{prefix}_pixel_next", f"{prefix}_line_next"]


def test_card(path, width=128, height=96):
    """A test card for a frame store: a grey ramp, colour bars (white,
    yellow, cyan, green, magenta, red, blue, black), a white circle."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (width, height), (0, 0, 0))
    draw = ImageDraw.Draw(image)
    for x in range(width):
        v = int(255 * x / (width - 1))
        draw.line([(x, 0), (x, height // 4)], fill=(v, v, v))
    bars = ((255, 255, 255), (255, 255, 0), (0, 255, 255), (0, 255, 0),
            (255, 0, 255), (255, 0, 0), (0, 0, 255), (0, 0, 0))
    for k, colour in enumerate(bars):
        draw.rectangle([k * width // 8, 3 * height // 4, (k + 1) * width // 8 - 1, height - 1], fill=colour)
    r = height // 4
    draw.ellipse([width // 2 - r, height // 2 - r, width // 2 + r, height // 2 + r],
                 outline=(255, 255, 255), width=3)
    image.save(path)
