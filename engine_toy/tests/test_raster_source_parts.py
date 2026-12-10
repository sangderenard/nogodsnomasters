"""The raster scan generator: the knobs and the X, Y, Z outputs in one row; R, G, B IN and the guns' Z on the back."""
import pytest

import crt_bench
import crt_raster_source as law
import machine_obj
import raster_source_parts as raster
from studio_parts import studio_part


@pytest.fixture(scope="module")
def regions():
    return machine_obj.part_regions(studio_part("raster-source", raster.raster_source()))


def test_it_holds_no_picture_its_video_comes_in(regions):
    assert not [r for r in regions if r["role"] == "media"]
    ins = {r["carries"] for r in regions if r["role"] == "connector" and r["flow"] == "in"}
    assert {"raster_video_r", "raster_video_g", "raster_video_b"} <= ins


def test_the_outputs_carry_the_laws_columns(regions):
    outs = {r["carries"] for r in regions if r["role"] == "connector" and r["flow"] == "out"}
    assert outs == {"raster_x", "raster_y", "raster_z", "raster_z_r", "raster_z_g", "raster_z_b",
                    "raster_sync", "ref"}
    outs.discard("ref")                 # the 10 MHz reference: the bench's clock, not a law column
    published = {str(eq.lhs).removesuffix("_next") for stage in law.stage_laws().values()
                 for eq in stage}
    assert outs <= published


def test_each_knob_sets_a_law_column(regions):
    knobs = [r for r in regions if r["role"] == "control" and r.get("control") != "power"]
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
