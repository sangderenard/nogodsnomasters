"""Fabricator daughterboard whose only storage is a Nodus canvas edge."""

import pcb


VIDEO = pcb.Signal("i64", 1, 1, 60, "AbstractTensor")
TOOL = "nodus.canvas_row"


def buffer_board(*, slots=2, keep=0):
    """Two panel contacts bind the input and output of the same FIFO."""
    if slots < 1 or not 0 <= keep <= slots:
        raise ValueError("Buffer retention must fit its Nodus FIFO")
    name = "video-buffer"
    chip = pcb.Chip("fifo", "nodus", (pcb.Pin("frame_in", "in", VIDEO), pcb.Pin("frame_out", "out", VIDEO)),
                    source=TOOL, settings={"slots": slots, "keep": keep})
    return pcb.Machine(name, [pcb.Board("buffer", [chip])], [
        pcb.Connector("frame_in", "fifo.frame_in", f"{name}.frame_in", "idc"),
        pcb.Connector("frame_out", "fifo.frame_out", f"{name}.frame_out", "idc"),
    ])
