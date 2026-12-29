"""Hands off when a person takes over: whose window the input went to, the hold switch, and what a run then does."""
import sys
import time

import pytest

from gamekit.device import adb, guard, host
from gamekit.device.guard import Guard, TakenOver, is_touch
from gamekit.report import result
from gamekit.report.digest import digest
from gamekit.run import routine, tasks
from gamekit.run.routine import Routine

EMULATOR, OTHER = 7, 8


def window(pid, x, y, w, h, layer=0):
    return {"kCGWindowOwnerPID": pid, "kCGWindowLayer": layer, "kCGWindowBounds": {"X": x, "Y": y, "Width": w, "Height": h}}


@pytest.fixture(autouse=True)
def hold_file(tmp_path, monkeypatch):
    monkeypatch.setattr(host, "HOLD", tmp_path / "device.hold")


def test_is_touch():
    behind = [window(9, 0, 0, 2000, 2000, layer=25), window(OTHER, 0, 0, 100, 100), window(EMULATOR, 50, 50, 500, 500)]
    assert is_touch(True, False, behind, (300, 300), EMULATOR)
    assert not is_touch(True, False, behind, (80, 80), EMULATOR)      # a window in front of the game got it
    assert not is_touch(True, False, behind, (900, 900), EMULATOR)    # beside it
    assert not is_touch(False, True, behind, (300, 300), EMULATOR)    # typed into the other window
    assert is_touch(False, True, behind[2:], (300, 300), EMULATOR)


class Emulator:
    process = EMULATOR

    def pid(self):
        return self.process


@pytest.fixture
def watching(monkeypatch):
    """A guard whose watch only waits."""
    monkeypatch.setattr(Guard, "_watch", lambda self, ready: (ready.set(), time.sleep(60)))
    return Guard(Emulator())


def test_guard(watching, monkeypatch):
    watching()
    watching.touched = True
    with pytest.raises(TakenOver, match="someone is using"):
        watching()


def test_another_emulator(watching, monkeypatch):
    watching()
    monkeypatch.setattr(guard, "PID_CHECK", -1)
    watching.target.process = None       # no answer is not a new emulator
    watching()
    watching.target.process = 99
    with pytest.raises(TakenOver, match="restarted"):
        watching()


def test_unknown_window_or_dead_watch_is_an_error(monkeypatch):
    g = Guard(Emulator())
    g.target.process = None
    with pytest.raises(RuntimeError, match="which window"):
        g()
    monkeypatch.setattr(Guard, "_watch", lambda self, ready: ready.set())
    g.target.process = EMULATOR
    with pytest.raises(RuntimeError, match="ended"):
        g.start()
        g.thread.join()
        g()


def test_hold_also_stops_a_phone():
    g = Guard(object())                  # a phone: no window to watch
    g()
    host.hold()
    assert host.not_now(idle=0) == "the device is on hold"
    with pytest.raises(TakenOver, match="hold"):
        g()
    host.release()
    g()


def test_device_asks_before_acting_only(monkeypatch):
    asked = []
    monkeypatch.setattr(adb.subprocess, "run", lambda *a, **k: type("P", (), dict(returncode=0, stdout=b"", stderr=b"")))
    d = adb.Device("game", "ABC", lambda: asked.append(1))
    d.foreground(), d.shell("getprop x")
    assert not asked
    d.tap(1, 2), d.swipe(1, 2, 3, 4), d.shell("input keyevent 4"), d.launch(), d.stop()
    assert len(asked) == 5


def test_real_counts_can_be_read():
    """The macOS calls work here and an unwatched process is never touched."""
    g = Guard(Emulator())
    g.pid = g.target.process = 2 ** 30
    g()
    time.sleep(0.3)
    g()
    assert g.thread.is_alive()


def test_tasks_stop_at_once(tmp_path, monkeypatch):
    ran = []

    class Bot:
        HERE, log_dir = tmp_path, tmp_path
        def home(self): return True
        def holdings(self): return {"gems": 5}
        def record(self, task, before=None): return {"gems": 5}

    def taken(b):
        try:
            raise TakenOver("someone is using the game")
        except Exception:                # a game's own broad except does not swallow it
            return "claimed"
    todo = {n: dict(run=f, hours=None, daily=True) for n, f in (("mail", taken), ("shop", ran.append))}
    monkeypatch.setenv(result.RUN, "r")
    with pytest.raises(SystemExit, match="STOP: someone is using"):
        tasks.main(Bot, todo, 0, ["--all"])
    rows = result.load(tmp_path, "r")
    assert not ran and [(r["task"], r["state"]) for r in rows] == [("mail", "yielded")]
    assert "Stopped early: someone is using the game (mail)" in digest("Game", rows) and "0 of 0 tasks" in digest("Game", rows)


def test_run_leaves_the_game_open(tmp_path, monkeypatch):
    did, sent = [], []

    class Target:
        def start(self): return True
        def stop(self): did.append("device")

    class Watch:
        taken = False
        def start(self): pass
        def __call__(self):
            if self.taken:
                raise TakenOver("someone is using the game")
    watch = Watch()
    monkeypatch.setattr(sys, "argv", ["run", "--now"])
    monkeypatch.setattr(routine.host, "take_lock", lambda: True)
    monkeypatch.setattr(routine.target, "TARGET", Target())
    monkeypatch.setattr(routine.target, "GUARD", watch)
    monkeypatch.setattr(routine.target, "device", lambda package: did.append("game"))
    monkeypatch.setattr(routine.discord, "send", lambda card, pictures: sent.append(card))
    monkeypatch.setenv(result.RUN, "x")
    r = Routine(tmp_path, "x")

    def play(a):
        r.step("one", ["-c", "print('one')"])
        watch.taken = True
        r.step("two", ["-c", "print('two')"])
        did.append("went on")
    r.main(play)
    log = (tmp_path / "routine.log").read_text()
    assert not did and len(sent) == 1 and "one: one" in log and "two: two" not in log and "left open: someone is using the game" in log
    sent.clear()
    host.hold()
    r.main(play)                         # not even started
    assert not sent and "skipped: the device is on hold" in (tmp_path / "routine.log").read_text()
