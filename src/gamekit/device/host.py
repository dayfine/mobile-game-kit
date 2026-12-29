"""Sharing the Mac: when a bot may run, one game at a time, and hands off while a person holds the device.

The games are apps on one device, so they share its screen and only one can run at a time.
"""
import fcntl
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from ..settings import SETTINGS

NAME = re.sub(r"[^\w.-]", "_", SETTINGS.serial) or f"mumu-{SETTINGS.mumu_instance}"
LOCK = Path.home() / ".cache/gamekit" / f"{NAME}.lock"
HOLD = LOCK.with_suffix(".hold")  # while this file is there, no bot touches the device
HELD = "GAMEKIT_LOCK_HELD"  # set for the scripts of a run whose parent process holds the lock


def out(*cmd, timeout=60):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout


def idle_seconds():
    m = re.search(r'"HIDIdleTime" = (\d+)', out("ioreg", "-c", "IOHIDSystem", "-r", "-d", "1"))
    return int(m[1]) / 1e9 if m else 0


def memory_free():
    m = re.search(r"free percentage: (\d+)%", out("memory_pressure", "-Q"))
    return int(m[1]) if m else 100


def busy():
    """The other program (settings: [busy]) that is running now, by its pid file; None when there is none."""
    for name, pid_file in SETTINGS.busy.items():
        try:
            os.kill(int(Path(pid_file).expanduser().read_text()), 0)
            return name
        except (OSError, ValueError):
            pass
    return None


def held():
    return HOLD.exists()


def hold():
    """Keep bots off the device until release(). A running one stops at its next tap and leaves the game open."""
    HOLD.parent.mkdir(parents=True, exist_ok=True)
    HOLD.write_text(time.strftime("%Y-%m-%d %H:%M:%S\n"))


def release():
    HOLD.unlink(missing_ok=True)


def not_now(idle=SETTINGS.idle):
    """Why this is a bad moment to run, or None."""
    if held():
        return "the device is on hold"
    if idle_seconds() < idle:
        return "the Mac is in use"
    other = busy()
    if other:
        return f"{other} is running"
    load = os.getloadavg()[1] / os.cpu_count()
    if load > SETTINGS.load_per_core:
        return f"the Mac is busy (load {load:.2f} per core)"
    free = memory_free()
    if free < SETTINGS.memory_free:
        return f"memory is short ({free}% free)"
    return None


def wait_for_good_moment(patience=SETTINGS.patience, say=lambda text: None):
    """Wait until nothing stands in the way; returns the reason when it never got better. say() hears why it waits."""
    end, told = time.time() + patience, None
    while True:
        why = not_now()
        if not why or time.time() > end:
            return why
        kind = why.split(" (")[0]                 # the numbers in brackets change every minute
        if kind != told:
            say(f"waiting: {why}")
            told = kind
        time.sleep(60)


def take_lock():
    """The device for this process until it ends, or None when another game's bot has it. Keep the result."""
    if os.environ.get(HELD):
        return True
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    f = open(LOCK, "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return None
    return f


if __name__ == "__main__":  # python -m gamekit.device.host [hold | release]; then: may a bot run now?
    if sys.argv[1:] not in ([], ["hold"], ["release"]):
        sys.exit("usage: python -m gamekit.device.host [hold | release]")
    if sys.argv[1:]:
        {"hold": hold, "release": release}[sys.argv[1]]()
    print(not_now() or "ok to run")
