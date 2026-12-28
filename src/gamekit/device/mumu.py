"""Starting and stopping the emulator, so it is only open while a bot needs it."""
import re
import subprocess
import time

from .adb import INDEX, MUMU, Device
from .host import busy, out


def state():
    m = re.search(r'"state"\s*:\s*"(\w+)"', out(MUMU, "info", INDEX))
    return m and m[1]


def start_emulator():
    """Boot the instance; True if this call started it (then stop it afterwards)."""
    if state() == "running":
        return False
    if state() is None:  # MuMu itself is closed: mumutool answers "invalidPort"
        subprocess.run(["open", "-g", "-a", "MuMuPlayer Pro"], check=True)
        for _ in range(20):
            time.sleep(2)
            if state():
                break
    out(MUMU, "open", INDEX, timeout=180)
    for _ in range(40):
        time.sleep(3)
        try:
            if Device("any")._adb("shell", "getprop", "sys.boot_completed").strip() == b"1":
                time.sleep(5)
                return True
        except (RuntimeError, subprocess.TimeoutExpired):
            pass
    raise RuntimeError("the emulator did not start")


def stop_emulator():
    """Close our instance, and MuMu itself when no other instance is open."""
    out(MUMU, "close", INDEX, timeout=120)
    time.sleep(5)
    if not busy() and not out("pgrep", "-f", "MuMu Android Device --index"):
        subprocess.run(["osascript", "-e", 'tell application "MuMuPlayer Pro" to quit'], capture_output=True, timeout=60)
