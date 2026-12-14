import board_layout
import back_panel
import front_panel
import pytest
import sheet_metal
from stock import fabricator_stock
from tone_generator_parts import tone_generator
from workbench import panel_draft


def test_live_signal_generator_routes_its_front_ribbon_inside_the_chassis(tmp_path):
    machine = tone_generator({}, live_lcd=True)
    jobs = front_panel.fit(machine)

    assert jobs and all(not job.unrouted for job in jobs)
    panel = next(part for part in machine.parts if part.part_role == "panel-board")
    floor = next(part for part in machine.parts if part.attributes.get("hull") == "bottom-pan")
    front = next(part for part in machine.parts if part.attributes.get("hull") == "front-panel")
    assert panel.position[1] - panel.half_extent_m[1] >= floor.position[1] + floor.half_extent_m[1]
    assert panel.position[1] + panel.half_extent_m[1] < front.position[1] + front.half_extent_m[1]
    assert any(len(lines) == 30 for lines in panel.attributes["ribbons"].values())
    job, = jobs
    files = board_layout.fabrication_files(job)
    key = panel.attributes["fabrication_key"]
    assert key == board_layout.fabrication_key(files)
    assert key == board_layout.fabrication_key({name:text.replace("\r\n","\n") for name,text in files.items()})
    files[f"{job.design.name}.drl"] += "\nchanged drill revision"
    assert key != board_layout.fabrication_key(files)
    assert not fabricator_stock().check(job.design)
    board_layout.write(job,tmp_path)
    pos = (tmp_path / f"{job.design.name}-pos.csv").read_text(encoding="utf-8").splitlines()
    assert len(pos) == len(job.design.components) + 1
    assert all(row.strip() for row in pos)


def test_workbench_panel_edits_move_the_cut_and_the_matching_pcb_footprint():
    machine = tone_generator({}, live_lcd=True)
    params = dict(k_factor=.4,return_radius_m=.0004)
    previous = panel_draft(machine,**params)
    knob = next(part for part in machine.parts if part.identity.endswith(".knob_fine"))
    rear = next(part for part in machine.parts if part.identity.endswith(".ref_input"))
    knob.position = (knob.position[0]+.001,knob.position[1]+.002,knob.position[2])
    rear.position = (rear.position[0]+.003,rear.position[1]+.001,rear.position[2])
    edited = panel_draft(machine,**params)
    front, = edited.front_boards
    assert edited.rear_board is not None
    other, = previous.front_boards
    assert board_layout.fabrication_files(front) != board_layout.fabrication_files(other)
    assert board_layout.fabrication_files(edited.rear_board) != board_layout.fabrication_files(previous.rear_board)
    (_, (fx,fy), _), = front_panel.panel_layouts(machine)
    _, (_,rx,ry,_) = back_panel.panel_layout(machine)
    panel = next(part for part in machine.parts if part.attributes.get("hull") == "front-panel")
    back = next(part for part in machine.parts if part.attributes.get("hull") == "back-panel")
    cx,cy = panel.attributes["rack"]["case_front_m"][:2]
    for board, pattern, part, label, origin, panel_center, sign in (
        (front,edited.patterns.front,knob,"KNOB_FINE",(fx,fy),(cx,cy),1.),
        (edited.rear_board,edited.patterns.back,rear,"REF_INPUT",(rx,ry),back.position[:2],-1.),
    ):
        hole = next(drill for drill in pattern.drills if drill.source == part.identity)
        footprint = next(component for component in board.design.components if component.value.endswith(label))
        px,py = footprint.at
        assert (origin[0]+sign*px*.001,origin[1]+py*.001) == pytest.approx(part.position[:2],abs=5e-7)
        assert tuple(hole.center_m[i]+panel_center[i] for i in range(2)) == pytest.approx(part.position[:2])
    assert len(edited.patterns.front.cutouts_m) == 1  # LCD
    assert len(edited.patterns.back.cutouts_m) == 2  # mains inlet and rocker

    other_knob = next(part for part in machine.parts if part.identity.endswith(".knob_coarse"))
    knob.position = other_knob.position
    with pytest.raises(ValueError,match="overlaps another cut"):
        sheet_metal.case_patterns(machine,**params)
