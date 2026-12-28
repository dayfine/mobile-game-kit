"""The example game played from start to end on a pretend phone: guard, tasks, quarantine, premium stop and digest."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from gamekit.play import bot as base, scout
from gamekit.report.digest import digest
from gamekit.report.result import RUN, load
from gamekit.run import tasks
from gamekit.screen.ocr import Text

GAME = Path(__file__).parent.parent / "examples/coin_farm"


def module(name):
    spec = importlib.util.spec_from_file_location(f"coin_farm_{name}", GAME / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Phone:
    """Pages of words; tapping a word goes to the page it names."""
    def __init__(self):
        self.page, self.gems, self.coins, self.tapped = "home", 50, 10, []

    def words(self):
        back = {"Back": (80, 60, "home")}
        return {"home": {"My farm": (1200, 60, None), f"Gems {self.gems}": (1900, 60, None), f"Coins {self.coins}": (2300, 60, None),
                         "Mail": (300, 700, "mail"), "Field": (900, 700, "field"), "Shop": (1500, 700, "shop")},
                "mail": {**back, "Claim all": (1200, 1200, "got")},
                "got": {**back, "Coins +5": (1200, 700, None)},
                "field": {**back, "Harvest": (1200, 1200, "crop")},
                "crop": {**back, "New: Blue corn": (1200, 700, None)},
                "ask": {**back, "Spend 10 gems?": (1200, 500, None), "Cancel": (900, 900, "home"), "OK": (1500, 900, "home")}}[self.page]

    def screenshot(self):
        return np.zeros((1440, 2560, 3), np.uint8)

    def tap(self, x, y):
        for word, (a, b, to) in self.words().items():
            if to and abs(a - x) < 100 and abs(b - y) < 40:
                self.tapped.append(word)
                self.page = to
                self.coins += 5 * (word == "Claim all")
                return


@pytest.fixture
def farm(tmp_path, monkeypatch):
    phone = Phone()
    monkeypatch.setattr(base.ocr, "read", lambda *a, **k: [Text(w, x, y, 100, 40, 1) for w, (x, y, _) in phone.words().items()])
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    monkeypatch.setenv(RUN, "test")
    Farm = module("bot").Bot

    class Bot(Farm):
        HERE = tmp_path

        def __init__(self, looking=False):
            super().__init__(looking, phone)
    return phone, Bot, dict(module("tasks").TASKS), tmp_path


def test_day(farm, capsys):
    phone, Bot, chores, here = farm
    tasks.main(Bot, chores, 0, [])
    assert digest("Coin Farm", load(here, "test")).split("\n")[1:] == [
        "New characters: Blue corn (rare)", "2 of 2 tasks done in 0 min; gems 50, coins 10 → 15"]
    capsys.readouterr()
    tasks.main(Bot, chores, 0, [])
    assert "nothing" in capsys.readouterr().out


def test_guard(farm):
    phone, Bot, _, _ = farm
    b = Bot()
    b.see()
    with pytest.raises(base.Refused):
        b.tap_text("^Shop$")
    phone.page = "ask"
    b.see()
    with pytest.raises(base.Refused):
        b.tap_text("^OK$")
    assert phone.tapped == []


def test_looking_never_claims(farm, capsys):
    phone, Bot, _, here = farm
    scout.main(Bot(looking=True), ["mail=Mail", "claim=Mail;@Claim all"])
    assert phone.tapped.count("Mail") == 2 and "Claim all" not in phone.tapped
    assert (here / "catalog/map/mail.jpg").exists() and not (here / "catalog/map/claim.jpg").exists()


def test_refused_task_is_quarantined(farm, capsys):
    phone, Bot, chores, here = farm
    chores["shop"] = dict(run=lambda b: b.tap_text("^Shop$"), hours=None, daily=True)
    tasks.main(Bot, chores, 0, ["--only", "shop"])
    assert "QUARANTINED" in capsys.readouterr().out and load(here, "test")[0]["state"] == "refused"
    tasks.main(Bot, chores, 0, ["--list"])
    assert "shop" not in capsys.readouterr().out


def test_spending_premium_stops_the_run(farm):
    phone, Bot, chores, here = farm

    def leak(b):
        phone.gems -= 10
        return "done"
    with pytest.raises(SystemExit, match="STOP leak: gems went from 50 to 40"):
        tasks.main(Bot, {"leak": dict(run=leak, hours=None, daily=True), **chores}, 0, [])
    assert [r["task"] for r in load(here, "test")] == ["leak"]
