"""The unattended run every game shares: wait for a good moment, get the device ready, play, always close again.

A game's own script makes one Routine and calls main(play); launchd or cron starts that script.
"""
import argparse
import os
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

from ..device import host, target
from ..device.guard import TakenOver
from ..report import discord, result
from ..report.card import GREY, pictures, run_card
from ..report.digest import digest


class Routine:
    def __init__(self, here, package, name=None, color=GREY, pulls=None, picture=None):
        """For the game's Discord cards: its name and color, what a pull costs (pulls, see run_card) and where the
        picture of a character is (picture, see pictures)."""
        self.here, self.package, self.name = Path(here), package, name or Path(here).name
        self.color, self.pulls, self.picture = color, pulls, picture

    def log(self, text):
        line = f"{datetime.now():%m-%d %H:%M} {text}"
        print(line, flush=True)
        with open(self.here / "routine.log", "a") as f:
            f.write(line + "\n")

    def step(self, name, cmd, last=False, timeout=1500):
        """Run one of the game's scripts and log what it printed (last: only its last line).

        False: it stopped itself for safety. None: it ran out of time, so the game is on an unknown page."""
        target.GUARD()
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
        target.GUARD()  # a script that someone interrupted has ended; the run must not go on, nor close the game
        if late.is_set():
            self.log(f"{name}: timed out")
            result.record(self.here, name, "failed", "timed out", timeout)
            return None
        return not any(l.startswith("STOP") for l in lines)

    def close_game(self, started):
        """Close the game, and the device too if this run started it; leave both to a person who took over."""
        try:
            target.GUARD()
            target.device(self.package).stop()
        except TakenOver as e:
            return self.log(f"left open: {e}")
        except Exception as e:
            self.log(f"could not close the game ({type(e).__name__}: {e})")
        if started:
            target.TARGET.stop()

    def report(self, run):
        """Log the run's digest and post it to Discord when that is set up."""
        rows = result.load(self.here, run)
        text = digest(self.name, rows) or f"**{self.name}**\nNeeds a look: the run did nothing, see routine.log"
        for l in text.split("\n")[1:]:
            self.log(f"digest: {l}")
        try:
            shown = pictures(rows, self.picture) if self.picture else []
        except Exception as e:  # a card without pictures is better than none
            self.log(f"no pictures ({type(e).__name__}: {e})")
            shown = []
        self.log(f"discord: {discord.send(run_card(self.name, rows, self.color, self.pulls), pictures=shown)}")

    def main(self, play):
        """play(args) does the game's part, with the device ready and the shared lock held."""
        ap = argparse.ArgumentParser()
        ap.add_argument("--now", action="store_true", help="do not wait for a good moment")
        ap.add_argument("--all", action="store_true", help="every task, also those already done today")
        a = ap.parse_args()
        why = (host.held() and "the device is on hold") if a.now else host.wait_for_good_moment(say=self.log)
        if why:
            return self.log(f"skipped: {why}")
        lock = host.take_lock()
        if not lock:
            return self.log("skipped: another game's run is active")
        started, run = False, f"{datetime.now():%Y%m%d-%H%M%S}"
        os.environ[result.RUN] = run  # every step's tasks are recorded under it
        try:
            started = target.TARGET.start()
            target.GUARD.start()
            play(a)
        except TakenOver as e:
            self.log(f"stopped: {e}")
            if not any(r["state"] == "yielded" for r in result.load(self.here, run)):  # between two tasks
                result.record(self.here, "between tasks", "yielded", str(e))
        except Exception as e:
            self.log(f"stopped: device or game not reachable ({type(e).__name__}: {e})")
        finally:
            self.close_game(started)
            self.report(run)
