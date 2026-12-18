# The house's object register: one table per class, instances as columns

Owner decision, 2026-12-17. Nothing here is built yet.

## Why

The house's objects exist only in the shell's `Scene`, numbered by their position in the export file
(`scene.placements`). Nothing in Nodus can say "I hold that chair". So a machine cannot address an object,
data cannot be folded into one (a texture, a triangle group's UVs), and the draw has to read the shell.

## What already exists

- **Turing `ClassSchema`** (`turing/src/compiler/oop_schema.py`): a language-independent class (fields with
  types, slots and counts; methods with signatures and body references; bases). Written as text, SCHEMA V1.
- **Nodus `GenericObject`** (`nodus/include/generic_object.h`): any class as one C++ type. A `ClassBinding` is
  bound once per class; methods bind by name to tools the destination owns; dispatch looks in the object's
  own class.
- **Stateful tables** (`nodus/include/table_object.h`): a table with a class (`nodus.table-class.v1`, Turing's
  C layout) holds one object of it; every row reads and writes its fields by name. A `GenericObject` can view
  that table's object.
- **Nesting:** a nested canvas knows its parent and the row holding it (`nodus_headless_canvas_parent`).
- **The map:** places (rooms) are tables on the map canvas; crossings are its edges.
- **The house model already names every part by its nesting:** `office/desk_chair/desk-chair.frame` is
  place / object / part. 77,756 parts, 77 placements, 613 part roles (`part_role`), 32 kinds.

## The shape

- **A class table per class.** Its rows are the class's methods. Its object holds every instance's fields as
  columns: each field has `count` = the number of instances (times the field's own width). One block of
  memory per class, so a method runs over all instances at once.
- **An instance is (class, index), plus an identity minted from its name** at export, so it does not move
  when other objects are added.
- **Parts are fields of their object's class** (a chair's frame, back, cushion: each with its pose, meshes,
  material and texture columns). What only some instances have is a child object.
- **The map holds the directory:** each place lists the identities of its objects; each identity has its
  class table, its index and its place path. Text resolves here: "the chair in the office" -> an identity
  -> class table, index.
- **Machines act by identity:** an order addressed to an identity lands in that class table's columns.
  A screen's machine writes its screen's texture column; Walk / Collide writes pose columns.
- **The draw reads the class tables' pose and texture columns.** `Scene` loses its objects.

## Steps

1. The export mints identities and writes the class tables (schema + instance columns) and the directory.
2. The map machine loads them: class tables on the map canvas, the directory in MapState.
3. Orders by identity; Walk / Collide writes pose columns there instead of its own pose array.
4. The draw reads pose and texture columns; screens' machines write texture columns.
5. `Scene` stops holding placements.

## Open

- What counts as a class: the object's maker (`desk-chair`, parts as its fields), or the part role.
- Where class-table reads happen for the draw (the library, or the tables directly under a ticket).

## Settled 2026-12-18: where the objects live and how they flow

The owner: objects and their updates feed into the object holding their reference copy; a new reference copy sends a
delta to the machines that need objects. That is mesh metadata, so it belongs with the geometry's source: the
Blueprint, in an interior design layer. Built (Turing 3b88035ab, outer f0ca055):

- The Objects canvas is held by the Blueprint's `interior_design` chip, no longer by the House Map Server.
- Each class table announces its own changes on its own invisible cable into the layer's reference copy.
- Each announcement goes on as the reference copy's delta (today to the Phong board).
- Nobody edits the reference copy by request. A class takes orders from the machines that move its objects.
