"""The scale ROM: the rhythm machines' intrinsic tables on a mask ROM chip (pcb MEDIA "rom"), preloaded when the
device is made and read only after. The step sequencer and the arpeggiator read their scales from it; the
arpeggiator its patterns and accent curves too. Their laws take their lookup tables from IMAGE, so the law and
the chip hold one table.

IMAGE is by path: scales/<name> the scale's semitone intervals (sequence_engine.MODAL_SCALES), patterns/<name>
eight scale-degree indices (ArpeggioRule's pattern), accents/<name> eight velocities (its velocity curve).
"""
SCALES = ("ionian", "dorian", "phrygian", "lydian", "mixolydian", "aeolian", "locrian", "harmonic_minor",
          "melodic_minor", "pentatonic_major", "pentatonic_minor", "blues", "whole_tone", "chromatic")
INTERVALS = {"ionian": [0, 2, 4, 5, 7, 9, 11], "dorian": [0, 2, 3, 5, 7, 9, 10], "phrygian": [0, 1, 3, 5, 7, 8, 10],
             "lydian": [0, 2, 4, 6, 7, 9, 11], "mixolydian": [0, 2, 4, 5, 7, 9, 10],
             "aeolian": [0, 2, 3, 5, 7, 8, 10], "locrian": [0, 1, 3, 5, 6, 8, 10],
             "harmonic_minor": [0, 2, 3, 5, 7, 8, 11], "melodic_minor": [0, 2, 3, 5, 7, 9, 11],
             "pentatonic_major": [0, 2, 4, 7, 9], "pentatonic_minor": [0, 3, 5, 7, 10], "blues": [0, 3, 5, 6, 7, 10],
             "whole_tone": [0, 2, 4, 6, 8, 10], "chromatic": list(range(12))}
#: ArpeggioRule's default pattern is UP-DOWN; the others are the usual arpeggiator shapes, all eight steps
PATTERNS = {"UP": [0, 1, 2, 3, 4, 5, 6, 7], "DOWN": [7, 6, 5, 4, 3, 2, 1, 0], "UP-DOWN": [0, 1, 2, 3, 4, 3, 2, 1],
            "THIRDS": [0, 2, 1, 3, 2, 4, 3, 5], "PEDAL": [0, 2, 0, 3, 0, 4, 0, 5], "LEAP": [0, 4, 1, 5, 2, 6, 3, 7]}
ACCENTS = {"FLAT": [1.0] * 8, "DOWNBEAT": [1.0, 0.6, 0.6, 0.6] * 2, "ALTERNATE": [1.0, 0.5] * 4,
           "SWELL": [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 0.7]}

IMAGE = {**{f"scales/{k}": list(INTERVALS[k]) for k in SCALES},
         **{f"patterns/{k}": list(v) for k, v in PATTERNS.items()},
         **{f"accents/{k}": list(v) for k, v in ACCENTS.items()}}


def chip(name="U_SCALES"):
    """The scale ROM as a board's memory chip: a 2 KiB mask ROM (its image well inside)."""
    import pcb
    return pcb.Chip(name, "memory", (), source="scale_rom", settings={"medium": "rom", "capacity_bytes": 2048,
                                                                  "image": "scale_rom.IMAGE"})


def table(path):
    """A table from the ROM's image (the laws' lookups)."""
    return IMAGE[path]
