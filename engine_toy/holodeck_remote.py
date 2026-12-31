"""The program of the chip in the holodeck's remote (holodeck_room.remote): its button, and the trigger of whoever holds it.

On the wall its contacts lie on the switch plate's, and a press goes down that wire. In a hand a pull of the trigger is a flash of
infrared. The light goes round a closed room by its walls, so it need not be aimed at the receiver by the wall's switch: only it must be inside.
"""

from struct import unpack


def send(fire, fire_came, bag, interior_press, crowd, item, room, flash, dock):
    """`fire` is the trigger pulled last: whose, their eye and the way they look. `bag` is what everybody carries as the inventory
    tells it: the slot each has chosen, then every slot, for `crowd` people. Both are told as how many there
    have been."""
    people = int(crowd)
    slots = memoryview(bag).cast("d")
    if interior_press and item not in slots[people:]:
        dock += 1.0
    if not fire_came:
        return flash, dock
    who, guest, *eye, _, _, _ = unpack("2I6d", fire)
    wide = len(slots) // people - 1
    if guest or who >= people:
        return flash, dock
    chosen = int(slots[who])
    if not 1 <= chosen <= wide or slots[people + who * wide + chosen - 1] != item:
        return flash, dock
    low_x, low_y, low_z, high_x, high_y, high_z = unpack("6d", room)
    inside = low_x < eye[0] < high_x and low_y < eye[1] < high_y and low_z < eye[2] < high_z
    return flash + 1.0 if inside else flash, dock
