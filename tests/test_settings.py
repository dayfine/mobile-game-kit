"""Device settings and the shared lock."""
import os

from gamekit.device import host
from gamekit.settings import Settings, load


def test_settings(tmp_path):
    f = tmp_path / "config.toml"
    f.write_text('mumu_instance = 4\n[busy]\nother = "x.pid"\n')
    assert load(f).mumu_instance == 4 and load(f).busy == {"other": "x.pid"}


def test_adb_path(tmp_path):
    assert Settings(mumu_app=str(tmp_path)).adb_path() == "adb"
    bundled = tmp_path / "Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb"
    bundled.parent.mkdir(parents=True)
    bundled.touch()
    assert Settings(mumu_app=str(tmp_path)).adb_path() == str(bundled)
    assert Settings(mumu_app=str(tmp_path), adb="/x/adb").adb_path() == "/x/adb"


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
