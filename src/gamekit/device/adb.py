"""adb access to a game on an Android device, whether that is a phone or an emulator: screenshots, input, foreground app."""
import random
import struct
import subprocess
import time

import cv2
import numpy as np

from ..settings import SETTINGS

ADB = SETTINGS.adb_path()
ACTS = ("input", "monkey", "am")  # shell commands that do something on the device; the rest only look


class AdbError(RuntimeError):
    """The device did not answer, or refused a command."""


def adb(*args, serial=None, timeout=20):
    """Output of an adb command as bytes."""
    try:
        p = subprocess.run([ADB, *(["-s", serial] if serial else []), *args], capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise AdbError(f"adb {' '.join(args)}: no answer in {timeout:.0f} s") from None
    if p.returncode:
        raise AdbError(f"adb {' '.join(args)}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout


def decode(raw):
    """What `screencap` sends, as a BGR array."""
    w, h = struct.unpack("<II", raw[:8]) if len(raw) > 8 else (0, 0)
    header = len(raw) - w * h * 4        # 12 bytes before Android 8, 16 after
    if not w or header not in (12, 16):
        raise AdbError(f"unexpected screencap: {len(raw)} bytes for {w}x{h}")
    return cv2.cvtColor(np.frombuffer(raw, np.uint8, offset=header).reshape(h, w, 4), cv2.COLOR_RGBA2BGR)


class Device:
    """One device with one game. Screenshots and input use the same pixels, also after fit() or with a top band cut off."""

    def __init__(self, package, serial, guard=lambda: None, *, tap_ms=120, jitter=0, pause=(0, 0), top=0):
        """guard: called before everything that acts on the device; raises when a person has taken over (see guard.py).
        tap_ms: how long a tap lasts; some buttons ignore an instant one (0).
        jitter: taps land up to this many pixels off, unless exact.
        pause: (least, most) seconds to wait after input.
        top: height of a band the game leaves empty for a phone's camera; it is cut off, so that y starts below it."""
        self.package, self.serial, self.guard = package, serial, guard
        self.tap_ms, self.jitter, self.pause, self.top = tap_ms, jitter, pause, top
        self.scale = 1.0                 # screenshot pixels per screen pixel, see fit()
        if ":" in serial:                # an address: an emulator, or a phone over the network
            subprocess.run([ADB, "connect", serial], capture_output=True, timeout=15)

    def _adb(self, *args, timeout=20):
        if args[0] == "shell" and args[1].startswith(ACTS):
            self.guard()
        return adb(*args, serial=self.serial, timeout=timeout)

    def shell(self, command, timeout=20):
        return self._adb("shell", command, timeout=timeout).decode(errors="replace")

    def open_shell(self):
        """A shell that stays open and takes commands on stdin, for input that must not wait for a new connection.
        It goes past the guard and takes screen pixels: call guard() and pixel() yourself."""
        return subprocess.Popen([ADB, "-s", self.serial, "shell"], stdin=subprocess.PIPE,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # --- looking
    def screenshot(self, tries=3):
        """Current frame as a BGR array. One takes about half a second and now and then never comes, so ask again soon."""
        while True:
            tries -= 1
            try:
                frame = decode(self._adb("exec-out", "screencap", timeout=5))[self.top:]
                break
            except AdbError:
                if tries <= 0:
                    raise
                time.sleep(0.5)
        return frame if self.scale == 1 else cv2.resize(frame, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_CUBIC)

    def size(self):
        """(width, height) of the screenshots."""
        w, h = self.shell("wm size").strip().splitlines()[-1].split(":")[-1].split("x")
        return round(int(w) * self.scale), round((int(h) - self.top) * self.scale)

    def fit(self, width, height):
        """Show a smaller screen of the same shape as width x height, so that positions and pictures taken there still fit."""
        self.scale = 1.0
        w, h = self.size()
        if w * height == h * width and w < width:
            self.scale = width / w

    def pixel(self, x, y):
        """Where a point of the screenshot is on the real screen."""
        return round(x / self.scale), round(y / self.scale) + self.top

    def density(self):
        return int(self.shell("wm density").strip().splitlines()[-1].split(":")[-1])

    def booted(self):
        try:
            return self.shell("getprop sys.boot_completed", timeout=10).strip() == "1"
        except AdbError:
            return False

    def foreground(self):
        """What is in front, as Android describes it; it contains the package name."""
        return self.shell("dumpsys activity activities | grep -m1 -E 'mResumedActivity|topResumedActivity'").strip()

    def in_front(self):
        return f"{self.package}/" in self.foreground()

    # --- acting
    def tap(self, x, y, exact=False):
        self.press(x, y, self.tap_ms, exact)

    def press(self, x, y, ms=1500, exact=False):
        """Hold a finger on a point."""
        if self.jitter and not exact:
            x, y = (v + random.randint(-self.jitter, self.jitter) for v in (x, y))
        self._input("swipe", (x, y), (x, y), ms) if ms else self._input("tap", (x, y))

    def swipe(self, x1, y1, x2, y2, ms=500):
        self._input("swipe", (x1, y1), (x2, y2), ms)

    def back(self):
        """Android's Back key."""
        self._input("keyevent", 4)

    def _input(self, kind, *args):
        words = [str(v) for a in args for v in (self.pixel(*a) if isinstance(a, tuple) else (int(a),))]
        ms = args[-1] if kind == "swipe" else 0
        self._adb("shell", "input", kind, *words, timeout=20 + ms / 1000)
        time.sleep(random.uniform(*self.pause))

    def launch(self):
        """Bring the game to the front (starts it if needed)."""
        self._adb("shell", "monkey", "-p", self.package, "-c", "android.intent.category.LAUNCHER", "1")

    def stop(self):
        """Close the game, so only one runs at a time."""
        self._adb("shell", "am", "force-stop", self.package)
