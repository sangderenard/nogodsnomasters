# Generator engine pin: whole and exact (2026-12-24)

Committed `677d20c4a` on `claude/plant-engine-state` (workspace), cut from `claude/next-lay-together` at `ee345ca`. Not pushed, not submitted, not laid.

## Before it is laid
- **The pins are wider.** C18 plant 4,100 -> 4,416 doubles; house generator 1,860 -> 2,065; dyno cell 3,417 -> 3,682. A card laid with the old width is refused by the chip ("engine state pin holds N doubles"), and the card class and the engine_toy code must therefore change together, in one lay. Do not merge this into an engine_toy that a running house with generator or dyno cards reads from.
- 7 saved canvases under `studio-game/*/` were scanned: none holds an `engine` pin or names the generator chip.
- `nodus/module_library/source/tools/generator_engine_chip.py` is a copy of the old chip. It needs the new one (not changed here: another repository). `dyno_cell_chip.py` too, if it is copied the same way.

## What was wrong
1. 232 to 5,038 values were not in the pin (more the longer it had run).
2. Node and circuit slots followed the order of a set of names, different in every process.
3. The first C18 built in a process was a smaller engine than every later one: pump 64.93 against 65.22 L/min. `dressing.py:530` writes the measured runner length on the shared engine after the radiator was sized. The two chips now settle it first. The fault itself is still there for anything else that builds an engine once.

## Still open
- 13 other catalogue engines drift within five steps of a restore (names in `engine_state.py`).
- Battle damage (punctures, missing parts, fires) is not in the pin.
- The saved-canvas test puts the pin in the card's real exported class and uses Nodus's own save and load. A whole laid house, saved while running and reopened, was not tried.

Run: `PYTHONPATH=C:/dev/Powershell/turing NODUS_HEADLESS_DLL=<nodus_headless.dll> python -m pytest tests/test_generator_engine_pin.py` in `engine_toy`.
