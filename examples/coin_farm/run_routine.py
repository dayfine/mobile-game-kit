"""Unattended: wait for a good moment, get the device ready, do the chores, close everything, post the digest."""
import time
from pathlib import Path

from bot import PACKAGE

from gamekit.device import target
from gamekit.run.routine import Routine

routine = Routine(Path(__file__).parent, PACKAGE, "Coin Farm")


def play(args):
    target.device(PACKAGE).launch()
    time.sleep(30)  # a real game needs its own way through the title screen
    routine.step("daily", ["daily.py", *(["--all"] if args.all else [])])


if __name__ == "__main__":
    routine.main(play)
