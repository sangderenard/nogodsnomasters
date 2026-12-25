from dataclasses import fields

import dyno_desk
from engine_cycle_sim import EngineCycleSim, EngineCycleState


def test_every_engine_sim_name_on_the_desk_is_engine_sims():
    console = dyno_desk.dyno_console()
    named = [p.attributes["engine_sim"] for p in console.parts if p.attributes.get("engine_sim")]
    cell = [n for n in named if n["object"] == "EngineCycleSim"]
    assert len(named) == len(cell) == len(dyno_desk.KNOBS) + len(dyno_desk.BUTTONS) + 1 == 11
    assert EngineCycleSim.dyno_drums == 1 and dyno_desk.CELL == {"object": "EngineCycleSim", "dyno_drums": 2}
    for name in cell:
        for setting in (name["setting"],) if "setting" in name else name.get("clear", ()):
            assert hasattr(EngineCycleSim, setting), setting
        if "command" in name:
            assert callable(getattr(EngineCycleSim, name["command"])), name["command"]
    readings = {f.name for f in fields(EngineCycleState)}
    assert set(dyno_desk.READINGS) <= readings
    # Engine Sim has no absorber temperature: when it gains one, that name moves to READINGS
    assert not set(dyno_desk.PER_AXLE) & readings
    shows = next(p.attributes["monitor_shows"] for q in dyno_desk.placements(0., 0.) for p in q.machine.parts
                 if (p.attributes.get("monitor_shows") or {}).get("object") == "EngineCycleSim")
    assert shows["readings"] == list(dyno_desk.READINGS) and shows["per_axle"] == list(dyno_desk.PER_AXLE)
