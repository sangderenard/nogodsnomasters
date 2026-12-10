"""The raster video source: a floppy drive and the X, Y, Z outputs in one row."""
import pytest

import crt_bench
import crt_raster_source as law
import machine_obj
import raster_source_parts as raster
from studio_parts import studio_part


@pytest.fixture(scope="module")
def regions():
    return machine_obj.part_regions(studio_part("raster-source", raster.raster_source()))


def test_the_disk_drive_loads_a_picture_into_the_frame_store(regions):
    media = [r for r in regions if r["role"] == "media"]
    assert len(media) == 1
    assert media[0]["kind"] == "floppy-3.5" and media[0]["setting"] == "frame_store"


def test_the_outputs_carry_the_laws_columns(regions):
    outs = {r["carries"] for r in regions if r["role"] == "connector" and r["flow"] == "out"}
    assert outs == {"raster_x", "raster_y", "raster_z", "raster_sync", "ref"}
    outs.discard("ref")                 # the 10 MHz reference: the bench's clock, not a law column
    published = {str(eq.lhs).removesuffix("_next") for stage in law.stage_laws().values()
                 for eq in stage}
    assert outs <= published


def test_each_knob_sets_a_law_column(regions):
    knobs = [r for r in regions if r["role"] == "control"]
    assert len(knobs) == len(raster.KNOBS)
    assert all(r["law_column"] in law.PARAMS for r in knobs)


def test_the_picture_bench_patches_x_y_and_z():
    doc = crt_bench.raster_bench().build_graph()
    runs = {e["identity"].split("/")[0]: e["connects"] for e in doc["edges"] if e.get("connects")}
    assert runs == {name: [a, b] for name, a, b, _s in crt_bench.RASTER_PATCHES}


def test_x_and_y_in_feed_the_laws_inputs(regions):
    ins = {r["carries"] for r in regions if r["role"] == "connector" and r["flow"] == "in"}
    assert {"raster_x_input", "raster_y_input"} <= ins <= set(law.PARAMS) | {"ref"}
    (scan,) = [r for r in regions if r["role"] == "control" and r["control"] == "scan"]
    assert scan["control_positions"] == ["off", "run"]
