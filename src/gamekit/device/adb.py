"""adb access to a game on an Android device, whether that is a phone or an emulator: screenshots, taps, foreground app."""
import struct
import subprocess

import cv2
import numpy as np

from ..settings import SETTINGS

ADB = SETTINGS.adb_path()
ACTS = ("input", "monkey", "am")  # shell commands that do something on the device; the rest only look


class Device:
    def __init__(self, package, serial, guard=lambda: None):
        """guard: called before everything that acts on the device; raises when a person has taken over (see guard.py)."""
        self.package, self.serial, self.guard = package, serial, guard
        if ":" in serial:  # an address: an emulator, or a phone over the network
            subprocess.run([ADB, "connect", serial], capture_output=True, timeout=15)

    def _adb(self, *args):
        if args[0] == "shell" and args[1].startswith(ACTS):
            self.guard()
        r = subprocess.run([ADB, "-s", self.serial, *args], capture_output=True, timeout=20)
        if r.returncode:
            raise RuntimeError(f"adb {args}: {r.stderr.decode(errors='replace').strip()}")
        return r.stdout

    def shell(self, command):
        return self._adb("shell", command).decode(errors="replace")

    def open_shell(self):
        """A shell that stays open and takes commands on stdin, for input that must not wait for a new connection."""
        return subprocess.Popen([ADB, "-s", self.serial, "shell"], stdin=subprocess.PIPE,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def screenshot(self):
        """Current frame as a BGR array."""
        raw = self._adb("exec-out", "screencap")
        w, h = struct.unpack("<II", raw[:8])
        header = len(raw) - w * h * 4
        if header not in (12, 16):
            raise RuntimeError(f"unexpected screencap: {len(raw)} bytes for {w}x{h}")
        rgba = np.frombuffer(raw, np.uint8, offset=header).reshape(h, w, 4)
        return cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGR)

    def tap(self, x, y):
        self.swipe(x, y, x, y, 120)  # some buttons ignore an instant "input tap"

    def swipe(self, x1, y1, x2, y2, ms=500):
        self._adb("shell", "input", "swipe", *(str(int(v)) for v in (x1, y1, x2, y2, ms)))

    def foreground(self):
        return self.shell("dumpsys activity activities | grep -m1 -E 'mResumedActivity|topResumedActivity'").strip()

    def launch(self):
        """Bring the game to the front (starts it if needed)."""
        self._adb("shell", "monkey", "-p", self.package, "-c", "android.intent.category.LAUNCHER", "1")

    def stop(self):
        """Close the game, so only one runs at a time."""
        self._adb("shell", "am", "force-stop", self.package)
