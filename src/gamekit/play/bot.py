"""What every game's bot does: see the screen, find text, tap safely, log holdings.

A game subclasses Bot and fills in its words. Every tap of a task goes through tap() or tap_text(), which refuse
anything that buys, pulls, recycles or spends premium currency.
"""
import csv
import re
import time
from pathlib import Path

import cv2

from ..screen import ocr

SCREEN = (0, 0, 2560, 2560)  # landscape or portrait


class Refused(RuntimeError):
    """A tap that must not happen; the task is quarantined until someone looks at it."""


class Spent(RuntimeError):
    """Premium currency went down; ends the whole session."""


class Bot:
    HERE: Path              # the game's folder
    NEVER: re.Pattern       # words on or beside a button that must not be tapped
    PREMIUM: re.Pattern     # a dialog saying it spends premium currency
    CANCEL: str             # the two buttons that make a page a dialog
    CONFIRM: str
    LOOK_ONLY = None        # more words refused while only looking (claim, start, confirm)
    NO_TAP = ()             # (x1, y1, x2, y2) areas never tapped: buttons without words, such as "+" by a currency
    PREMIUM_KEYS = ()       # keys of holdings() that may never go down
    LANGUAGES = None

    def __init__(self, device, looking=False):
        self.dev, self.looking = device, looking
        self.log_dir = self.HERE / "runs" / time.strftime("routine-%m%d-%H%M%S")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.frame, self.texts = None, []

    # --- seeing
    def see(self, name=None):
        self.frame = self.dev.screenshot()
        self.texts = ocr.read(self.frame, languages=self.LANGUAGES)
        if name:
            cv2.imwrite(str(self.log_dir / f"{time.strftime('%H%M%S')}-{name}.jpg"), cv2.resize(self.frame, None, fx=0.5, fy=0.5))
        return self.texts

    def find(self, pattern, box=SCREEN):
        a, b, c, d = box
        return next((t for t in self.texts if a <= t.x <= c and b <= t.y <= d and re.search(pattern, t.text)), None)

    def wait(self, pattern, seconds=8):
        end = time.time() + seconds
        while time.time() < end:
            self.see()
            if self.find(pattern):
                return True
            time.sleep(0.4)
        return False

    def settle(self, limit=2.8):
        """Wait until the screen stops changing (animated pages never do: give up after limit seconds)."""
        end, last = time.time() + limit, None
        time.sleep(0.7)
        while time.time() < end:
            now = cv2.resize(self.dev.screenshot(), (160, 90)).astype(int)
            if last is not None and abs(now - last).mean() < 1.0:
                break
            last = now
        self.see()

    # --- acting
    def check(self, x, y):
        """Raise Refused if a tap here could buy, pull, recycle or spend premium currency."""
        # This reads the page as last seen, so call see() after anything that changes it.
        dialog = self.find(self.CANCEL) and self.find(self.CONFIRM)
        if dialog and self.PREMIUM.search("".join(t.text for t in self.texts)):
            self.see("refused")
            raise Refused("dialog would spend premium currency")
        if any(a <= x <= c and b <= y <= d for a, b, c, d in self.NO_TAP):
            raise Refused(f"refused tap at {x},{y}: inside a never-tap area")
        near = " ".join(t.text for t in self.texts if abs(t.x - x) < 130 and abs(t.y - y) < 45)
        if self.NEVER.search(near) or (self.looking and self.LOOK_ONLY and self.LOOK_ONLY.search(near)):
            raise Refused(f"refused tap at {x},{y} near '{near}'")

    def tap(self, x, y, wait=1.5):
        self.check(x, y)
        self.dev.tap(x, y)
        time.sleep(wait)

    def tap_text(self, pattern, wait=1.5, box=SCREEN):
        t = self.find(pattern, box)
        if t:
            self.tap(t.x, t.y, wait)
        return bool(t)

    # --- each game says how
    def home(self):
        """Get to the main screen; True when there."""
        raise NotImplementedError

    def holdings(self):
        """Balances on the main screen, {key: number or None}."""
        raise NotImplementedError

    def back(self):
        """Leave the current page by its own back button."""
        raise NotImplementedError

    def sidebar(self, label):
        """An entry of a scrolling menu on the main screen, for games that have one."""
        return self.find(label)

    # --- holdings
    def record(self, task, before=None):
        """Log holdings; stop everything if premium currency went down."""
        if not self.home():
            return None
        now, ledger = self.holdings(), self.HERE / "ledger.csv"
        fresh = not ledger.exists()
        with ledger.open("a", newline="") as f:
            w = csv.writer(f)
            if fresh:
                w.writerow(["time", "task", *now])
            w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), task, *now.values()])
        for k in self.PREMIUM_KEYS:
            if before and before.get(k) is not None and now[k] is not None and now[k] < before[k]:
                raise Spent(f"{k} went from {before[k]} to {now[k]} during {task}")
        return now
