"""The portal hub's doorman, two Python chips: who has which bay of the ring (`admit`), and who has gone through a door (`through`).

A service has the bay it was given for as long as its door is out of the wall, so a door never becomes another one while anybody
looks at it. `DOORS` says where a service takes visitors: the first port of its window's streams (Play's --head-port). A running
service that is not there has a door as well, and that one is shut.
"""
from struct import pack, unpack

NAMES, LETTERS = 24, 48            # how many running services the graph can tell of, and how long a name is (running_services.cpp)
BAYS = 12                          # hub_room.MOST
QUIET = 6.0                        # s without a word of a service before it is taken to be gone
REACH, HALF = 4.10, 0.42           # m: how far out one is in a doorway, and how far to a side of its middle
REST = 3.0                         # s after somebody went before anybody can go again

ITSELF = "nexus"                   # its own name among them
DOORS = {"holodeck": 19120, "blank-union": 19140, "house": 18810}


def directory():
    """The doorman's ROM: a row for each service that takes visitors, its name's bytes and then its port."""
    return b"".join(name.encode().ljust(LETTERS, b"\0") + pack("d", port) for name, port in DOORS.items())


def admit(services, services_came, directory, elapsed, out, bays, silent):
    """Each bay's service, where that is, and whether it is there: `present` 1 while it is heard of, `leads` its port or 0."""
    names = [services[k * LETTERS:(k + 1) * LETTERS] for k in range(NAMES)]
    heard = {n for n in names if any(n)} - {ITSELF.encode().ljust(LETTERS, b"\0")}
    bay = [bays[k * LETTERS:(k + 1) * LETTERS] for k in range(BAYS)]
    quiet, away = list(unpack(f"{BAYS}d", silent)), unpack(f"{BAYS}d", out)
    for k in range(BAYS):
        quiet[k] = 0.0 if services_came and bay[k] in heard else quiet[k] + elapsed
        if any(bay[k]) and quiet[k] > QUIET and away[k] <= 0.0:
            bay[k] = bytes(LETTERS)
    if services_came:
        for name in sorted(heard - set(bay)):
            if bytes(LETTERS) in bay:                          # with every bay taken it waits for one
                k = bay.index(bytes(LETTERS))
                bay[k], quiet[k] = name, 0.0
    ports = {directory[a:a + LETTERS]: unpack("d", directory[a + LETTERS:a + LETTERS + 8])[0] for a in range(0, len(directory), LETTERS + 8)}
    present = [float(any(n) and q <= QUIET) for n, q in zip(bay, quiet)]
    return (pack(f"{BAYS}d", *present), pack(f"{BAYS}d", *(ports.get(n, 0.0) for n in bay)), b"".join(bay), pack(f"{BAYS}d", *quiet))


def through(occupant, occupant_came, angle, open_, leads, elapsed, home, rested):
    """Somebody in the doorway of a door that is open and leads somewhere goes: the port their window dials next (`service`), and the
    order that has their body stand where it first stood again when they are gone (`back`, a WalkEdit). `home` is that place, seen on
    the first turn anybody is in the room, which is the ring's middle."""
    from math import cos, pi, sin

    rested = min(rested + elapsed, 1e3)
    still = 0.0, bytes(32), bytes(144)
    if not occupant_came:
        return *still, home, rested
    x, y, z, yaw, pitch, _, _, foot = unpack("8d", occupant[:64])
    if not any(home):
        home = pack("6d", x, y, z, yaw, pitch, y - foot)
    middle = unpack("6d", home)
    turns, doors, ports = (unpack(f"{BAYS}d", v) for v in (angle, open_, leads))
    for a, clear, port in zip(turns, doors, ports):
        ahead = (x - middle[0]) * sin(a) + (z - middle[2]) * cos(a)
        aside = (x - middle[0]) * cos(a) - (z - middle[2]) * sin(a)
        if rested > REST and clear > 0.0 and port > 0.0 and REACH < ahead < REACH + 1.0 and abs(aside) < HALF:
            return 1.0, pack("4d", *int(port).to_bytes(4, "little")), pack("<Iiii16d", 2, -1, 0, 0, *middle, *(0.0,) * 10), home, 0.0
    return *still, home, rested
