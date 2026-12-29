from gamekit.web import wishes


def test_one_level_per_character(tmp_path):
    assert wishes.load(tmp_path) == {}
    wishes.put(tmp_path, "Blue corn", "want")
    wishes.put(tmp_path, "Blue corn", "must")
    assert wishes.load(tmp_path) == {"Blue corn": "must"}
    wishes.put(tmp_path, "Blue corn", "")
    assert wishes.load(tmp_path) == {} and not list(tmp_path.glob("*.tmp"))
