"""Fabricator daughterboard whose only storage is a Nodus canvas edge."""

import pcb


VIDEO = pcb.Signal("i64", 1, 1, 60, "AbstractTensor")
FRAME_DESCRIPTOR = pcb.RESIDENT_VIDEO_FRAME
TOOL = "nodus.canvas_row"


def buffer_board(*, slots=2, keep=0, signal=VIDEO):
    """Two panel contacts bind the input and output of the same FIFO."""
    if slots < 1 or not 0 <= keep <= slots:
        raise ValueError("Buffer retention must fit its Nodus FIFO")
    name = "video-buffer"
    chip = pcb.Chip("fifo", "nodus", (pcb.Pin("frame_in", "in", signal), pcb.Pin("frame_out", "out", signal)),
                    source=TOOL, settings={"slots": slots, "keep": keep})
    return pcb.Machine(name, [pcb.Board("buffer", [chip])], [
        pcb.Connector("frame_in", "fifo.frame_in", f"{name}.frame_in", "idc"),
        pcb.Connector("frame_out", "fifo.frame_out", f"{name}.frame_out", "idc"),
    ])


def matrix_board(owner, *, relay=False, wired_head=False):
    """Independent Screen, Projector, and TV selectors on the live video output card."""
    control = pcb.Signal("i64", 1, 1, 60, "Video source selector")
    ports = (("player_video", "in"), ("studio_video", "in"), ("map_video", "in"), ("slime_video", "in"),
             ("shell_video", "out"), ("projector_video", "out"), ("tv_video", "out"))
    selectors = ("shell_source", "projector_source", "tv_source")
    if relay:
        ports = (("player_video", "in"), ("studio_video", "in"), ("shell_video", "out"))
        selectors = ("dt_output_source",)
    elif wired_head:
        ports = (("player_video", "in"), ("studio_video", "in"),
                 ("shell_video", "out"), ("projector_video", "out"))
        selectors = ("shell_source", "projector_source")
    chip = pcb.Chip("switch", "nodus",
                    tuple(pcb.Pin(name, mode, FRAME_DESCRIPTOR) for name, mode in ports)
                    + tuple(pcb.Pin(name, "state", control) for name in selectors),
                    source="nodus.studio.video.dt_matrix" if relay else "nodus.studio.video.matrix")
    chips, traces = [chip], []
    if wired_head:
        packet = pcb.Signal("i64",1,1,120.,"framed display tensor handle")
        ethernet = pcb.Signal("i64",1,1,120.,"frame")
        chips.extend((
            pcb.Chip("packet","nodus",(pcb.Pin("frame","in",FRAME_DESCRIPTOR),pcb.Pin("wire","out",packet)),
                     source="frame_tensor_packet"),
            pcb.Chip("head","nodus",(pcb.Pin("video","in",packet),pcb.Pin("line","out",ethernet)),
                     source="tcp_byte_stream"),
        ))
        traces.extend((pcb.Trace("switch.shell_video",("packet.frame",)),
                       pcb.Trace("packet.wire",("head.video",))))
    return pcb.Machine("video-matrix", [pcb.Board("output", chips, traces)], [
        *[pcb.Connector(name, f"switch.{name}", f"{owner}.{name}",
                        "dvi-d" if relay or name in ("map_video","slime_video","projector_video","tv_video") else "idc")
            for name, _ in ports if not (wired_head and name == "shell_video")],
          *([pcb.Connector("Wired display","head.line",f"{owner}.head","rj45")] if wired_head else []),
        *[pcb.Connector(name, f"switch.{name}", f"{owner}.knob_{name}", "panel-control") for name in selectors],
    ])
