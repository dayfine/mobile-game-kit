"""Phone and emulator behind the same three methods, with a pretend adb and mumutool."""
import os
import subprocess
import sys

import pytest

from gamekit.device import adb, mumu
from gamekit.device.mumu import MuMu
from gamekit.device.phone import Phone


@pytest.fixture
def android(monkeypatch):
    """Answers shell commands: the first key found in the command decides."""
    answers, asked = {"boot_completed": "1\n", "dumpsys window": ""}, []

    def shell(self, command, timeout=20):
        asked.append((self.serial, command))
        return next((a for word, a in answers.items() if word in command), "")
    monkeypatch.setattr(adb.Device, "shell", shell)
    monkeypatch.setattr(adb.subprocess, "run", lambda *a, **k: None)
    monkeypatch.setattr(mumu.time, "sleep", lambda s: None)
    return answers, asked


def test_phone(android):
    answers, asked = android
    phone = Phone("ABC")
    assert phone.serial() == "ABC" and phone.start() is False
    assert ("ABC", "input keyevent KEYCODE_WAKEUP") in asked
    answers["dumpsys window"] = "mDreamingLockscreen=true"
    with pytest.raises(RuntimeError, match="locked"):
        phone.start()


def test_mumu(android, monkeypatch):
    m, state, did = MuMu("/App", 4), ["stopped"], []

    def tool(command, which=None, timeout=60):
        did.append(command)
        if command == "open":
            state[0] = "running"
        if state[0] == "closed":
            return "Error: invalidPort"
        return f'{{"errcode": 0, "return": {{"index": 4, "state": "{state[0]}", "adb_port": 5000, "pid": 77}}}}'
    monkeypatch.setattr(m, "tool", tool)
    assert m.serial() == "127.0.0.1:5000"
    assert m.start() is True and "open" in did
    assert m.start() is False and did.count("open") == 1 and m.pid() == 77
    state[0] = "closed"
    monkeypatch.setattr(mumu.subprocess, "run", lambda *a, **k: state.__setitem__(0, "stopped"))   # opening MuMu itself
    assert m.start() is True and did.count("open") == 2
    monkeypatch.setattr(m, "tool", lambda *a, **k: "invalidPort")
    assert m.serial() == "127.0.0.1:26752"


def test_restart(monkeypatch):
    m, did = MuMu("/App", 4), []
    states = iter(["running", "stopped", "starting", "running"])
    monkeypatch.setattr(m, "tool", lambda command, **k: did.append(command))
    monkeypatch.setattr(m, "state", lambda: next(states))
    monkeypatch.setattr(m, "serial", lambda: "127.0.0.1:1")
    monkeypatch.setattr(mumu.time, "sleep", lambda s: None)
    monkeypatch.setattr(mumu.subprocess, "run", lambda *a, **k: None)
    monkeypatch.setattr(mumu.Device, "booted", lambda self: True)
    m.restart()
    assert did == ["close", "open"] and not list(states)


def test_mumu_answers():
    rows = mumu.infos(mumu.answer("""{"errcode": 0, "message": "", "return": {"count": 2, "results": [
        {"index": 0, "name": "one", "state": "stopped", "bundle_path": "x"},
        {"adb_port": 26720, "index": 3, "name": "two", "pid": 20631, "state": "running", "state_detail": {"enableScreen": true}}]}}"""))
    assert [(r.index, r.state, r.pid, r.adb_port) for r in rows] == [(0, "stopped", None, None), (3, "running", 20631, 26720)]
    for bad in ('{"errcode": 3, "message": "no such device"}', "Error: invalidPort", ""):
        with pytest.raises(mumu.MumuError):
            mumu.answer(bad)


@pytest.mark.parametrize("config, kind", [('serial = "ABC"', "Phone ABC"), ("mumu_instance = 2", "MuMu")])
def test_settings_choose_the_target(tmp_path, config, kind):
    f = tmp_path / "config.toml"
    f.write_text(config)
    code = "from gamekit.device.target import TARGET as t; print(type(t).__name__, t.serial() if 'Phone' in str(type(t)) else '')"
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "GAMEKIT_CONFIG": str(f)})
    assert p.stdout.strip() == kind, p.stderr
