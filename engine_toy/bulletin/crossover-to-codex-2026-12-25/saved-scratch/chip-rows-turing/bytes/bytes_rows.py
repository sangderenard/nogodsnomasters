"""Small rows with bytes ports, for nodus_row_build."""


def shifted(data, by):
    out = bytearray()
    for value in data:
        out.append((value + by) & 255)
    return bytes(out)


def kept(state, add, spare):
    return state, len(state) + add


def head(data, count):
    return data[:count]


def total(data, scale):
    s = 0
    for value in data:
        s += value
    return s * scale


def sixth(data):
    return data[5]


def front(data: bytes, count: int) -> bytes:
    return data[:count]


def tail(data: bytes, count: int) -> tuple[bytes, int]:
    return data[count:], len(data) - count
