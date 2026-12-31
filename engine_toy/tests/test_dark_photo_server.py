"""The Dark Studio's photo server: orders come in over its REST card, a worker process takes the pictures."""
import json
import sys
import time
from functools import lru_cache
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import dark_photo_server as photo  # noqa: E402
import pcb  # noqa: E402
import rest_chip  # noqa: E402


@pytest.fixture
def disk(tmp_path, monkeypatch):
    folder = tmp_path / "table.lightbake"
    folder.mkdir()
    (tmp_path / "orders").mkdir()
    (folder / "bake.json").write_text(json.dumps({"created": "2026-12-30", "sources": [photo.CYAN], "notes": {}}))
    monkeypatch.setenv("DARK_PHOTO_DISK", str(tmp_path))
    monkeypatch.setattr(photo, "_worker", None)
    monkeypatch.setattr(photo, "_stopped", None)
    monkeypatch.setattr(photo, "_seen", {})
    monkeypatch.setattr(photo, "_feed", None)
    monkeypatch.setattr(photo, "_feed_broke", None)
    return tmp_path


@lru_cache(maxsize=1)
def card_board():
    board, = (part for part in photo.dark_photo_server().parts if "pcb_machine" in part.attributes)
    return board.attributes["pcb_machine"]


class Card:
    """The server's card as the network sees it: its placed manifest, and its chip run one turn at a time."""

    def __init__(self):
        chips = [chip for row in card_board()["boards"] for chip in row["chips"]]
        self.chip, = (chip for chip in chips if chip["name"] == photo.CHIP)
        rest, = (chip for chip in chips if chip["kind"] == "rest")
        self.router = rest_chip.Router([yaml.safe_load(rest["source"])])
        size = lambda pin: pin["signal"]["lanes"] * pin["signal"]["frame"]     # noqa: E731
        self.pins = {pin["name"]: bytes(size(pin)) for pin in self.chip["pins"]}
        self.tickets = 0

    def turn(self):
        state = [pin["name"] for pin in self.chip["pins"] if pin["direction"] == "state"]
        out = [pin["name"] for pin in self.chip["pins"] if pin["direction"] == "out"]
        got = photo.orders_row(*(self.pins[name] for name in state))
        for name, value in zip(out + state, got, strict=True):
            assert len(value) == len(self.pins[name])
            self.pins[name] = value

    def put(self, path, record):
        self.tickets += 1
        body = f"{self.tickets}\t{json.dumps(record)}\n"
        _, pin, value = self.router.route(photo.ADDRESS, "PUT", path, body)
        name = pin.removeprefix(f"{photo.CHIP}.")
        self.pins[name] = value.encode().ljust(len(self.pins[name]), b"\0")
        self.turn()
        ticket, _, answer = self.pins["reply"].rstrip(b"\0").decode().rstrip("\n").rpartition("\n")[2].partition("\t")
        assert ticket == str(self.tickets)
        return json.loads(answer)

    def get(self, path):
        self.turn()
        _, pin, _ = self.router.route(photo.ADDRESS, "GET", path, None)
        return json.loads(self.pins[pin.removeprefix(f"{photo.CHIP}.")].rstrip(b"\0"))


def test_an_order_over_the_card_is_filed_and_the_worker_is_started_not_waited_for(disk, monkeypatch):
    started = []

    class Running:
        def poll(self):
            return None

    monkeypatch.setattr(photo, "start_worker", lambda where: started.append(where) or Running())
    card = Card()
    assert {row["angle"] for row in card.get("/angles")["angles"]} == set(photo.ANGLES)
    assert [row["bake"] for row in card.get("/bakes")["bakes"]] == ["table"]
    assert card.put("/orders/submit", {"angle": "bands", "bake": "table", "brightness": {photo.CYAN: .5}}) == {"order": 1}
    row, = card.get("/orders")["orders"]
    assert (row["order"], row["angle"], row["state"]) == (1, "bands", "queued")
    card.turn()
    assert started == [str(disk)]
    filed = photo.read_orders(disk)[1]["order"]
    assert filed["brightness"] == {photo.CYAN: .5} and filed["look"] == photo.ANGLES["bands"]["look"]
    assert card.put("/orders/cancel", {"order": 1}) == {"cancelling": 1}
    assert "not waiting" in card.put("/orders/cancel", {"order": 7})["refused"]


@pytest.mark.parametrize("order, why", [
    ({"angle": "nowhere", "bake": "table"}, "angle is one of"),
    ({"angle": "bands", "bake": "../table"}, "small letters"),
    ({"angle": "bands", "bake": "missing"}, "no bake missing"),
    ({"angle": "bands", "bake": "table", "width": 1e6}, "width"),
    ({"angle": "bands", "bake": "table", "turn": .5}, "does not turn"),
    ({"angle": "bands", "bake": "table", "look": {"parts": 1}}, "no parts"),
    ({"angle": "bands", "bake": "table", "brightness": {photo.CYAN: float("nan")}}, "brightness"),
    ({"angle": "bands", "bake": "table", "exposure": 2}, "no exposure"),
    ({"angle": "bands", "bake": "table", "rays": 10 ** 10}, "do not fit"),
    ({"angle": "bands", "bake": "fresh", "new_bake": {}}, "needs rays"),
    ({"angle": "bands", "bake": "table", "new_bake": {}, "rays": 1}, "exists"),
    ({"angle": "bands", "bake": "table", "animation": {"kind": "mov"}}, "kind is one of"),
    ({"angle": "bands", "bake": "table", "animation": {"chunks_per_frame": 2}}, "no chunks_per_frame"),
    ({"angle": "orbit", "bake": "table", "turn": .5, "animation": {}}, "leave out turn"),
    ({"angle": "wave-phase", "bake": "table", "animation": {}}, "still picture"),
])
def test_an_order_that_cannot_be_taken_is_refused_with_its_reason(disk, order, why, monkeypatch):
    space = photo.shutil.disk_usage(disk)._replace(free=100 * 2 ** 30)
    monkeypatch.setattr(photo.shutil, "disk_usage", lambda _: space)
    assert why in Card().put("/orders/submit", order)["refused"]
    assert not photo.read_orders(disk)


def test_a_clip_order_takes_the_settings_of_its_kind_of_angle(disk):
    still = photo.check_order({"angle": "bands", "bake": "table", "animation": {"frames": 9}}, disk)["animation"]
    assert still == {"frames": 9, "fps": 12., "video_width": 1920, "kind": "avi", "history": 1000, "bursts_per_frame": 2}
    round_ = photo.check_order({"angle": "orbit", "bake": "table", "animation": {"kind": "gif"}}, disk)["animation"]
    assert "history" not in round_ and round_["chunks_per_frame"] == 2


def test_the_feed_is_started_changed_and_stopped_over_the_card(disk, monkeypatch):
    started = []

    class Running:
        code = None

        def poll(self):
            return self.code

    monkeypatch.setattr(photo, "start_worker", lambda *what: started.append(what) or Running())
    card, wanted = Card(), disk / "feed/wanted.json"
    assert card.get("/feed") == {"state": "off"}
    assert "history" in card.put("/feed/set", {"angle": "bands", "bake": "table", "history": 0})["refused"]
    assert not wanted.exists() and not started
    assert card.put("/feed/set", {"angle": "bands", "bake": "table", "video_width": 480}) == {"feed": "wanted"}
    assert started == [(str(disk), "feed", photo.os.getpid())]
    settings = json.loads(wanted.read_text())
    assert (settings["width"], settings["video_width"], settings["exposure"]) == (960, 480, "held")
    assert card.get("/feed") == {"state": "starting"}
    photo._feed.code = 1                    # it broke: it is not started again until it is sent new settings
    card.turn()
    card.turn()
    assert len(started) == 1
    time.sleep(.02)
    card.put("/feed/set", {"angle": "bands", "bake": "table"})
    assert len(started) == 2
    assert card.put("/feed/set", {"stop": True}) == {"feed": "stopping"}
    assert not wanted.exists()


def test_a_feed_knows_when_its_server_has_ended():
    import subprocess
    server = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    ended = photo._ended(server.pid)
    if photo.os.name == "nt":
        assert not ended()
    server.communicate(b"\n")
    assert ended()


def test_the_worker_takes_orders_in_turn_and_tells_what_became_of_each(disk, monkeypatch):
    for angle in ("bands", "spectrum", "bench"):
        photo.submit(disk, {"angle": angle, "bake": "table"})
    photo.cancel(disk, 2)

    def take(_disk, number, order, report):
        report("tracing", 5, 10)
        assert photo.read_orders(disk)[number]["of"] == 10
        if order["angle"] == "bench":
            raise ValueError("no light")
        return "table.lightbake/pictures/bands.png"

    monkeypatch.setattr(photo, "take", take)
    photo.work(disk)
    done = photo.read_orders(disk)
    assert [done[n]["state"] for n in (1, 2, 3)] == ["done", "cancelled", "failed"]
    assert done[1]["picture"].endswith("bands.png") and done[3]["why"] == "ValueError: no light"
    assert not list((disk / "orders").glob("*.cancel"))


def test_every_angle_has_a_camera_of_its_own_shape():
    for name, angle in photo.ANGLES.items():
        if angle["camera"] == "wave":
            continue
        order = {"angle": name, "width": angle["width"], "turn": 0.}
        view = photo.camera(order)
        assert view.width == angle["width"] and view.height > 0
        assert (angle["brightness"] == {}) == angle.get("table", False)
        assert set(angle["brightness"]) <= {photo.LAMP, photo.GREEN, photo.RED, photo.CYAN}


def test_the_chip_is_a_python_row_and_a_turn_is_short(disk):
    card = Card()
    assert card_board()["name"] == photo.IDENTITY
    assert card.chip["bus"] == ("disk",) and pcb.PYTHON_PORT["bool"]
    card.turn()
    began = time.perf_counter()
    for _ in range(20):
        card.turn()
    assert (time.perf_counter() - began) / 20 < .05


def test_the_server_stands_in_the_optics_rack():
    import dark_studio_bench
    nodes = dark_studio_bench.dark_studio_optics_rack().document["nodes"]
    assert any(photo.IDENTITY in node["identity"] and "pcb_machine" in node for node in nodes)


def test_a_table_is_made_over_the_card_by_the_worker_and_its_bake_takes_only_its_own_angles(disk, monkeypatch):
    monkeypatch.setattr(photo, "start_worker", lambda where: type("Running", (), {"poll": lambda self: None})())
    card = Card()
    assert "names its table" in card.put("/orders/submit", {"table_order": {"table": "../x"}})["refused"]
    wanted = {"angle": "table-above", "bake": "gratings", "table": "gratings", "rays": 64}
    assert "no table" in card.put("/orders/submit", wanted)["refused"]
    for order in ({"new": True}, {"do": "place", "item": "bench-supply", "id": "supply", "hole": [-20, 0]},
                  {"do": "place", "item": "bench-supply", "id": "supply", "hole": [20, 0]}):
        card.put("/orders/submit", {"table_order": {"table": "gratings", **order}})
    photo.work(disk)
    rows = card.get("/orders")["orders"]
    assert [row["state"] for row in rows] == ["done", "done", "failed"]
    assert json.loads((disk / "tables/gratings.json").read_text())["parts"][0]["id"] == "supply"
    assert card.put("/orders/submit", wanted) == {"order": 4}
    assert "already ordered" in card.put("/orders/submit", wanted)["refused"]
    assert "saved table" in card.put("/orders/submit", {"angle": "bands", "bake": "gratings"})["refused"]
    assert "not a saved table" in card.put("/orders/submit", {"angle": "table-above", "bake": "table"})["refused"]
