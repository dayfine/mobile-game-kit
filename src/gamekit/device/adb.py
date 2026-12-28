"""adb access to a game in a MuMu Player Pro instance: screenshots, taps, foreground app."""
import os
import re
import struct
import subprocess

import cv2
import numpy as np

from ..settings import SETTINGS

ADB = os.environ.get("ADB", f"{SETTINGS.mumu}/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb")
MUMU = f"{SETTINGS.mumu}/Contents/MacOS/mumutool"
INDEX = str(SETTINGS.instance)


def serial():
    """Where adb finds the instance. MuMu picks another port when the usual one is still taken after a restart."""
    if "SERIAL" in os.environ:
        return os.environ["SERIAL"]
    out = subprocess.run([MUMU, "info", INDEX], capture_output=True, text=True, timeout=60).stdout
    m = re.search(r'"adb_port"\s*:\s*(\d+)', out)
    return f"127.0.0.1:{m[1] if m else 26624 + 32 * SETTINGS.instance}"


class Device:
    def __init__(self, package, at=None):
        self.package, self.serial = package, at or serial()
        if ":" in self.serial:
            subprocess.run([ADB, "connect", self.serial], capture_output=True, timeout=15)

    def _adb(self, *args):
        r = subprocess.run([ADB, "-s", self.serial, *args], capture_output=True, timeout=20)
        if r.returncode:
            raise RuntimeError(f"adb {args}: {r.stderr.decode(errors='replace').strip()}")
        return r.stdout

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
        out = self._adb("shell", "dumpsys activity activities | grep -m1 -E 'mResumedActivity|topResumedActivity'")
        return out.decode(errors="replace").strip()

    def launch(self):
        """Bring the game to the front (starts it if needed)."""
        self._adb("shell", "monkey", "-p", self.package, "-c", "android.intent.category.LAUNCHER", "1")

    def stop(self):
        """Close the game, so only one runs at a time."""
        self._adb("shell", "am", "force-stop", self.package)
