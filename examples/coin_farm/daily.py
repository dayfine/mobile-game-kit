"""Run the chores that are due: python daily.py [--list] [--all] [--only TASK...]"""
from bot import Bot
from tasks import TASKS

from gamekit.device import host
from gamekit.run import tasks

if __name__ == "__main__":
    lock = host.take_lock()  # one game at a time on this emulator
    if not lock:
        raise SystemExit("another bot is using the emulator")
    tasks.main(Bot, TASKS, offset=0)  # the game's day starts at 00:00 UTC
