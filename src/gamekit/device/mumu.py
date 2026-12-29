"""An instance of MuMu Player Pro, open only while a bot needs it."""
import re
import subprocess
import time

from .adb import Device
from .host import busy, out


class MuMu:
    def __init__(self, app, instance):
        self.app, self.instance = app, instance

    def tool(self, command, timeout=60):
        return out(f"{self.app}/Contents/MacOS/mumutool", command, str(self.instance), timeout=timeout)

    def serial(self):
        """MuMu picks another port when the usual one is still taken after a restart, so ask."""
        m = re.search(r'"adb_port"\s*:\s*(\d+)', self.tool("info"))
        return f"127.0.0.1:{m[1] if m else 26624 + 32 * self.instance}"

    def state(self):
        m = re.search(r'"state"\s*:\s*"(\w+)"', self.tool("info"))
        return m and m[1]

    def pid(self):
        """The process whose window shows this instance."""
        m = re.search(r'"pid"\s*:\s*(\d+)', self.tool("info"))
        return int(m[1]) if m else None

    def start(self):
        """Boot the instance; True if this call started it (then stop it afterwards)."""
        if self.state() == "running":
            return False
        if self.state() is None:  # MuMu itself is closed: mumutool answers "invalidPort"
            subprocess.run(["open", "-g", self.app], check=True)
            for _ in range(20):
                time.sleep(2)
                if self.state():
                    break
        self.tool("open", timeout=180)
        for _ in range(40):
            time.sleep(3)
            try:
                if Device("", self.serial()).shell("getprop sys.boot_completed").strip() == "1":
                    time.sleep(5)
                    return True
            except (RuntimeError, subprocess.TimeoutExpired):
                pass
        raise RuntimeError("the emulator did not start")

    def stop(self):
        """Close our instance, and MuMu itself when no other instance is open."""
        self.tool("close", timeout=120)
        time.sleep(5)
        if not busy() and not out("pgrep", "-f", "MuMu Android Device --index"):
            subprocess.run(["osascript", "-e", 'on run argv', "-e", 'tell application (item 1 of argv) to quit', "-e", "end run", self.app],
                           capture_output=True, timeout=60)
