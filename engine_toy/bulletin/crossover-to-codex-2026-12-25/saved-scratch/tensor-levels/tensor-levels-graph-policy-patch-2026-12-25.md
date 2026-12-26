# Level and time budget on the graph policy: the exact change

Approved by the owner. Written against Nodus `7a70eb3`; nothing is applied, compiled or tested.
*Level*: how far a job is stripped, 0 = whole. *Budget*: the time an order should be back in.

**One difference from what the owner was told.** I said the host would send the two numbers to the library as request
packets. Reading the host, the better way is the one `batch` already uses: a setting of the table, which its rows ask
for. No packet is put on a cable that already has a writer, and it saves, clones, reverts and reports as `batch` does.
What the owner sees is the same: one policy request sets batch, level and budget, with trial and revert.

**It has no effect on today's house**: level and budget act only on programs run by law workers, and the house has none.

## `include/graph_policy.h`

- `kVersion = 5`.
- `Table`, after `batch`: `int32_t level = kLeave;` (0..64) and `int32_t budget = kLeave;` (microseconds, 0 = none,
  up to 2,000,000,000). `static_assert(sizeof(Table) == 40)`.
- `valid(Table)`: add `in(t.level, 0, 64) && in(t.budget, 0, 2000000000)`.
- `differing()`: add `&Table::level, &Table::budget` to the tables' `pick`.

## The setting itself (each beside the `batch` one)

- New `include/row_stress.h`: `struct RowStress { const int32_t level, budget; };`
- `include/graph_runtime.h`: `std::vector<std::shared_ptr<nodus::RowStress>> module_stress;` (null = 0 and 0).
- `include/canvas_abi.h`, `include/inl/canvas_abi_rope_map.inl`: `gp_canvas_set_module_stress(ctx, module, level, budget)`
  and `gp_canvas_get_module_stress(ctx, module, &level, &budget)`, with the ranges above. Also there: clear
  (line 921), copy to a cloned table (1072), `erase_at` (1203).
- `include/thread_manager.h`: the module record gets `std::shared_ptr<nodus::RowStress> stress;`
  `include/inl/canvas_abi_table_step.inl` (337) fills it.
- `include/tool_api.h`, last member of `ToolRowPortAccess`:
  `int32_t (*stress)(void* host, int32_t* level, int32_t* budget) = nullptr;` (1 when the table has either).
- `src/thread_manager.cpp`: `row_port_stress` beside `row_port_batch` (408), assigned at 1897.
- `include/fused_rows.h` (290): forward it as `batch` is forwarded.

## `src/headless/nodus_headless_abi.cpp`

- `PolicySetting::Kind`: append `level, budget` after `batch`. Append only: the numbers are saved in `BUILT_SETTING`.
- `BUILT_SETTING` read (2158): the limit becomes `PolicySetting::budget`.
- `set_policy` (5131): two cases. Each reads the present pair, changes its own half and sets the pair.
- `built_policy` (5219): two more arms, `t.level` and `t.budget`.
- `current` (5307): fill `t.level` and `t.budget`.
- `apply` (5359): read the pair with the others; `want(level ...)` and `want(budget ...)` after `batch` (5362).
- `confirm`, `revert` and trial expiry need no change: they work on the list of settings.
- Save (2473): `MODULE_STRESS <module> <level> <budget>` when either is not 0. Load: beside `MODULE_BATCH`
  (2002, 2105, 2230). An older program will not know this record.

## The library row (mine, once the checkout service answers)

At the start of each pass it asks `row_ports->stress`. With both a table setting and its own `Level`/`Budget` requests
in force, the deeper level and the shorter budget hold. Budget x 1000 = nanoseconds.

## Others that carry the version or the record size

- `tools/house_graph.py`: line 105 (`4` -> `5`), 106 (`<8i` -> `<10i`), 114 and `TABLE_FIELDS` (add the two names).
- `tests/test_house_graph.py`: its answer record and its "32 bytes a table" text.
- `studio-game/tools-2026-12-22/policy.py` writes version 2, so the present host already refuses it.
- `graph_solver.cpp`, `graph_view.cpp`, `policy_port.h`, `tools/work_time.cpp` and the C++ tests use the header: rebuild.

## Lay and rebuild

`ToolRowPortAccess` grows at its end, so host and rows must come from one build: do it with a full lay.

## Test to add (`tests/hook_settings_test.cpp`)

Apply level 2 and budget 5000 on trial: `current` shows them; `revert` gives 0 and 0; apply and `confirm`: `built`
still shows 0 and 0; save and load keeps them; level 65 is refused as out of range with nothing changed.
