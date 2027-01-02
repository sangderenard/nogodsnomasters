"""A camera's Wi-Fi card holds its own spool, and the house's export says which cameras have one and what their settings are."""
import building_parts
import camera_link
import fab_chips
import photo_control
import studio_property
import studio_room_parts


def test_the_wifi_card_carries_the_spool():
    chips = {chip.identity if hasattr(chip, "identity") else chip.name: chip for chip in fab_chips.camera_wifi_board().chips}
    spool, = (chip for chip in chips.values() if chip.source == fab_chips.CAMERA_SPOOL)
    assert [pin.name for pin in spool.pins] == ["order_0", "shutter", "photo", "taken_0", "state"]
    assert spool.settings == {"capacity": 256}


def test_the_dark_studio_declares_its_camera_and_lasers():
    room = studio_room_parts.dark_studio(building_parts.STUDIO_HEIGHT, building_parts.SIGNAL_SLEEVE, east_wall=False,
                                         west_shared=True, west_open=True).document
    camera, = camera_link.survey(room)
    assert camera["owner"] == "optics_bench/overhead_camera" and not camera["carried"]
    assert "dark_studio/" + camera["owner"] in photo_control.CAMERAS
    lasers = {laser["group"]: laser for laser in studio_property.studio_lasers(room["nodes"])}
    assert {group: laser["profile"] for group, laser in lasers.items()} == {
        "optics_bench/laser": "laser_532nm_green", "laboratory_bench/laser_green": "laser_532nm_green",
        "laboratory_bench/laser_red": "laser_633nm_HeNe", "laboratory_bench/laser_cyan": "laser_488nm_cyan"}
    assert all(abs(sum(v * v for v in laser["direction"]) - 1.) < 1e-9 for laser in lasers.values())


def test_a_house_without_control_units_has_no_settings():
    assert photo_control.survey({"nodes": []}) is None


def test_every_unit_gives_its_controls_as_fields():
    nodes = []
    for stage in photo_control.STAGES:
        machine = photo_control.control_unit(stage)
        graph = machine.document if hasattr(machine, "document") else machine.build_graph()
        nodes += graph["nodes"]
    found = photo_control.survey({"nodes": nodes})
    controls = {control["name"]: control for unit in found["units"] for control in unit["controls"]}
    assert controls["camera_estimator"]["positions"] == ["gpu-caustic", "native-t5", "light-bake"]
    assert controls["light_bake.style"]["positions"] == ["bench", "diagram", "beams"]
    assert sum(bool(unit["selector"]) for unit in found["units"]) == 1
    knobs = {knob["identity"]: knob for unit in found["units"] for knob in unit["knobs"]}
    assert len(knobs) == sum(len(stage[1]) for stage in photo_control.STAGES.values()) == 48
    assert set(knobs) <= {node["identity"] for node in nodes}
    assert knobs["photo-camera.knob_camera_identity"]["step"] == len(photo_control.CAMERAS)
    assert all(control["range"][0] <= control["start"] <= control["range"][1] for control in controls.values())


def test_the_camera_router_leaves_the_printers_its_own():
    """The house pairs the printer with the one antenna marked router_wifi_peer; the cameras' router is another machine."""
    nodes = camera_link.fibre_router().build_graph()["nodes"]
    assert any(node.get("camera_wifi") for node in nodes)
    assert not any(node.get("router_wifi_peer") for node in nodes)


def test_control_photographs_follow_the_fitted_knobs_in_their_own_plane():
    import numpy as np
    from rack_photo_regions import settings_layers

    nodes, face = {}, []
    for stage in photo_control.STAGES:
        machine = photo_control.control_unit(stage)
        graph = machine.document if hasattr(machine, "document") else machine.build_graph()
        for node in graph["nodes"]:
            nodes[node["identity"]] = node
            if pointer := node.get("control_pointer"):
                face.append({"id": node["identity"], "action": node["setting"].replace(".", "_"),
                             "pointer": pointer, "normal": [1, 0, 0], "right": [0, 0, -1], "up": [0, 1, 0]})
    settings = photo_control.survey({"nodes": list(nodes.values())})
    routes = {k["identity"]: k for unit in settings["units"] for k in unit["knobs"]}
    layers = list(settings_layers(nodes, {"": face}, settings["units"]))
    assert {s["layer"] for s in layers} == routes.keys()
    for layer in layers:
        route = routes[layer["layer"]]
        assert (layer["kind"], layer["field"]) == (route["kind"], route["field"])
        poses = np.array(layer["poses"])
        if route["kind"] == "switch":
            assert len(np.unique(poses.round(10), axis=0)) == len(poses) == route["step"]
        else:
            assert layer["step"] == route["step"]
            np.testing.assert_allclose(poses[0], poses[-1], atol=1e-14)
        for flat in poses:
            pose = flat.reshape((4, 4), order="F")
            np.testing.assert_allclose(pose @ [*layer["center"], 1.], [*layer["center"], 1.], atol=1e-14)
            np.testing.assert_allclose(pose @ [1., 0., 0., 0.], [1., 0., 0., 0.])
