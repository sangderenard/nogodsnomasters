# Python host for Nodus tables

`python_table_host.py` is an application shell. Its `NodusTable` holds one real
`GP_TableContext` from `canvas_tables`, submits AbstractUI row contracts to
`gp_table_set_rows`, and obtains the table pixels and clickable regions from
`gp_table_render_rgba_with_hits`. The served HTML displays only that table
raster in a canvas and overlays row labels in the label gutter Nodus reserves
for callers. **Save table image** exports that canvas, without the surrounding
developer page.

A table may be static (`LiveTableHost(source)` loads a module-level
`table_rows()`) or stateful (`LiveTableHost(source, "ClassName")` constructs the
class and keeps its instance on the Python table). Nodus stays responsible for
the table's appearance and hit geometry. Python dispatches native hitboxes to
the assigned class's `transition(destination, part=..., fraction=...)` method.

The first state class is `electric_post_table.ElectricPostMountTable`. It reads
the slider travel and four electrical contacts from MachineSim's actual
`post_mount()` graph. Its rows show power, requested height, and control state.
The height is explicitly a request; this host does not report physical motion
or a measured post position.

From `C:/dev/Powershell` after the Turing row-contract module is present:

```powershell
$env:PYTHONPATH = 'C:\dev\Powershell\turing'
$env:NODUS_ROOT = 'C:\dev\Powershell\nodus'
python engine_toy/electric_post_table.py
```

Open `http://127.0.0.1:8765/`. Editing `electric_post_table.py` reloads the
class on the next request. A syntax, construction, row, or transition error is
shown on the page; the previous working native table remains available.
`CANVAS_TABLES_LIB` may name a specific native library instead of `NODUS_ROOT`.

The class stores its fields in Turing's `StateTable`, so a successful reload
preserves those fields. A failed reload or control transition restores the
previous `StateTable` snapshot. The browser refreshes the native image but
does not drive simulation time.

The scene dt graph can distribute ticks to this table through the existing
Turing worker engine:

```python
from engine_toy.python_table_host import LiveTableHost, TableDtEngine
from src.common.dt_system.threaded_system import ThreadedSystemEngine

host = LiveTableHost("engine_toy/electric_post_table.py", "ElectricPostMountTable")
worker = ThreadedSystemEngine(TableDtEngine(host))
ok, metrics, state = worker.step(scene_dt, None, host.state_table)
# Stop the worker at scene shutdown: worker.stop()
```

`TableDtEngine` passes the supplied scene dt through Nodus `gp_table_step` to
the assigned class's `tick(dt)` on Turing's compute worker. The graph controls
when and how often that call occurs; this host creates no independent timer.
The worker call waits for the tick result, as required by the existing dt
engine's step contract. The table's requested height is still only a state
request until an electric post actuator consumes it.
