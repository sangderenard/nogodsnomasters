"""Host transport for the Grand Tensor Press's native, haloed material tiles."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import inspect
from itertools import islice, product
from pathlib import Path

import numpy as np

from grand_tensor_press import PressStroke, grand_tensor_press, sheet_law
from grand_tensor_press_material import material_stages


# These are initial media recipes. The weights are mass fractions, in raster order.
_TIP = (.02, .11, .02, .11, .48, .11, .02, .11, .02)
_FIBER = (.025, .075, .025, .125, .50, .125, .025, .075, .025)
_CENTER = (0., 0., 0., 0., 1., 0., 0., 0., 0.)


@dataclass(frozen=True)
class PressMedia:
    footprint: tuple = _TIP
    fiber: tuple = _FIBER
    soak: float = .44
    soaked_density: float = .65
    paper_reflectance: tuple = (.97, .96, .93)

    def __post_init__(self):
        for kernel in (self.footprint, self.fiber):
            if (len(kernel) != 9 or not np.isfinite(kernel).all() or min(kernel) < 0
                    or not np.isclose(sum(kernel), 1., rtol=0., atol=1e-12)
                    or any(kernel[i] != kernel[j] for i, j in ((0, 2), (0, 6), (0, 8), (1, 7), (3, 5)))):
                raise ValueError("ink kernels need nine mirror-symmetric, normalized nonnegative taps")
        if (len(self.paper_reflectance) != 3
                or not all(0. <= v <= 1. for v in (*self.paper_reflectance, self.soak, self.soaked_density))):
            raise ValueError("media fractions must be between zero and one")

    def inputs(self, channel):
        return dict(footprint=np.array([self.footprint], dtype=np.float64),
                    wick=np.array([self.fiber], dtype=np.float64),
                    center=np.asarray([_CENTER]), soak=np.array([self.soak], dtype=np.float64),
                    soak_density=np.array([self.soaked_density], dtype=np.float64),
                    reflectance=np.array([self.paper_reflectance[channel]], dtype=np.float64),
                    detector=np.full((1, 4), .25), contact=np.ones(1))


def _reflect(start, stop, extent):
    """Half-sample reflection at the physical sheet edge only."""
    position = np.arange(start, stop) % (2 * extent)
    return np.minimum(position, 2 * extent - 1 - position)


class CompiledPress:
    """Compile a static material tile once and supply ordinary page buffers."""

    def __init__(self, directory, tile=128):
        from src.common.tensors.accelerator_backends.ssa_backend import (
            SSATensorOperations, SSATensorProgram,
        )
        from src.compiler.llvm_training_runtime import compile_native_graph_forward

        if type(tile) is not int or tile < 2 or tile % 2:
            raise ValueError("tile width in exposure sites must be an even integer")
        self.tile = tile
        span = (1, 1, tile + 4, tile + 4)
        shapes = {name: data.shape for name, data in PressMedia().inputs(0).items()}
        shapes.update(plate=span, ground=span, mask=span)
        name = f"grand_tensor_press_{tile}"
        program = SSATensorProgram(name)
        bindings = {key: SSATensorOperations.input(program, shape) for key, shape in shapes.items()}
        stages, source = material_stages()
        result = sheet_law(**bindings, stages=stages)
        self.native = compile_native_graph_forward(
            result, bindings=bindings, source=source + "\n" + inspect.getsource(sheet_law),
            name=name, directory=Path(directory))

    def run_tile(self, values):
        from src.compiler.ssa_llvm_backend import prepare_artifact_execution

        native = self.native
        feeds = {value_id: values[name] for name, value_id in native.input_value_ids.items()}
        return prepare_artifact_execution(native.artifact, feeds).run().buffers[native.output_value_ids[0]]

    def expose(self, plate, *, ground=0., mask=1., media=PressMedia(), workers=1):
        """Return linear RGB paper reflectance from a 2x-per-axis density plate.

        Plate and ground represent nonnegative complementary ink optical densities
        (cyan, magenta, yellow). Mask=1 selects the authored plate and mask=0
        selects the ground. An even site count is required on both axes.
        """
        plate = np.asarray(plate)
        if plate.ndim != 3 or plate.shape[2] != 3 or any(d < 2 or d % 2 for d in plate.shape[:2]):
            raise ValueError("expected even height and width and three ink density channels")
        if type(workers) is not int or workers < 1:
            raise ValueError("workers must be a positive integer")
        # Broadcast scalar backgrounds and 2D masks without allocating a full canvas.
        def binding(value):
            value = np.asarray(value)
            if value.shape == plate.shape[:2]:
                value = value[..., None]
            return np.broadcast_to(value, plate.shape)

        ground, mask = binding(ground), binding(mask)
        h, w = plate.shape[:2]
        tile = self.tile
        sheet = np.empty((h // 2, w // 2, 3), dtype=np.float32)
        materials = [media.inputs(channel) for channel in range(3)]

        def stamp(task):
            row, col, channel = task
            ys = _reflect(row - 2, row + tile + 2, h)
            xs = _reflect(col - 2, col + tile + 2, w)
            indices = np.ix_(ys, xs)
            state = dict(materials[channel])
            for name, page in (("plate", plate), ("ground", ground), ("mask", mask)):
                region = np.ascontiguousarray(page[..., channel][indices], dtype=np.float64)
                low = region.min()
                high = region.max()
                if not (0. <= low <= high < np.inf) or (name == "mask" and high > 1.):
                    raise ValueError(f"invalid {name} density or coverage on the plate")
                state[name] = region[None, None]
            y, x = row // 2, col // 2
            returned = self.run_tile(state)
            block = sheet[y:y + tile // 2, x:x + tile // 2, channel]
            block[:] = returned[:block.shape[0], :block.shape[1]]

        tasks = product(range(0, h, tile), range(0, w, tile), range(3))
        if workers == 1:
            for task in tasks:
                stamp(task)
        else:
            # Admit only a bounded batch, including when a worker reports an error.
            with ThreadPoolExecutor(max_workers=workers) as pool:
                while batch := tuple(islice(tasks, workers * 2)):
                    for _ in pool.map(stamp, batch):
                        pass
        return sheet


class PressStation:
    """One loaded plate and sheet, operated by the mechanical stroke.

    The caller owns the background executor and the clock. The station ticks
    neither the executor nor a graph. The loaded buffers are borrowed until
    the order completes.
    """

    def __init__(self, press, executor):
        self.press = press
        self.executor = executor
        self.stroke = PressStroke()
        self._loaded = None
        self._print = None

    def geometry(self):
        return grand_tensor_press(self.stroke, paper_loaded=self._loaded is not None or self._print is not None)

    def load(self, plate, *, ground=0., mask=1., media=PressMedia(), workers=1):
        if self.stroke.turns or self._loaded is not None or self._print is not None:
            raise RuntimeError("open the press and unload the current sheet first")
        self._loaded = (plate, dict(ground=ground, mask=mask, media=media, workers=workers))

    def turn(self, delta_turns):
        stroke, contact = self.stroke.turn(delta_turns)
        if contact and self._loaded is not None:
            plate, options = self._loaded
            self._print = self.executor.submit(self.press.expose, plate, **options)
            self._loaded = None
        self.stroke = stroke

    def take_sheet(self):
        """Return the sheet once the press is open and the worker returned it."""
        if self.stroke.turns or self._print is None or not self._print.done():
            return None
        job = self._print
        self._print = None
        return job.result()
