"""The UPS's prototype chips: each one a chip in a socket, run by nodus's interpreted Python row.

PROTOTYPES, by design. Each function here is the body of one chip on the UPS's boards (`pcb_ups`). Its
arguments are exactly the chip's in and state pins, lanes expanded (`relays_0` ... `relays_3`), then its
settings; it returns its out and state pins in pin order, lanes expanded. That is the calling convention of
nodus's interpreted Python row (`nodus/include/python_row_tool.h`: one scalar port per argument, a tuple back),
so `pcb.python_row_descriptor` writes each chip's NODUSPYROW descriptor straight from its pins, and
`pcb.check_python_chips` refuses a chip whose function no longer matches its pinout. The pinout is the API.

A carried state pin is an argument (last tick's value, the table's field) and a return (this tick's). Nothing
here keeps state of its own: the table holds it.

What is here is board logic, evaluated, not simulated: the breaker trips on current, the relays follow the
firmware, the indicators light from its LED port. The two linear chips (the AC and DC paths) are the batched
solver prototype in `ups_circuit`, not here.
"""

from __future__ import annotations

import math

#: the columns the MCU's STATS port carries, in lane order (the display adapter picks its readouts from these)
STAT_COLUMNS = ("input_v", "output_v", "output_hz", "load_percent", "battery_percent", "runtime_min")

#: the display adapter's fixed frame: up to READOUTS readouts sharing DIGITS digit words on the SPI frame
READOUTS = 6
DIGITS = 24

#: the MCU's LED port, in lane order (the indicators on the display board light from it)
LEDS = ("online", "battery", "avr", "bypass", "fault")

#: open-circuit volts of one unit against its charge: (charge points, volts). Index 0: a 12 V AGM lead-acid block;
#: 1: a LiFePO4 cell. The battery chip reads these; ups_circuit's Bank reads them from here.
OCV_CURVES = (((0.0, 0.1, 0.5, 0.9, 1.0), (11.6, 11.75, 12.2, 12.65, 12.85)),
              ((0.0, 0.05, 0.2, 0.8, 0.95, 1.0), (2.8, 3.0, 3.22, 3.30, 3.35, 3.45)))

#: the 7-segment glyphs the display adapter knows (bit 0 = a ... 6 = g)
GLYPH_BITS = {" ": 0, "-": 0x40, "0": 0x3F, "1": 0x06, "2": 0x5B, "3": 0x4F, "4": 0x66, "5": 0x6D,
              "6": 0x7D, "7": 0x07, "8": 0x7F, "9": 0x6F}
POINT = 0x80                        # bit 7: the digit's decimal point


def breaker(line_a, tripped, rating_a, trip_factor):
    """F1, the input breaker or fuse, as board logic: it opens when the line current passes its trip point and
    stays open (a fuse) until reset. In: line_a. State: tripped."""
    return (1 if tripped > 0.5 or line_a > trip_factor * rating_a else 0,)


def line_sense(filtered_v, out_v, line_sense, out_sense, gain, window):
    """the true-RMS converters on the conditioner: the filtered line and the output, to the MCU's ADC. A
    converter averages over its window, so what it reports is carried a tick (its state): `window` is how much of
    the new reading one tick takes (1.0 = none of the old). In: filtered_v, out_v. State: line_sense, out_sense."""
    return (line_sense + window * (gain * filtered_v - line_sense), out_sense + window * (gain * out_v - out_sense))


def mcu(line_sense, out_sense, bus_v, battery_a, soc, load_w, tripped,
        buttons_0, buttons_1, buttons_2, buttons_3,
        relays_0, relays_1, relays_2, relays_3, inverter_enable, charger_enable, shutdown,
        transfer_lo, transfer_hi, avr_boost, avr_buck, avr_hyst, cutoff, watts, usable_wh, efficiency, line_hz):
    """U2, the firmware. Buttons: POWER, MODE (0 online, 1 standby), AVR, TEST. Relays: input (K1, K5), line side
    of the changeover (K4), inverter feeds, AVR tap (-1 buck, 0 through, +1 boost). It watches the line window,
    steps the AVR taps with hysteresis, transfers, and shuts down on an empty battery; it reports STATS, a serial
    status byte and its LED port."""
    del relays_0, relays_1, relays_2, inverter_enable, charger_enable     # recomputed every tick from the inputs
    power, standby, avr_on, test = buttons_0 > 0.5, buttons_1 > 0.5, buttons_2 > 0.5, buttons_3 > 0.5
    line_ok = transfer_lo < line_sense < transfer_hi and not test and tripped < 0.5
    tap = 0.0 if not avr_on else relays_3
    if avr_on and line_sense < avr_boost:
        tap = 1.0
    if avr_on and line_sense > avr_buck:
        tap = -1.0
    if tap > 0 and line_sense > avr_boost + avr_hyst:
        tap = 0.0
    if tap < 0 and line_sense < avr_buck - avr_hyst:
        tap = 0.0
    if not line_ok:                    # on battery the AVR relays drop out: the inverter makes the voltage
        tap = 0.0
    empty = bus_v < cutoff or soc < 0.01
    shutdown = 0.0 if line_ok else (1.0 if shutdown > 0.5 or empty else 0.0)
    if not power:
        shutdown = 1.0
    feeds = (1.0 if (not standby or not line_ok) else 0.0) * (1.0 - shutdown)
    k1 = 1.0 if line_ok else 0.0
    k4 = (1.0 - feeds) * k1
    runtime = usable_wh * soc * efficiency / max(load_w, 1.0) * 60.0 if load_w > 1.0 else 999.0
    shown_in = line_sense if (tripped < 0.5 and line_sense > 10.0) else 0.0     # below 10 V the ADC reads no line
    stats = (shown_in, out_sense if out_sense > 10.0 else 0.0, line_hz if out_sense > 1.0 else 0.0,
             100.0 * load_w / watts, 100.0 * soc, runtime)
    lit = out_sense > 1.0
    leds = (1.0 if lit and line_ok else 0.0, 1.0 if lit and not line_ok else 0.0, 1.0 if tap != 0 else 0.0,
            0.0, 1.0 if tripped > 0.5 or shutdown > 0.5 else 0.0)
    serial = ((int(line_ok) << 0) | (int(feeds > 0.5) << 1) | (int(tap != 0) << 2) | (int(shutdown > 0.5) << 3)
                   | (int(tripped > 0.5) << 4) | (int(soc < 0.2) << 5))
    return (*stats, serial, *leds, int(k1), int(k4), int(feeds), int(tap), int(feeds), int(k1), int(shutdown))


def charger(enable, ocv, charge_cv, charge_cc, pack_r, conversion):
    """U1, the charger, averaged: constant current to its limit, then constant voltage as the pack nears full.
    In: enable, ocv (the pack's sense). Out: charge_a into the bus, charge_w drawn from the line."""
    a = min(max((charge_cv - ocv) / pack_r, 0.0), charge_cc) if enable > 0.5 else 0.0
    return (a, a * charge_cv / conversion)


def bridge(enable, load_w, bus_v, out_sense, duty, nominal_v, efficiency):
    """the inverter's regulation: its duty follows the output's error each tick, up to 0.95; what it draws from
    the bus follows what it delivers. In: enable, load_w, bus_v, out_sense. Out: inverter_v, dc_draw_a.
    State: duty."""
    if enable > 0.5 and out_sense > 1.0:
        duty = min(max(duty * nominal_v / out_sense, 0.05), 0.95)
    volts = duty * bus_v / math.sqrt(2.0) * (1.0 if enable > 0.5 else 0.0)
    draw = load_w / efficiency / max(bus_v, 1.0) if enable > 0.5 else 0.0
    return (volts, draw, duty)


def _ocv(soc, chemistry):
    xs, ys = OCV_CURVES[int(chemistry)]
    soc = min(max(soc, xs[0]), xs[-1])
    for k in range(len(xs) - 1):
        if soc <= xs[k + 1]:
            return ys[k] + (ys[k + 1] - ys[k]) * (soc - xs[k]) / (xs[k + 1] - xs[k])
    return ys[-1]


def battery(battery_a, ocv, soc, chemistry, series, ah, peukert, dt):
    """BT1: its charge from its current (Peukert's law discharging, 95 % efficient charging) and its open-circuit
    volts from its charge. In: battery_a (+ discharging). State: ocv, soc."""
    del ocv
    i20 = ah / 20.0
    drawn = battery_a * max(battery_a / i20, 1.0) ** (peukert - 1.0) if battery_a > 0 else 0.95 * battery_a
    soc = min(max(soc - drawn * dt / (ah * 3600.0), 0.0), 1.0)
    return (_ocv(soc, chemistry) * series, soc)


def _readout(value, digits, decimals):
    """a value as `digits` 7-segment words, right-aligned, with its decimal point."""
    top = 10 ** (digits - decimals) - 1
    text = f"{min(max(value, -top), top):.{int(decimals)}f}"
    point = text.find(".")
    text = text.replace(".", "")[-int(digits):].rjust(int(digits))
    words = [GLYPH_BITS.get(c, 0) for c in text]
    if point > 0 and decimals > 0:
        words[int(digits) - int(decimals) - 1] |= POINT
    return words


def display_adapter(stats_0, stats_1, stats_2, stats_3, stats_4, stats_5,
                    r0_column, r0_digits, r0_decimals, r1_column, r1_digits, r1_decimals,
                    r2_column, r2_digits, r2_decimals, r3_column, r3_digits, r3_decimals,
                    r4_column, r4_digits, r4_decimals, r5_column, r5_digits, r5_decimals):
    """U3's feed: the readouts' values to the SPI frame of segment words the LED driver latches, readout after
    readout in the panel's order; unused words blank. The bus carries integers; this is all the board does with
    them. In: stats. Out: spi (DIGITS words)."""
    stats = (stats_0, stats_1, stats_2, stats_3, stats_4, stats_5)
    config = ((r0_column, r0_digits, r0_decimals), (r1_column, r1_digits, r1_decimals),
              (r2_column, r2_digits, r2_decimals), (r3_column, r3_digits, r3_decimals),
              (r4_column, r4_digits, r4_decimals), (r5_column, r5_digits, r5_decimals))
    words = []
    for column, digits, decimals in config:
        if column >= 0 and digits > 0:
            words += _readout(stats[int(column)], int(digits), int(decimals))
    words = (words + [0] * DIGITS)[:DIGITS]
    return tuple(words)


# led_driver's pins, spelled out so its signature is its pinout (pcb.check_python_chips reads it)
_SPI = ", ".join(f"spi_{k}" for k in range(DIGITS))
_SEG = ", ".join(f"segments_{k}" for k in range(DIGITS))
exec(f"def led_driver({_SPI}, {_SEG}, brightness):\n"
     f"    return tuple(int(w) & 0xFF for w in ({_SPI},))\n")
led_driver.__doc__ = ("the multiplexing LED driver: it latches the SPI frame into its segment registers each tick. "
                      "In: spi (DIGITS words). State: segments. Setting: brightness (its current DAC, 0..15).")


def indicators(leds_0, leds_1, leds_2, leds_3, leds_4):
    """the panel's indicator LEDs (ONLINE, BATTERY, AVR, BYPASS, FAULT) behind their driver transistors: each is
    lit when the MCU's port drives it. In: leds. Out: lit."""
    return tuple(1.0 if v > 0.5 else 0.0 for v in (leds_0, leds_1, leds_2, leds_3, leds_4))


def readout_settings(readouts):
    """the display adapter's settings from the mesh's readouts [(column, digits, format)]: each readout's
    STATS lane, digits and decimals, padded to READOUTS with empty readouts."""
    out = {}
    for k in range(READOUTS):
        if k < len(readouts):
            column, digits, fmt = readouts[k]
            decimals = int(fmt.split(".")[1][0]) if "." in fmt else 0
            out.update({f"r{k}_column": float(STAT_COLUMNS.index(column)), f"r{k}_digits": float(digits),
                        f"r{k}_decimals": float(decimals)})
        else:
            out.update({f"r{k}_column": -1.0, f"r{k}_digits": 0.0, f"r{k}_decimals": 0.0})
    if sum(d for _, d, _ in readouts) > DIGITS:
        raise ValueError(f"readouts need more than the adapter's {DIGITS} digit words")
    return out
