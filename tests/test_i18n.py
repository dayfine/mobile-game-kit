import json

import pytest

from gamekit.web import i18n


@pytest.fixture
def tr(tmp_path):
    i18n.load.cache_clear()
    for name, words in (("kit", {"daily": "每天", "{limit} x{n}": "{limit} ×{n}", "{n} {item}": "{item} ×{n}", "seed": "種子"}),
                        ("game", {"seed": "玉米種子", "Burst {x}": "爆發 {x}"})):
        (tmp_path / name).mkdir()
        (tmp_path / name / "zh-TW.json").write_text(json.dumps(words), encoding="utf-8")
    return lambda text, lang="zh-TW": i18n.tr(text, lang, tmp_path / "kit", tmp_path / "game")


def test_placeholders_are_translated_in_turn(tr):
    assert tr("daily x10") == "每天 ×10"
    assert tr("1,200 seed") == "玉米種子 ×1,200"  # the game's own word wins


def test_a_text_that_is_itself_a_template_keeps_its_placeholder(tr):
    assert tr("Burst {x}") == "爆發 {x}"


def test_unknown_text_and_languages_change_nothing(tr):
    assert tr("no such text") == "no such text"
    assert tr("daily", "en") == tr("daily", "../../etc") == "daily"
    assert tr(None) is None and tr(5) == 5


def test_fields_translates_only_the_named_ones(tmp_path):
    (tmp_path / "zh-TW.json").write_text('{"daily": "每天"}', encoding="utf-8")
    i18n.load.cache_clear()
    data = {"rows": [{"name": "daily", "limit": "daily", "why": ["daily", "x"]}]}
    assert i18n.tr_fields(data, {"limit", "why"}, "zh-TW", tmp_path) == {"rows": [{"name": "daily", "limit": "每天", "why": ["每天", "x"]}]}
