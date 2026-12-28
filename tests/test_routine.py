"""Task timing and the runner's log, without any game."""
import time
from datetime import datetime

from gamekit.run.routine import Routine
from gamekit.run.times import summary


def test_summary():
    rows = [dict(time="2026-12-27 21:00:00", task="gear", seconds="300"), dict(time="2026-12-26 21:00:00", task="gear", seconds="100"),
            dict(time="2026-12-27 21:05:00", task="mail", seconds="9"), dict(time="2026-12-01 21:00:00", task="mail", seconds="999")]
    out = summary(rows, now=datetime(2026, 12, 27, 22))
    assert out[0] == ("gear", 200, 2, 200, 300) and out[1] == ("mail", 4.5, 1, 9, 9), out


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
