"""Settings and the shared lock."""
import os

import pytest

from gamekit.device import host
from gamekit.settings import Settings, load


def test_settings(tmp_path):
    f = tmp_path / "config.toml"
    assert load(f) == Settings()
    f.write_text('instance = 4\n[busy]\nother = "x.pid"\n')
    assert load(f).instance == 4 and load(f).busy == {"other": "x.pid"}
    f.write_text("instanse = 4\n")
    with pytest.raises(TypeError):
        load(f)


def test_busy(tmp_path, monkeypatch):
    pid = tmp_path / "pid"
    monkeypatch.setattr(host, "SETTINGS", Settings(busy={"other bot": str(pid)}))
    assert host.busy() is None
    pid.write_text(str(os.getpid()))
    assert host.busy() == "other bot"


def test_lock(tmp_path, monkeypatch):
    monkeypatch.delenv(host.HELD, raising=False)
    monkeypatch.setattr(host, "LOCK", tmp_path / "new" / "lock")
    first = host.take_lock()
    assert first and host.take_lock() is None
    first.close()
    assert host.take_lock()
