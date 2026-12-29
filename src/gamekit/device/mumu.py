"""An instance of MuMu Player Pro, open only while a bot needs it."""
import json
import subprocess
import time
from dataclasses import dataclass

from .adb import Device
from .host import busy, out


class MumuError(RuntimeError):
    """mumutool gave no useful answer; mostly MuMu itself is closed."""


@dataclass(frozen=True)
class Info:
    index: int
    name: str
    state: str                  # "running", "stopped" or something in between
    pid: int | None = None      # the process whose window shows it
    adb_port: int | None = None


def answer(text):
    """The "return" part of what mumutool prints."""
    try:
        data = json.loads(text)
    except ValueError:
        raise MumuError(f"mumutool: {text.strip()[:200] or 'no answer'}") from None
    if data.get("errcode"):
        raise MumuError(f"mumutool: error {data['errcode']} {data.get('message', '')}".strip())
    return data.get("return")


def infos(payload):
    """Info for each instance; asking for one gives it bare, asking for all gives a list."""
    rows = payload["results"] if "results" in (payload or {}) else [payload] if payload else []
    return [Info(int(r["index"]), r.get("name", ""), r.get("state", "unknown"), r.get("pid"), r.get("adb_port")) for r in rows]


class MuMu:
    def __init__(self, app, instance):
        self.app, self.instance = app, instance

    def tool(self, command, which=None, timeout=60):
        try:
            return out(f"{self.app}/Contents/MacOS/mumutool", command, str(self.instance if which is None else which), timeout=timeout)
        except subprocess.TimeoutExpired:
            raise MumuError(f"mumutool {command}: no answer in {timeout} s") from None

    def info(self):
        found = infos(answer(self.tool("info")))
        if not found:
            raise MumuError(f"there is no MuMu instance {self.instance}")
        return found[0]

    def all(self):
        """Info for every instance of this MuMu."""
        return infos(answer(self.tool("info", "all")))

    def serial(self):
        """MuMu picks another port when the usual one is still taken after a restart, so ask."""
        try:
            port = self.info().adb_port
        except MumuError:
            port = None
        return f"127.0.0.1:{port or 26624 + 32 * self.instance}"

    def state(self):
        """None when MuMu itself is closed."""
        try:
            return self.info().state
        except MumuError:
            return None

    def pid(self):
        """The process whose window shows this instance."""
        try:
            return self.info().pid
        except MumuError:
            return None

    def open_app(self):
        """Open MuMu itself, without which mumutool answers nothing. In the background, so it takes no one's keyboard."""
        subprocess.run(["open", "-g", self.app], check=True)
        for _ in range(45):
            time.sleep(2)
            if self.state():
                return
        raise RuntimeError("MuMu did not open")

    def start(self):
        """Boot the instance; True if this call started it (then stop it afterwards)."""
        if self.state() is None:
            self.open_app()
        if self.state() == "running":
            return False
        self._boot()
        return True

    def restart(self):
        """Close and boot an instance that hangs. Only for one a run started itself."""
        self.tool("close", timeout=120)
        for _ in range(30):
            if self.state() != "running":
                break
            time.sleep(2)
        self._boot()

    def _boot(self):
        self.tool("open", timeout=180)
        for _ in range(40):
            time.sleep(3)
            if self.state() == "running" and Device("", self.serial()).booted():
                time.sleep(5)
                return
        raise RuntimeError("the emulator did not start")

    def stop(self):
        """Close our instance, and MuMu itself when no other instance is open."""
        self.tool("close", timeout=120)
        time.sleep(5)
        if not busy() and not out("pgrep", "-f", "MuMu Android Device --index"):
            subprocess.run(["osascript", "-e", 'on run argv', "-e", 'tell application (item 1 of argv) to quit', "-e", "end run", self.app],
                           capture_output=True, timeout=60)
