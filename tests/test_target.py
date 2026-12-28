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

    def shell(self, command):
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

    def tool(command, timeout=60):
        did.append(command)
        if command == "open":
            state[0] = "running"
        return f'{{"state": "{state[0]}", "adb_port": 5000}}'
    monkeypatch.setattr(m, "tool", tool)
    assert m.serial() == "127.0.0.1:5000"
    assert m.start() is True and "open" in did
    assert m.start() is False and did.count("open") == 1
    monkeypatch.setattr(m, "tool", lambda *a, **k: "invalidPort")
    assert m.serial() == "127.0.0.1:26752"


@pytest.mark.parametrize("config, kind", [('serial = "ABC"', "Phone ABC"), ("mumu_instance = 2", "MuMu")])
def test_settings_choose_the_target(tmp_path, config, kind):
    f = tmp_path / "config.toml"
    f.write_text(config)
    code = "from gamekit.device.target import TARGET as t; print(type(t).__name__, t.serial() if 'Phone' in str(type(t)) else '')"
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "GAMEKIT_CONFIG": str(f)})
    assert p.stdout.strip() == kind, p.stderr
