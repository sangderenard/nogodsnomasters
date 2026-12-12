"""PROTOTYPE: the MIDI card. The DIN jacks' current loop, the opto-isolated input, the byte parser the card's MCU
runs, and the voltages it writes, ahead of their Nodus rows.

Nothing here is Nodus content. It is the reference the card's chips are built from and checked against, as
servo_card is for the automation card: the parser is a Python chip in a socket (the card's MCU), the loop a linear
chip solved once for its operating point (a MIDI line is a 5 mA current switch: it has no transient worth solving).

The line (MIDI 1.0 electrical spec, 2014 revision; 31 250 baud, 8N1: 10 bits a byte, 320 us a byte)
------------------------------------------------------------------------------------------------------
    OUT jack   pin 4 to +5 V through R_SRC 220R; pin 5 to the UART's TX through R_SINK 220R; pin 2 to ground
    IN jack    pin 4 through R_IN 220R to the 6N138's LED anode; pin 5 to its cathode; D1 1N4148 reversed across
               the LED; pin 2 left open (the shield is grounded at the sending end only: no ground loop)
    THRU jack  the input's byte stream re-sent by a 74HC14 buffer on its own OUT circuit
A '0' bit sinks the loop (LED lit, about 5 mA); a '1' bit or an idle line leaves it dark. The lit LED turns on the
6N138's transistor, which pulls the RX line down against its 270R pull-up: the MCU reads the line as it was sent.

The messages the parser keeps (running status honoured; a status byte 0xF8.. anywhere is realtime and does not
break running status; system exclusive is skipped to its 0xF7)
--------------------------------------------------------------------------------------------------------------
    0x8n  note off        key, velocity
    0x9n  note on         key, velocity (velocity 0 is a note off)
    0xBn  control change  controller, value
    0xCn  program change  program
    0xDn  channel press.  value
    0xEn  pitch bend      lsb, msb (14 bits, 8192 centre)
    0xF8  clock (24 a quarter note, the master clock's own PPQN)    0xFA start   0xFB continue   0xFC stop
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ----------------------------------------------------------------------------------------------------------- line
BAUD, BITS_PER_BYTE = 31250, 10
PPQN = 24
VCC = 5.0
R_SRC = R_SINK = R_IN = 220.0
UART_LOW_V = 0.1             # the sender's TX at '0', sinking 5 mA
LED_VF = 1.4                 # the 6N138's LED at a few mA
LED_ON_MA = 1.6              # the 6N138's input threshold (its datasheet's I_F for a guaranteed low out)
CTR = 4.0                    # the 6N138's current transfer ratio at a few mA (Darlington: 400 %)
R_PULL = 270.0               # the RX pull-up to 5 V on the transistor's collector


def byte_time_s(n=1) -> float:
    return n * BITS_PER_BYTE / BAUD


def loop_ma(cable_ohm=0.5, contacts_ohm=0.04) -> float:
    """The current a '0' bit sinks through the loop: the sender's 5 V through its two 220R, the cable both ways,
    the receiver's 220R and its LED."""
    r = R_SRC + R_SINK + R_IN + 2 * cable_ohm + contacts_ohm
    return max(0.0, (VCC - UART_LOW_V - LED_VF) / r) * 1e3


def rx_volts(sending_zero: bool, cable_ohm=0.5) -> float:
    """The MCU's RX pin: pulled down by the opto's transistor while the loop is lit, else at 5 V."""
    if not sending_zero:
        return VCC
    i_led = loop_ma(cable_ohm)
    if i_led < LED_ON_MA:
        return VCC
    i_c = min(CTR * i_led * 1e-3, (VCC - 0.1) / R_PULL)     # saturated well short of its CTR's reach
    return max(0.1, VCC - i_c * R_PULL)


# --------------------------------------------------------------------------------------------------------- parser
NOTE_OFF, NOTE_ON, CC, PROGRAM, PRESSURE, BEND = 0x80, 0x90, 0xB0, 0xC0, 0xD0, 0xE0
CLOCK, START, CONTINUE, STOP = 0xF8, 0xFA, 0xFB, 0xFC
SYSEX, SYSEX_END = 0xF0, 0xF7
DATA_BYTES = {NOTE_OFF: 2, NOTE_ON: 2, 0xA0: 2, CC: 2, PROGRAM: 1, PRESSURE: 1, BEND: 2}


class Parser:
    """The MCU's receive side (the card's Python chip): bytes in, messages out, as (kind, channel, a, b)."""

    def __init__(self):
        self.status = 0
        self.data = []
        self.in_sysex = False

    def feed(self, data: bytes):
        out = []
        for b in data:
            if b >= 0xF8:                                    # realtime: anywhere, breaks nothing
                kind = {CLOCK: "clock", START: "start", CONTINUE: "continue", STOP: "stop"}.get(b)
                if kind:
                    out.append((kind, None, None, None))
                continue
            if b == SYSEX:
                self.in_sysex, self.status = True, 0
                continue
            if self.in_sysex:
                if b & 0x80:
                    self.in_sysex = False                    # 0xF7 or any status ends it
                    if b == SYSEX_END:
                        continue
                else:
                    continue
            if b & 0x80:
                if b >= 0xF0:                                # system common: clears running status
                    self.status, self.data = 0, []
                    continue
                self.status, self.data = b, []
                continue
            if not self.status:
                continue                                     # data with no status: dropped
            self.data.append(b)
            if len(self.data) < DATA_BYTES[self.status & 0xF0]:
                continue
            kind, ch = self.status & 0xF0, (self.status & 0x0F) + 1
            a = self.data[0]
            v = self.data[1] if len(self.data) > 1 else None
            self.data = []
            if kind == NOTE_ON and v == 0:
                kind = NOTE_OFF
            out.append(({NOTE_OFF: "note-off", NOTE_ON: "note-on", 0xA0: "poly-pressure", CC: "cc",
                         PROGRAM: "program", PRESSURE: "pressure"}.get(kind, "bend"),
                        ch, (v << 7 | a) if kind == BEND else a, None if kind == BEND else v))
        return out


def message(kind, channel, a=0, b=0) -> bytes:
    """A message's bytes as a sender writes them (no running status)."""
    if kind in ("clock", "start", "continue", "stop"):
        return bytes(({"clock": CLOCK, "start": START, "continue": CONTINUE, "stop": STOP}[kind],))
    s = {"note-off": NOTE_OFF, "note-on": NOTE_ON, "cc": CC, "program": PROGRAM, "pressure": PRESSURE,
         "bend": BEND}[kind] | (channel - 1)
    if kind == "bend":
        return bytes((s, a & 0x7F, (a >> 7) & 0x7F))
    if kind in ("program", "pressure"):
        return bytes((s, a & 0x7F))
    return bytes((s, a & 0x7F, b & 0x7F))


# ---------------------------------------------------------------------------------------------------- voltages
DAC_FULL, DAC_VOLTS = 4095, 10.0      # a 12-bit DAC through a x2.44 stage: 0..10 V, 2.44 mV a count
LOWEST_KEY = 24                        # C1 at 0 V: ten octaves of 1 V/oct on the pitch output
BEND_SEMITONES = 2.0


@dataclass
class Voice:
    """The interface's monophonic voice: last-note priority, the held keys a stack, as a CV keyboard's."""
    channel: int = 1
    held: list = field(default_factory=list)
    velocity: int = 0
    bend: int = 8192
    cc: dict = field(default_factory=dict)
    clocks: int = 0
    running: bool = False

    def apply(self, msg):
        kind, ch, a, b = msg
        if kind == "clock":
            self.clocks += self.running
        elif kind == "start":
            self.running, self.clocks = True, 0
        elif kind == "continue":
            self.running = True
        elif kind == "stop":
            self.running = False
        elif ch != self.channel:
            return
        elif kind == "note-on":
            if a in self.held:
                self.held.remove(a)
            self.held.append(a)
            self.velocity = b
        elif kind == "note-off":
            if a in self.held:
                self.held.remove(a)
        elif kind == "bend":
            self.bend = a
        elif kind == "cc":
            self.cc[a] = b

    def outputs(self):
        """(pitch V, gate V, velocity V, bend V): the DAC counts quantised as the card writes them."""
        def dac(v):
            return round(max(0.0, min(DAC_VOLTS, v)) / DAC_VOLTS * DAC_FULL) * DAC_VOLTS / DAC_FULL
        key = self.held[-1] if self.held else None
        bend_st = (self.bend - 8192) / 8192 * BEND_SEMITONES
        pitch = dac(((key if key is not None else LOWEST_KEY) - LOWEST_KEY + bend_st) / 12.0)
        gate = 10.0 if key is not None else 0.0
        return pitch, gate, dac(self.velocity / 127 * DAC_VOLTS), dac(5.0 + bend_st / BEND_SEMITONES * 5.0)


# ------------------------------------------------------------------------------------------------------- card
def card_parts() -> list:
    """The card's bill: (ref, part, value, package). Through-hole, for the fabricator."""
    return [("J1", "DIN-5 180 pcb", "MIDI IN", "din5-pcb"), ("J2", "DIN-5 180 pcb", "MIDI OUT", "din5-pcb"),
            ("J3", "DIN-5 180 pcb", "MIDI THRU", "din5-pcb"),
            ("U1", "6N138", "opto-isolator: the IN loop to RX", "DIP-8"),
            ("U2", "74HC14", "hex Schmitt inverter: OUT and THRU drivers", "DIP-14"),
            ("U3", "ATmega328P", "MCU: the parser and voice (Python chip)", "DIP-28"),
            ("U4", "MCP4922", "dual 12-bit DAC: pitch, velocity", "DIP-14"),
            ("U5", "MCP4922", "dual 12-bit DAC: bend, CC", "DIP-14"),
            ("U6", "TL074", "quad op-amp: the DACs' x2.44 output stages", "DIP-14"),
            ("U7", "LM4040-4.1", "4.096 V reference", "TO-92"),
            *((f"U{8 + k}", "AD5328", f"octal 12-bit DAC: port lines {8 * k + 1} .. {8 * k + 8}", "TSSOP-16 on DIP adapter")
              for k in range(6)),
            *((f"U{14 + k}", "TL074", f"quad op-amp: port lines {4 * k + 1} .. {4 * k + 4}, x2.44", "DIP-14")
              for k in range(12)),
            ("J4", "DB-25 female", "VOICES: eight voices' pitch, gate, velocity", "db25-pcb"),
            ("J5", "DB-25 female", "CONTROLS: twenty CCs, bend, pressure, clock, run", "db25-pcb"),
            ("D1", "1N4148", "reverse across the opto's LED", "DO-35"),
            ("R1", "resistor", "220R  IN pin 4 to the LED", "axial"),
            ("R2", "resistor", "270R  RX pull-up", "axial"),
            ("R3", "resistor", "220R  OUT pin 4 to +5 V", "axial"),
            ("R4", "resistor", "220R  OUT pin 5 to the driver", "axial"),
            ("R5", "resistor", "220R  THRU pin 4 to +5 V", "axial"),
            ("R6", "resistor", "220R  THRU pin 5 to the driver", "axial"),
            ("R7", "resistor", "10k   the opto's base to ground (speeds its turn-off)", "axial"),
            ("Y1", "crystal", "16 MHz", "HC-49"),
            ("C1", "capacitor", "100n  the opto's decoupling", "disc"),
            ("C2", "capacitor", "10u 25V", "radial")]


# ------------------------------------------------------------------------------------------- the card's chip
SLOT_HZ = BAUD / BITS_PER_BYTE        # one byte slot: the UART's whole-byte rate, 3 125 a second
STACK = 16                            # keys the voice holds for last-note priority
VOICES = 8                            # the VOICES port's polyphonic voices: pitch, gate, velocity each
CONTROL_CCS = (1, 2, 4, 5, 7, 8, 10, 11, 12, 13, 64, 65, 71, 72, 73, 74, 75, 76, 77, 78)
#: the CONTROLS port's 24 lines: the 20 controllers, then bend, channel pressure, CLOCK and RUN
CONTROL_LINES = tuple(f"CC{n}" for n in CONTROL_CCS) + ("BEND", "PRESSURE", "CLOCK", "RUN")
STATE_LAYOUT = (("status", "data0", "ndata", "sysex", "velocity", "bend", "cc", "clocks", "running",
                 "clock_prev", "pulse", "depth") + tuple(f"held_{k}" for k in range(STACK))
                + ("voice_age", "pressure") + tuple(f"voice_{k}_{f}" for k in range(VOICES)
                                                    for f in ("note", "velocity", "gate", "age"))
                + tuple(f"cc_{n}" for n in CONTROL_CCS))
STATE = len(STATE_LAYOUT)             # the chip's state lanes
CLOCK_HIGH = 2.5                      # CLOCK IN's threshold (V): a master clock pulse is 0/10 V
PULSE_SLOTS = 16                      # CLOCK OUT's pulse width in slots (5 ms)


CC_NUMBERS = (1, 2, 7, 11, 74)         # the CC switch: MOD WHEEL, BREATH, VOLUME, EXPRESSION, CUTOFF
BEND_RANGES = (2, 7, 12)               # the BEND switch: semitones each way


def interface_chip(midi_in, clock_in, state, channel, cc_select, bend_select):
    """The MIDI interface's MCU, one byte slot a call (a Python chip: nodus's Python row runs it at SLOT_HZ).

    midi_in    the byte the UART received this slot, -1 for none
    clock_in   the master clock's CLOCK OUT (V): each rising edge sends a MIDI clock byte
    state      STATE_LAYOUT, carried
    channel, cc_select, bend_select  the front panel's switches: CHANNEL (0 omni, 1 .. 16), CC (CC_NUMBERS's
               position), BEND (BEND_RANGES's position)
    returns (pitch_code, gate_code, velocity_code, bend_code, cc_code, clock_code, run_code, voices, controls,
    midi_out, midi_thru, state): the front's DAC counts the output law turns to volts, CLOCK OUT and RUN as levels;
    `voices` the VOICES port's 24 counts (voice k's pitch, gate, velocity at 3k .. 3k + 2: a note goes to the voice
    already holding it, else the free voice longest idle, else the oldest is stolen), `controls` the CONTROLS
    port's (CONTROL_LINES); the MCU's byte for the OUT jack (a MIDI clock on each CLOCK IN edge; -1 for none), and
    THRU's byte, the input echoed by the 74HC14 in hardware (the MCU never touches it)."""
    s = [int(v) for v in state] if len(state) == STATE else [0] * STATE
    if len(state) != STATE:
        s[5] = 8192
    status, data0, ndata, sysex, velocity, bend, cc, clocks, running, clock_prev, pulse, depth = s[:12]
    held = s[12:12 + depth]
    base = 12 + STACK
    age, pressure = s[base], s[base + 1]
    voice = [s[base + 2 + 4 * k: base + 6 + 4 * k] for k in range(VOICES)]      # note, velocity, gate, age
    ccs = dict(zip(CONTROL_CCS, s[base + 2 + 4 * VOICES:]))
    b = int(midi_in)
    channel = int(channel)
    cc_number = CC_NUMBERS[min(max(int(cc_select), 0), len(CC_NUMBERS) - 1)]
    span = float(BEND_RANGES[min(max(int(bend_select), 0), len(BEND_RANGES) - 1)])

    def wanted(st):
        return channel == 0 or (st & 0x0F) + 1 == channel

    if 0 <= b <= 0xFF:
        if b >= 0xF8:
            if b == CLOCK and running:
                clocks += 1
                pulse = PULSE_SLOTS                              # CLOCK OUT at 24 PPQN: the rack's own clock
            elif b == START:
                running, clocks = 1, 0
            elif b == CONTINUE:
                running = 1
            elif b == STOP:
                running = 0
        elif b == SYSEX:
            sysex, status = 1, 0
        elif sysex and not b & 0x80:
            pass
        elif b & 0x80:
            sysex = 0
            status, ndata = (0, 0) if b >= 0xF0 else (b, 0)
        elif status:
            kind = status & 0xF0
            if ndata == 0 and DATA_BYTES.get(kind, 2) == 2:
                data0, ndata = b, 1
            else:
                a, v = (data0, b) if ndata else (b, 0)
                ndata = 0
                if wanted(status):
                    if kind == NOTE_ON and v > 0:
                        held = [k for k in held if k != a][-(STACK - 1):] + [a]
                        velocity = v
                        age += 1
                        same = [k for k in range(VOICES) if voice[k][0] == a and voice[k][3]]
                        free = [k for k in range(VOICES) if not voice[k][2]]
                        k = same[0] if same else min(free or range(VOICES), key=lambda j: voice[j][3])
                        voice[k] = [a, v, 1, age]
                    elif kind in (NOTE_ON, NOTE_OFF):
                        held = [k for k in held if k != a]
                        for k in range(VOICES):
                            if voice[k][0] == a and voice[k][2]:
                                voice[k][2] = 0
                    elif kind == BEND:
                        bend = v << 7 | a
                    elif kind == CC:
                        cc = v if a == cc_number else cc
                        if a in ccs:
                            ccs[a] = v
                    elif kind == PRESSURE:
                        pressure = a
    rising = clock_in > CLOCK_HIGH and not clock_prev
    clock_prev = int(clock_in > CLOCK_HIGH)
    out = CLOCK if rising else -1
    thru = b if 0 <= b <= 0xFF else -1
    pulse = max(0, pulse - 1)

    def code(v):
        return int(round(max(0.0, min(DAC_VOLTS, v)) / DAC_VOLTS * DAC_FULL))
    bend_st = (bend - 8192) / 8192 * span
    key = held[-1] if held else None
    pitch = code(((key if key is not None else LOWEST_KEY) - LOWEST_KEY + bend_st) / 12.0)
    state_out = [status, data0, ndata, sysex, velocity, bend, cc, clocks, running, clock_prev, pulse, len(held),
                 *held, *[0] * (STACK - len(held)), age, pressure, *(x for v in voice for x in v),
                 *(ccs[n] for n in CONTROL_CCS)]
    voices = []
    for note, vel, gate, _age in voice:
        voices += [code(((note if _age else LOWEST_KEY) - LOWEST_KEY + bend_st) / 12.0),
                   DAC_FULL if gate else 0, code(vel / 127 * DAC_VOLTS)]
    controls = [code(ccs[n] / 127 * DAC_VOLTS) for n in CONTROL_CCS] + [
        code(5.0 + (bend - 8192) / 8192 * 5.0), code(pressure / 127 * DAC_VOLTS),
        DAC_FULL if pulse else 0, DAC_FULL if running else 0]
    return (pitch, DAC_FULL if key is not None else 0, code(velocity / 127 * DAC_VOLTS),
            code(5.0 + (bend - 8192) / 8192 * 5.0), code(cc / 127 * DAC_VOLTS),
            DAC_FULL if pulse else 0, DAC_FULL if running else 0, voices, controls, out, thru, state_out)


# ------------------------------------------------------------------------------- the ports' output stage
#: the VOICES and CONTROLS ports' 48 DAC counts to volts: one batched row, a lane a line (AD5328s through
#: x2.44 TL074 stages, as the front's MCP4922s); compiled, as every other row
CV_DAC_SOURCE = '''
def cv_dac_row(code):
    return code.clamp(min=0.0, max=4095.0) * (10.0 / 4095.0)
'''
CV_DAC_INPUTS, CV_DAC_OUTPUTS = ("code",), ("volts",)
PORT_LINES = 48


def row_request(entry, output_dir, *, turing_root=None, backend="llvm"):
    """Write the Nodus row-tool request for cv_dac_row -> its path."""
    import hot_light_rows
    if entry != "cv_dac_row":
        raise ValueError(entry)
    return hot_light_rows.write_row_request(entry, CV_DAC_SOURCE, CV_DAC_INPUTS, CV_DAC_OUTPUTS, PORT_LINES,
                                            output_dir, turing_root=turing_root, backend=backend)
