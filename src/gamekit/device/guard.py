"""Hands off when a person takes over: every tap asks here first.

A bot starts only when the Mac is idle, but someone can come back while it plays. MuMu gives clicks straight to the game,
so nothing inside Android shows them. This looks from the outside: macOS counts mouse and keyboard events for the whole
Mac, and when a count goes up while the pointer is on the emulator's window, a person did it, because a bot's taps go
through adb and never move those counts. No permission is needed for that. A phone's own screen cannot be watched this
way; there only a hold (see host.py) stops a bot.
"""
import threading
import time

from . import host

POLL = 0.1       # seconds between looks at the counts
PID_CHECK = 15   # seconds between questions whether the emulator is still the same one


class TakenOver(BaseException):
    """A person has the device now. Like KeyboardInterrupt it passes `except Exception`, so no task can swallow it."""


def window_at(windows, x, y):
    """(process of the window under the point, process of the frontmost window), from CGWindowListCopyWindowInfo's list,
    which runs from front to back."""
    under = front = None
    for w in windows:
        if w.get("kCGWindowLayer", 0) != 0 or w.get("kCGWindowAlpha", 1) <= 0:   # menu bar, Dock, invisible helpers
            continue
        pid, b = int(w["kCGWindowOwnerPID"]), w["kCGWindowBounds"]
        front = front or pid
        if b["X"] <= x < b["X"] + b["Width"] and b["Y"] <= y < b["Y"] + b["Height"]:
            under = pid
            break
    return under, front


def is_touch(clicked, typed, windows, point, pid):
    """Did that input go to the window of process pid? Keys also need it to be the frontmost window."""
    under, front = window_at(windows, *point)
    return under == pid and bool(clicked or typed and front == pid)


class Guard:
    def __init__(self, target):
        """target: the device's Phone or MuMu; one with pid() has a window on this Mac that can be watched."""
        self.target, self.pid = target, None
        self.touched, self.thread, self.asked = False, None, 0

    def start(self):
        """Watch from now on; earlier input does not count. The first tap does this too."""
        if self.thread or not hasattr(self.target, "pid"):
            return
        self.pid = self.target.pid()
        if not self.pid:
            raise RuntimeError("cannot tell which window is the emulator's")
        self.asked = time.monotonic()
        ready = threading.Event()
        self.thread = threading.Thread(target=self._watch, args=(ready,), daemon=True)
        self.thread.start()
        ready.wait(10)

    def _watch(self, ready):
        import Quartz as Q
        import objc
        clicks = (Q.kCGEventLeftMouseDown, Q.kCGEventRightMouseDown, Q.kCGEventLeftMouseDragged, Q.kCGEventScrollWheel)

        def counts():
            count = lambda kind: Q.CGEventSourceCounterForEventType(Q.kCGEventSourceStateCombinedSessionState, kind)
            return sum(map(count, clicks)), count(Q.kCGEventKeyDown)

        def surroundings():
            """(is the screen locked, windows, where the pointer is)"""
            p = Q.CGEventGetLocation(Q.CGEventCreate(None))
            windows = Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionOnScreenOnly, Q.kCGNullWindowID) or []
            return (Q.CGSessionCopyCurrentDictionary() or {}).get("CGSSessionScreenIsLocked"), windows, (p.x, p.y)
        # PyObjC looks names up at first use, which two threads must not do at once: do it all before start() returns.
        before, _ = counts(), surroundings()
        ready.set()
        while not self.touched:
            time.sleep(POLL)
            now = counts()
            if now != before:
                with objc.autorelease_pool():
                    locked, windows, point = surroundings()
                    self.touched = not locked and is_touch(now[0] != before[0], now[1] != before[1], windows, point, self.pid)
            before = now

    def __call__(self):
        """Raise TakenOver when the bot must keep its hands off."""
        if host.held():
            raise TakenOver("the device is on hold")
        self.start()
        if self.touched:
            raise TakenOver("someone is using the game")
        if self.thread and not self.thread.is_alive():
            raise RuntimeError("the watch for a person's input has ended")
        if self.thread and time.monotonic() - self.asked > PID_CHECK:
            self.asked = time.monotonic()
            pid = self.target.pid()
            if pid and pid != self.pid:
                raise TakenOver("someone restarted the emulator")
