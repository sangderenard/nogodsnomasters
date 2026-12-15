"""Fabricator programs for the roof station's independent sky controls."""

import pcb

from hot_light_rows import write_machine_table, write_row_request


STAGES = ("cloud", "sun", "season", "moon")
OUTPUTS = {
    "cloud": ("light_loss", "rain_mm_h"),
    "sun": ("elevation", "azimuth"),
    "season": ("elevation_offset", "daylight"),
    "moon": ("elevation", "azimuth", "moonlight"),
}
PRESETS = {"cloud": "rain", "sun": "low-sun", "season": "winter", "moon": "moon"}


def origin(stage):
    return f"weather_rows.row_request({stage!r}, batch={{batch}})"


def board(stage):
    signal = pcb.Signal("f64", 1, 1, 4., "roof station control")
    name = f"weather-{stage}"
    pins = (pcb.Pin("enable", "in", signal),) + tuple(pcb.Pin(pin, "out", signal) for pin in OUTPUTS[stage])
    chip = pcb.Chip(name, "nodus", pins, source=origin(stage).format(batch=1))
    return pcb.Machine(name, [pcb.Board("socket", [chip])],
                       [pcb.Connector(pin.name, f"{name}.{pin.name}", kind="fifo") for pin in pins])


def row_request(stage, directory, *, batch=1, turing_root=None):
    from garden_services import WEATHER_CARDS

    card = WEATHER_CARDS[PRESETS[stage]]
    value = card["value"]
    if stage == "cloud":
        terms = (f"amount * {value!r}", f"amount * {card['rain_mm_h']!r}")
    elif stage == "sun":
        terms = (f"amount * {value['elevation_deg']!r}", f"amount * {value['azimuth_deg']!r}")
    elif stage == "season":
        terms = (f"amount * {value['elevation_offset_deg']!r}",
                 f"1.0 + amount * ({value['daylight']!r} - 1.0)")
    else:
        terms = (f"amount * {value['elevation_deg']!r}", f"amount * {value['azimuth_deg']!r}",
                 f"amount * {value['relative_light']!r}")
    name = f"weather_{stage}_row"
    source = f"def {name}(enable):\n    amount = enable.clamp(min=0.0, max=1.0)\n    return {', '.join(terms)}\n"
    return write_row_request(name, source, ("enable",), OUTPUTS[stage], batch, directory, turing_root=turing_root)


def socket_table(stage, design, directory):
    return write_machine_table(design, design.chips()[f"weather-{stage}"], f"Weather{stage.title()}", directory,
                               None, fields=("enable",), inputs=("enable",), outputs=OUTPUTS[stage],
                               retained={}, values={}, vectors={})
