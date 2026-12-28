from machine_object_export import discover, source_modules


def test_discovery_follows_source_factories_and_authored_calls(tmp_path):
    (tmp_path / "maker.py").write_text(
        "from machines import Machine as Body\n"
        "def _body(name):\n    return Body(name, name, 'passive', 'mechanical')\n"
        "def fixture(name):\n    built = _body(name)\n    return built\n"
        "def other():\n    return _body('other')\n"
        "def local():\n    from machines import Machine as LocalBody\n"
        "    return LocalBody('local', 'Local', 'passive', 'mechanical')\n"
        "def assembly():\n    reference = fixture('built in place')\n    return None\n"
        "OBJECTS = {'unused': lambda: fixture('registry only')}\n"
        "def lookup(name) -> Body:\n    return OBJECTS[name]()\n"
        "def caller():\n    return lookup('unused')\n",
        encoding="utf-8",
    )
    (tmp_path / "studio_parts.py").write_text(
        "from machines import Machine\ndef registered():\n    return Machine('seed', 'Seed', 'passive', 'mechanical')\n",
        encoding="utf-8",
    )
    failures = []
    candidates, invocations = discover(source_modules([tmp_path], failures))
    assert not failures
    assert set(candidates) == {"maker.fixture", "maker.other", "maker.local"}
    assert invocations["maker.fixture"] == {'[["built in place"],{}]'}
    assert invocations["maker.other"] == {'[[],{}]'}
