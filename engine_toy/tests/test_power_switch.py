import numpy as np

import hal_panel
from studio_property import _face_controls


def _rocker(position=None):
    node = {"identity": "rack/unit/unit.power_switch", "part_role": "control-button", "control_role": "power",
            "control_label": "POWER", "control_positions": ["OFF", "ON"], "setting": "power", "power_switch": True,
            "reference_position": [0., 0., 0.], "body_half_extent_m": [.009, .006, .003]}
    if position:
        node["control_position"] = position
    corners = np.array([[x, y, z] for x in (-.009, .009) for y in (-.006, .006) for z in (-.003, .003)])
    control, = _face_controls([node], {node["identity"]: corners}, board_controls={})["rack/unit"]
    return control


def test_rear_rocker_is_a_power_control_whose_action_is_its_start_position():
    assert (_rocker()["machine"], _rocker()["action"]) == ("power", "on")
    assert (_rocker("OFF")["machine"], _rocker("OFF")["action"]) == ("power", "off")
    assert not _rocker()["drag"]


def test_hal_starts_with_its_rear_rocker_off():
    rockers = [p for p in hal_panel.panel().parts if p.attributes.get("power_switch")]
    assert [p.attributes.get("control_position") for p in rockers] == ["OFF"]
