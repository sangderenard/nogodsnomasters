# Room editor against rumpus_room/front, scratch graph, 2026-12-25

Laid by the builder's own functions from lit-full-house (branch claude/house-next-lay, Nodus 703f7b0): walker, inventory, pond and
ground, wall press, asker, Room edit card with imported.room_edit_row.llvm. Scratch library F:/scratch/hl/lib; live house untouched.
The host stood in for three things: the Game I/O board (player control frames), the map's admission of a pull, and the order that
puts a taken tool in the hand (`inventory_order`, action 5). Left out: curtains, pather, camera rack, structural cards, control desk.

- Taken with a use from the shelf at 0.89 m: held_by 1, slot 1, but selected slot 0. A pull then does nothing.
- Nothing in Nodus sends `inventory_order` (docs/HOUSE_PORTS_THE_OLD_SHELL_SERVED_2026-12-19.md says "now nothing feeds it"), and
  taking an item (inventory.cpp `resolve`, action 1) does not select its slot. So nobody has a tool in the hand in the laid house.
  The shovel (pond_ground hand item) and the pistols (equipped_pistol) read the same field.
- After the order: numbers in run-1.5m.txt; 1.0 m and 2.0 m the same.
