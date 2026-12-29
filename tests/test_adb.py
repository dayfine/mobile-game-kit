"""Screenshots and input in the same pixels, with a pretend adb."""
import struct
import subprocess

import numpy as np
import pytest

from gamekit.device import adb
from gamekit.device.adb import AdbError, Device
from gamekit.play.live import Hand


@pytest.fixture
def phone(monkeypatch):
    """A 720x1360 screen; asked lists the shell commands, fail makes the next that many calls hang."""
    class Phone:
        asked, fail, size = [], 0, (720, 1360)

    p = Phone()
    p.asked = []

    def run(cmd, timeout=None, **k):
        args = cmd[cmd.index("ABC") + 1:]
        if p.fail:
            p.fail -= 1
            raise subprocess.TimeoutExpired(cmd, timeout)
        w, h = p.size
        if args[-1] == "screencap":
            pixels = np.zeros((h, w, 4), np.uint8)
            pixels[100:] = (10, 20, 30, 255)
            out = struct.pack("<IIII", w, h, 1, 0) + pixels.tobytes()
        elif args[-1] == "wm size":
            out = f"Physical size: 1x1\nOverride size: {w}x{h}\n".encode()
        else:
            p.asked.append(" ".join(args[1:]))
            out = b""
        return subprocess.CompletedProcess(cmd, 0, out, b"")
    monkeypatch.setattr(adb.subprocess, "run", run)
    monkeypatch.setattr(adb.time, "sleep", lambda s: None)
    return p


def test_input(phone):
    d = Device("game", "ABC")
    d.tap(10.4, 20), d.swipe(1, 2, 3, 4, 300), d.back()
    assert phone.asked == ["input swipe 10 20 10 20 120", "input swipe 1 2 3 4 300", "input keyevent 4"]
    phone.asked.clear()
    Device("game", "ABC", tap_ms=0).tap(10, 20)
    assert phone.asked == ["input tap 10 20"]


def test_jitter(phone):
    d = Device("game", "ABC", tap_ms=0, jitter=5)
    for _ in range(30):
        d.tap(100, 100)
    spots = {tuple(map(int, a.split()[2:])) for a in phone.asked}
    assert len(spots) > 5 and all(95 <= v <= 105 for s in spots for v in s)
    phone.asked.clear()
    d.tap(100, 100, exact=True)
    assert phone.asked == ["input tap 100 100"]


def test_smaller_screen_with_a_camera_band(phone):
    d = Device("game", "ABC", tap_ms=0, top=80)
    assert d.size() == (720, 1280) and d.screenshot().shape == (1280, 720, 3)
    d.fit(1440, 2560)
    frame = d.screenshot()
    assert d.size() == (1440, 2560) and frame.shape == (2560, 1440, 3)
    assert frame[20].max() == 0 and tuple(frame[60, 0]) == (30, 20, 10)      # the band is gone, colours are BGR
    d.tap(1440, 2560)
    assert phone.asked == ["input tap 720 1360"]
    d.fit(1440, 2560)                                                        # again: no change
    assert d.scale == 2
    d.fit(1000, 1000)                                                        # another shape: as it is
    assert d.scale == 1


def test_finger_uses_the_same_pixels():
    sent = []

    class Shell:
        class stdin:
            write, flush = sent.append, lambda: None
    d = Device("game", "ABC", top=80)
    d.scale, d.open_shell = 2.0, Shell
    Hand(d).down(100, 200)
    assert sent == [b"input motionevent DOWN 50 180\n"]


def test_a_screenshot_that_hangs_is_taken_again(phone):
    d = Device("game", "ABC")
    phone.fail = 2
    assert d.screenshot().shape == (1360, 720, 3)
    phone.fail = 3
    with pytest.raises(AdbError, match="no answer"):
        d.screenshot()


def test_screencap_cut_short():
    for raw in (b"", struct.pack("<III", 10, 10, 1) + b"x"):
        with pytest.raises(AdbError, match="unexpected"):
            adb.decode(raw)


def test_front(phone, monkeypatch):
    d = Device("com.game", "ABC")
    monkeypatch.setattr(d, "foreground", lambda: "ActivityRecord{1 u0 com.game/.Main t5}")
    assert d.in_front()
    d.package = "com.gam"
    assert not d.in_front()
