"""Task timing, the runner's log and an unattended run, without any game."""
import time
from datetime import datetime

import pytest

from gamekit.run import routine
from gamekit.run.routine import Routine
from gamekit.run.times import summary


def test_summary():
    rows = [dict(time="2026-12-27 21:00:00", task="gear", seconds="300"), dict(time="2026-12-26 21:00:00", task="gear", seconds="100"),
            dict(time="2026-12-27 21:05:00", task="mail", seconds="9"), dict(time="2026-12-01 21:00:00", task="mail", seconds="999")]
    out = summary(rows, now=datetime(2026, 12, 27, 22))
    assert out[0] == ("gear", 200, 2, 200, 300) and out[1] == ("mail", 4.5, 1, 9, 9), out


@pytest.fixture(autouse=True)
def nobody_here(monkeypatch):
    class Guard:
        def start(self): pass
        def __call__(self): pass
    monkeypatch.setattr(routine.target, "GUARD", Guard())


def test_step(tmp_path):
    r = Routine(tmp_path, "x")
    assert r.step("ok", ["-c", "print('a'); print('b')"]) is True
    assert r.step("stop", ["-c", "print('STOP gems')"]) is False
    assert r.step("last", ["-c", "print('one'); print('two')"], last=True) is True
    began = time.time()
    assert r.step("slow", ["-c", "import time; print('began'); time.sleep(30)"], timeout=2) is None
    assert time.time() - began < 6
    log = (tmp_path / "routine.log").read_text()
    for want in ("ok: a", "ok: b", "stop: STOP gems", "last: two", "slow: began", "slow: timed out"):
        assert want in log, (want, log)
    assert "last: one" not in log


def test_main_stops_only_what_it_started(tmp_path, monkeypatch):
    did = []

    class Target:
        def __init__(self, ours): self.ours = ours
        def start(self): return self.ours
        def stop(self): did.append("device")

    class Game:
        def stop(self): did.append("game")
    monkeypatch.setattr("sys.argv", ["run", "--now"])
    monkeypatch.setattr(routine.host, "take_lock", lambda: True)
    monkeypatch.setattr(routine.target, "device", lambda package: Game())
    monkeypatch.setattr(routine.discord, "send", lambda text, pictures: "not set up")
    monkeypatch.setenv(routine.result.RUN, "x")  # main() sets it; this puts it back afterwards
    for ours, want in ((True, ["game", "device"]), (False, ["game"])):
        did.clear()
        monkeypatch.setattr(routine.target, "TARGET", Target(ours))
        Routine(tmp_path, "x").main(lambda a: 1 / 0)  # also when playing fails
        assert did == want
