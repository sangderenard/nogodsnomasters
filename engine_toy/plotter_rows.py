"""The strip-chart recorder's pen delay: a Nodus row (AbstractTensor, compiled with the row-tool compiler).

Each pen's input is written into its own ring of HISTORY samples at the write head, and read back `delay` samples
behind the head, between two stored samples by linear interpolation, so each pen draws its input as it was when
the paper under the common time line passed its nib (plotter_law's `delay_k`, converted to samples at the row's
rate). One lane a pen, all four in one call; no gather: the write and the read are weights over the ring's index,
so the row is a batch of plain tensor arithmetic.

Columns (PENS lanes, HISTORY the ring):
  in      history [PENS, HISTORY], head [PENS, 1] (the write position), sample [PENS, 1] (the pen's BNC IN),
          delay [PENS, 1] (samples behind the head), index [1, HISTORY] (0 .. HISTORY - 1, a constant)
  out     history_next, head_next, delayed [PENS, 1]
"""
from plotter_law import PENS

RATE_HZ = 1000.0                 # the pens' own tick: a strip chart is read at 1 kHz, not the audio rate
HISTORY = 8192                   # 8.2 s of history: the longest delay, at the slowest chart speed (5 mm/s), is 5.4 s

PEN_DELAY_SOURCE = f'''
def pen_delay_row(history, head, sample, delay, index):
    write = (1.0 - (index - head).abs()).clamp(min=0.0, max=1.0)
    history_next = history * (1.0 - write) + sample * write
    head_up = head + 1.0
    head_next = head_up - {float(HISTORY)} * ((head_up - {HISTORY - 0.5}) * 1000000.0).clamp(min=0.0, max=1.0)
    at = head - delay
    at = at + {float(HISTORY)} * ((0.0 - at) * 1000000.0).clamp(min=0.0, max=1.0)
    read = (1.0 - (index - at).abs()).clamp(min=0.0, max=1.0)
    delayed = (history_next * read).sum(dim=1, keepdim=True)
    return history_next, head_next, delayed
'''
PEN_DELAY_INPUTS = ("history", "head", "sample", "delay", "index")
PEN_DELAY_OUTPUTS = ("history_next", "head_next", "delayed")
PEN_DELAY_SHAPES = {"history": [PENS, HISTORY], "history_next": [PENS, HISTORY], "head": [PENS, 1],
                    "head_next": [PENS, 1], "sample": [PENS, 1], "delay": [PENS, 1], "delayed": [PENS, 1],
                    "index": [1, HISTORY]}


def row_request(output_dir, *, turing_root=None, backend="llvm"):
    """Write the pen delay row's request for nodus/tools/turing_row_tool_compiler.py -> its path."""
    import hot_light_rows
    return hot_light_rows.write_row_request("pen_delay_row", PEN_DELAY_SOURCE, PEN_DELAY_INPUTS, PEN_DELAY_OUTPUTS,
                                            PENS, output_dir, turing_root=turing_root, backend=backend,
                                            shapes=PEN_DELAY_SHAPES)


def reference(history, head, sample, delay, index):
    """The row's arithmetic in numpy (the check the compiled row is held to)."""
    import numpy as np
    write = np.clip(1.0 - np.abs(index - head), 0.0, 1.0)
    history_next = history * (1.0 - write) + sample * write
    head_next = np.where(head + 1.0 > HISTORY - 0.5, head + 1.0 - HISTORY, head + 1.0)
    at = head - delay
    at = np.where(at < 0.0, at + HISTORY, at)
    read = np.clip(1.0 - np.abs(index - at), 0.0, 1.0)
    return history_next, head_next, (history_next * read).sum(axis=1, keepdims=True)
