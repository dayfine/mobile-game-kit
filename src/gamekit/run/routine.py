"""The unattended run every game shares: wait for a good moment, start the emulator, play, always close again.

A game's own script makes one Routine and calls main(play); launchd or cron starts that script.
"""
import argparse
import os
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

from ..device import host, mumu
from ..device.adb import Device
from ..report import discord, result
from ..report.digest import digest


class Routine:
    def __init__(self, here, package, name=None):
        self.here, self.package, self.name = Path(here), package, name or Path(here).name

    def log(self, text):
        line = f"{datetime.now():%m-%d %H:%M} {text}"
        print(line, flush=True)
        with open(self.here / "routine.log", "a") as f:
            f.write(line + "\n")

    def step(self, name, cmd, last=False, timeout=1500):
        """Run one of the game's scripts and log what it printed (last: only its last line).

        False: it stopped itself for safety. None: it ran out of time, so the game is on an unknown page."""
        p = subprocess.Popen([sys.executable, *cmd], cwd=self.here, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env={**os.environ, host.HELD: "1", "PYTHONUNBUFFERED": "1"})
        late = threading.Event()
        timer = threading.Timer(timeout, lambda: (late.set(), p.kill()))
        timer.start()
        lines = []
        try:
            for l in p.stdout:  # logged as it happens, so the log's times are real and a timeout loses nothing
                if l.strip():
                    lines.append(l.strip())
                    if not last:
                        self.log(f"{name}: {l.strip()[:200]}")
            p.wait()
        finally:
            timer.cancel()
            self.lines = lines  # for a caller that needs more than the verdict
            if p.poll() is None:
                p.kill()
        if last and lines:
            self.log(f"{name}: {lines[-1][:200]}")
        if late.is_set():
            self.log(f"{name}: timed out")
            result.record(self.here, name, "failed", "timed out", timeout)
            return None
        return not any(l.startswith("STOP") for l in lines)

    def close_game(self, started):
        """Always close the game; close the emulator too unless it was already open."""
        try:
            Device(self.package).stop()
        except Exception as e:
            self.log(f"could not close the game ({type(e).__name__}: {e})")
        if started:
            mumu.stop_emulator()

    def report(self, run):
        """Log the run's digest and post it to Discord when that is set up."""
        text = digest(self.name, result.load(self.here, run)) or f"**{self.name}**\nNeeds a look: the run did nothing, see routine.log"
        for l in text.split("\n")[1:]:
            self.log(f"digest: {l}")
        self.log(f"discord: {discord.send(text)}")

    def main(self, play):
        """play(args) does the game's part, with the emulator open and the shared lock held."""
        ap = argparse.ArgumentParser()
        ap.add_argument("--now", action="store_true", help="do not wait for a good moment")
        ap.add_argument("--all", action="store_true", help="every task, also those already done today")
        a = ap.parse_args()
        why = None if a.now else host.wait_for_good_moment(say=self.log)
        if why:
            return self.log(f"skipped: {why}, for an hour")
        lock = host.take_lock()
        if not lock:
            return self.log("skipped: another game's run is active")
        started, run = False, f"{datetime.now():%Y%m%d-%H%M%S}"
        os.environ[result.RUN] = run  # every step's tasks are recorded under it
        try:
            started = mumu.start_emulator()
            play(a)
        except Exception as e:
            self.log(f"stopped: emulator or game not reachable ({type(e).__name__}: {e})")
        finally:
            self.close_game(started)
            self.report(run)
