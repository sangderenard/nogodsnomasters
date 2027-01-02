"""PROTOTYPE: the automation card. The frame a remote sends down the automation port, the card that turns it into
motor drive for every servo'd control, and the analogue loop that moves each pot, ahead of their Nodus rows.

Nothing here is Nodus content. It is the reference the card's chips are to be built from and checked against, as
ups_circuit is for the UPS: the frame decoder is a Python chip in a socket (the card's MCU), the servo amplifiers
and motors a linear chip with state carried between steps.

The frame (on the Sony 9-pin's RS-422 pair, as automation.SONY_9PIN; 38 400 baud, 8 data bits, odd parity, one stop
bit, the deck remote's own line settings: 11 bits a byte, about 3 490 bytes a second)
-------------------------------------------------------------------------------------------------------------------
    SYNC  LEN  CMD  PAYLOAD...  SUM
    0xA5  n    c    n bytes     (LEN + CMD + PAYLOAD) mod 256

    CMD 0x10  SET       payload: (channel, hi, lo) * k   a 12-bit target (hi's low nibble, lo) for each channel;
                                                         hi's bit 4 HOLD: keep driving at the target after it is
                                                         reached (else the amplifier is released when it settles)
    CMD 0x11  RELEASE   payload: channel * k             the amplifier off: the knob is the hand's
    CMD 0x12  POLL      payload: none                    the card answers POSITIONS
    CMD 0x20  POSITIONS payload: (hi, lo) * channels     (card to remote) each wiper as read, 12 bits

A full SET of the triple oscillator's 27 channels is 85 bytes: about 24 ms on the line, so a remote can move
every control about 40 times a second. One channel's move is 7 bytes, 2 ms.

The card (through-hole, for the fabricator: CARD below)
-------------------------------------------------------
    U1        AM26LS32   quad RS-422 receiver       the port's receive pair to the MCU's UART
    U2        AM26LS31   quad RS-422 driver         the MCU's UART to the port's transmit pair (POSITIONS)
    U3        ATmega328P the MCU (a Python chip)    decodes frames; writes the DACs and reads the ADCs on SPI
    U4..      MCP4922    dual 12-bit DAC            a target voltage per channel, on the pots' reference
    U..       MCP3208    8-channel 12-bit ADC       each wiper read back, for POSITIONS and HOLD's release
    U..       L272       dual power op-amp          the servo amplifier: two channels a package, +-12 V rails
    per channel  R_IN 10k, R_FB 220k, C_FB 10n      the amplifier's gain (22) and its roll-off
    U..       LM4040-4.1 4.096 V reference          the DACs', the ADCs' and the pots' reference

The loop (one channel, PROTOTYPE step below)
--------------------------------------------
The amplifier drives the motor with G * (target - wiper), clipped at its rails and its current limit. The motor (a
motorised pot's 10 V gearmotor, its constants reflected to the pot's shaft) turns against the pot's friction through
a slip clutch, so a hand can always hold the knob. What makes it move like a real one, nothing added for effect:
  * far from its target the amplifier is at its rail: the knob runs at the motor's speed;
  * near it, drive falls with the error, and back-EMF and the roll-off damp the approach;
  * it stops where the drive no longer beats the pot's static friction: a dead zone of a few tenths of a percent,
    a little different every time, as the last approach's speed decides where it sticks;
  * a hand on the knob holds it at the clutch's torque.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# ----------------------------------------------------------------------------------------------------------- frame
BAUD, BITS_PER_BYTE = 38400, 11
SYNC = 0xA5
SET, RELEASE, POLL, POSITIONS = 0x10, 0x11, 0x12, 0x20
HOLD = 0x10                                          # in a SET's hi byte
FULL = 4095                                          # a 12-bit value's top
RELEASE_COUNTS = 16                                  # the MCU releases a still knob this close (0.4 % of travel)


def frame(cmd: int, payload=b"") -> bytes:
    payload = bytes(payload)
    if len(payload) > 255:
        raise ValueError(f"a frame carries at most 255 payload bytes, not {len(payload)}")
    body = bytes((len(payload), cmd)) + payload
    return bytes((SYNC,)) + body + bytes((sum(body) % 256,))


def set_frame(targets: dict, hold=False) -> bytes:
    """targets: channel (1..255) -> travel 0..1."""
    out = bytearray()
    for ch, v in sorted(targets.items()):
        q = int(round(min(max(float(v), 0.0), 1.0) * FULL))
        out += bytes((int(ch), (q >> 8) | (HOLD if hold else 0), q & 0xFF))
    return frame(SET, out)


def release_frame(channels) -> bytes:
    return frame(RELEASE, bytes(int(c) for c in channels))


def line_time_s(data: bytes) -> float:
    return len(data) * BITS_PER_BYTE / BAUD


class Decoder:
    """The MCU's receive side (the card's Python chip): bytes in, commands out. A bad sum drops the frame; a lost
    byte resynchronises on the next SYNC."""

    def __init__(self):
        self.buf = bytearray()
        self.dropped = 0

    def feed(self, data: bytes):
        self.buf += data
        out = []
        while True:
            k = self.buf.find(bytes((SYNC,)))
            if k < 0:
                self.buf.clear()
                return out
            del self.buf[:k]
            if len(self.buf) < 4 or len(self.buf) < 4 + self.buf[1]:
                return out
            n, cmd = self.buf[1], self.buf[2]
            payload, total = bytes(self.buf[3:3 + n]), self.buf[3 + n]
            if (n + cmd + sum(payload)) % 256 != total:
                self.dropped += 1
                del self.buf[:1]
                continue
            del self.buf[:4 + n]
            out.append(_command(cmd, payload))


def _command(cmd, payload):
    if cmd == SET:
        return ("set", {payload[i]: (((payload[i + 1] & 0x0F) << 8) | payload[i + 2], bool(payload[i + 1] & HOLD))
                        for i in range(0, len(payload) - 2, 3)})
    if cmd == RELEASE:
        return ("release", list(payload))
    if cmd == POLL:
        return ("poll", None)
    if cmd == POSITIONS:
        return ("positions", [(payload[i] << 8) | payload[i + 1] for i in range(0, len(payload) - 1, 2)])
    return ("unknown", cmd)


# ------------------------------------------------------------------------------------------------------------ card
VREF = 4.096                 # LM4040-4.1: the DACs', ADCs' and pots' reference
RAIL = 12.0                  # the L272's supplies, +-
HEADROOM = 1.5               # the L272's output swing short of each rail
I_LIMIT = 1.0                # the L272's output current limit (A)
R_IN, R_FB, C_FB = 10e3, 220e3, 10e-9
GAIN = R_FB / R_IN
ROLL_OFF_S = R_FB * C_FB     # the feedback pair's time constant (2.2 ms)


def card_parts(channels: int) -> list:
    """The card's bill: (ref, part, value, package)."""
    parts = [("U1", "AM26LS32", "quad RS-422 receiver", "DIP-16"),
             ("U2", "AM26LS31", "quad RS-422 driver", "DIP-16"),
             ("U3", "ATmega328P", "MCU: frame decoder (Python chip)", "DIP-28"),
             ("U4", "LM4040-4.1", "4.096 V reference", "TO-92")]
    k = 5
    for kind, per, pkg, note in (("MCP4922", 2, "DIP-14", "dual 12-bit DAC"),
                                 ("MCP3208", 8, "DIP-16", "8-channel 12-bit ADC"),
                                 ("L272", 2, "DIP-8", "dual power op-amp")):
        for _ in range(-(-channels // per)):
            parts.append((f"U{k}", kind, note, pkg))
            k += 1
    for c in range(1, channels + 1):
        parts += [(f"R{2 * c - 1}", "resistor", "10k", "axial"), (f"R{2 * c}", "resistor", "220k", "axial"),
                  (f"C{c}", "capacitor", "10n", "disc")]
    parts += [("Y1", "crystal", "16 MHz", "HC-49"), ("C100", "capacitor", "100u 25V", "radial"),
              ("C101", "capacitor", "100u 25V", "radial")]
    return parts


# ------------------------------------------------------------------------------------------------------ the loop
@dataclass
class Motor:
    """A motorised pot's gearmotor and pot, reflected to the pot's shaft (a 10 V motor's run time over the 300
    degree track about 0.6 s, as automation.SERVO_RATE's 1.5 travels a second)."""
    travel_rad: float = np.radians(300.0)
    r_ohm: float = 30.0                       # the winding
    k: float = 10.0 / (1.5 * np.radians(300.0))   # V per rad/s at the pot's shaft (and N m per A)
    j: float = 6.0e-4                         # the rotor's inertia through the gearbox (kg m^2)
    clutch_nm: float = 0.05                   # the slip clutch's torque
    friction_nm: float = 0.006                # the pot's running friction
    stiction_nm: float = 0.009                # what it takes to start it


@dataclass
class Bank:
    """Channels stepped together, one batch: the loop's state per channel."""
    n: int
    motor: Motor = field(default_factory=Motor)
    theta: np.ndarray = None                  # the pot's angle (rad)
    omega: np.ndarray = None
    v_out: np.ndarray = None                  # the amplifier's output, carried through its roll-off
    target_v: np.ndarray = None
    enabled: np.ndarray = None
    hold: np.ndarray = None
    gripped: np.ndarray = None                # a hand holding the knob: it stays put, the clutch slips

    def __post_init__(self):
        z = np.zeros(self.n)
        self.theta, self.omega, self.v_out, self.target_v = z.copy(), z.copy(), z.copy(), z.copy()
        self.enabled, self.hold, self.gripped = (np.zeros(self.n, bool) for _ in range(3))

    def wiper_v(self):
        return VREF * self.theta / self.motor.travel_rad

    def apply(self, command):
        kind, body = command
        if kind == "set":
            for ch, (q, hold) in body.items():
                if 1 <= ch <= self.n:
                    self.target_v[ch - 1] = VREF * q / FULL
                    self.enabled[ch - 1], self.hold[ch - 1] = True, hold
        elif kind == "release":
            for ch in body:
                if 1 <= ch <= self.n:
                    self.enabled[ch - 1] = False

    def positions(self) -> bytes:
        q = np.clip(np.round(self.wiper_v() / VREF * FULL), 0, FULL).astype(int)
        return frame(POSITIONS, b"".join(bytes((v >> 8, v & 0xFF)) for v in q))

    def step(self, dt):
        m = self.motor
        # a released channel's DAC is written with where the knob is, so its amplifier waits at no error
        self.target_v = np.where(self.enabled, self.target_v, self.wiper_v())
        err = self.target_v - self.wiper_v()
        # the amplifier: gain, rolled off by its feedback pair, swing clipped short of its rails; off when released
        want = np.clip(GAIN * err, -(RAIL - HEADROOM), RAIL - HEADROOM)
        self.v_out += (want - self.v_out) * (1.0 - np.exp(-dt / ROLL_OFF_S))
        drive = np.where(self.enabled, self.v_out, 0.0)
        i = np.clip((drive - m.k * self.omega) / m.r_ohm, -I_LIMIT, I_LIMIT)
        return self.move(dt, i, err)

    def move(self, dt, current, error_v):
        """Move the loaded shafts using current from a simulated or measured winding."""
        m = self.motor
        i = np.asarray(current, dtype=float)
        torque = np.clip(m.k * i, -m.clutch_nm, m.clutch_nm)
        # friction: sticks while still and the torque does not beat stiction; else runs against the running friction
        still = np.abs(self.omega) < 1e-3
        stuck = still & (np.abs(torque) <= m.stiction_nm)
        run = torque - np.sign(np.where(still, torque, self.omega)) * m.friction_nm
        omega = np.where(stuck | self.gripped, 0.0, self.omega + dt * run / m.j)
        # running friction never reverses it within a step: it stops instead
        omega = np.where(~stuck & ~still & (np.sign(omega) != np.sign(self.omega)), 0.0, omega)
        theta = self.theta + dt * omega
        hit = (theta <= 0.0) | (theta >= m.travel_rad)        # the track's end stops
        self.theta = np.clip(theta, 0.0, m.travel_rad)
        self.omega = np.where(hit, 0.0, omega)
        # settled and not held: the MCU releases the amplifier once the wiper is still within its window
        settled = still & stuck & ~self.gripped & (np.abs(error_v) < RELEASE_COUNTS * VREF / FULL)
        self.enabled &= ~(settled & ~self.hold)
        return i
