"""Real-time play: watch the screen, keep a finger down, steer until something lines up.

A game describes its battle screen once, as a Hud, and picks how it steers:
  DragAim  the finger drags a crosshair
  Stick    the finger pushes a joystick that moves the character
Live runs the loop: it takes a frame, finds the targets, attaches the latest text reading and calls the game's
step(state, hand). Reading text is slow, so it happens on a second thread and never holds up the steering.
"""
import math
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field

import cv2

from ..device.adb import ADB
from ..screen import cues, ocr


@dataclass
class Hud:
    """Where things are on a battle screen."""
    alive: tuple                     # (box, pattern): text only a running battle shows, such as the clock
    targets: list                    # colours of what to aim at (see cues)
    field: tuple                     # box where targets appear
    target: dict = field(default_factory=dict)   # shape limits for cues.blobs: side, ratio, pixels
    values: dict = field(default_factory=dict)   # name: (box, pattern) for texts to read: ammo, charge, health
    own: list = field(default_factory=list)      # my own marks: (colours, shape limits, (left, up, right, down) margin); targets there are ignored
    skip: tuple = ()                 # boxes inside the field that hold buttons, never targets
    flash: float = 45                # redder than this, the frame says "you are hit" and shows no usable targets


@dataclass
class State:
    frame: object
    time: float                      # seconds since the loop began
    targets: list                    # blobs, biggest first; None when the frame is unusable
    texts: list                      # latest reading, up to about half a second old
    fresh: bool                      # True once per reading
    values: dict                     # name: Text or None, from the latest reading


class Hand:
    """One finger that can stay down and move. Always lifted at the end, also after an error."""

    def __init__(self, device):
        self.shell = subprocess.Popen([ADB, "-s", device.serial, "shell"], stdin=subprocess.PIPE,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.at = None               # where the finger is, None when lifted
        self.since = 0

    def _send(self, kind, x, y):
        self.shell.stdin.write(f"input motionevent {kind} {int(x)} {int(y)}\n".encode())
        self.shell.stdin.flush()

    def down(self, x, y):
        self._send("DOWN", x, y)
        self.at, self.since = (x, y), time.time()

    def move(self, x, y):
        self._send("MOVE", x, y)
        self.at = (x, y)

    def up(self):
        if self.at:
            self._send("UP", *self.at)
            self.at = None

    def tap(self, x, y):
        self.up()
        self.down(x, y)
        time.sleep(0.12)
        self.up()

    @property
    def held(self):
        """Seconds the finger has been down."""
        return time.time() - self.since if self.at else 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.up()
        self.shell.stdin.close()
        try:
            self.shell.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.shell.kill()


class DragAim:
    """Moves a crosshair by dragging: the crosshair travels gain times as far as the finger.

    pan: how far the view slides the other way per crosshair pixel, (sideways, up and down). Without it the aim
    overshoots, because the target comes to meet the crosshair.
    """

    def __init__(self, gain, pad, pan=(0, 0)):
        self.gain, self.pad, self.pan = gain, pad, pan   # pad: box the finger may use

    def meet(self, cursor, target):
        """Where the crosshair and the target will come together."""
        return tuple(c + (t - c) / (1 + p) for c, t, p in zip(cursor, target, self.pan))

    def grip(self, hand, cursor, target):
        """Put the finger down where it has room to drag towards the target."""
        x1, y1, x2, y2 = self.pad
        target = self.meet(cursor, target)
        need = [(t - c) / self.gain for t, c in zip(target, cursor)]
        x, y = ((a + b) / 2 - max(-(b - a) / 2, min((b - a) / 2, n)) / 2 for (a, b), n in zip(((x1, x2), (y1, y2)), need))
        hand.down(x, y)

    def toward(self, hand, cursor, target):
        """Drag so the crosshair lands on the target; returns where it is expected to be. Out of room: lifts the finger."""
        x1, y1, x2, y2 = self.pad
        x, y = hand.at
        target = self.meet(cursor, target)
        nx = min(x2, max(x1, x + (target[0] - cursor[0]) / self.gain))
        ny = min(y2, max(y1, y + (target[1] - cursor[1]) / self.gain))
        if math.dist((nx, ny), (x, y)) < 2 and math.dist(cursor, target) > 60:
            hand.up()
            return cursor
        hand.move(nx, ny)
        return cursor[0] + (nx - x) * self.gain, cursor[1] + (ny - y) * self.gain


class Stick:
    """Moves a character with an on-screen joystick: the push direction is the way it goes."""

    def __init__(self, centre, radius, near=40):
        self.centre, self.radius, self.near = centre, radius, near   # near: close enough, stop pushing

    def toward(self, hand, me, goal):
        """Push from me to goal, gentler when close. True once there."""
        dx, dy = goal[0] - me[0], goal[1] - me[1]
        far = math.hypot(dx, dy)
        if far < self.near:
            hand.up()
            return True
        push = self.radius * min(1, max(0.35, far / (self.near * 6)))
        if not hand.at:
            hand.down(*self.centre)
        hand.move(self.centre[0] + dx / far * push, self.centre[1] + dy / far * push)
        return False


class Reader:
    """Reads the newest frame's text on its own thread."""

    def __init__(self, languages):
        self.languages, self.frame, self.result, self.count = languages, None, [], 0
        self.wake, self.stop = threading.Event(), False
        self.thread = threading.Thread(target=self._work, daemon=True)

    def _work(self):
        while True:
            self.wake.wait()
            self.wake.clear()
            if self.stop:
                return
            frame, self.frame = self.frame, None
            if frame is not None:
                self.result, self.count = ocr.read(frame, languages=self.languages), self.count + 1

    def offer(self, frame):
        self.frame = frame
        self.wake.set()

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop = True
        self.wake.set()
        self.thread.join(timeout=5)


def pick(texts, box, pattern):
    a, b, c, d = box
    return next((t for t in texts if a <= t.x <= c and b <= t.y <= d and re.search(pattern, t.text)), None)


class Live:
    def __init__(self, device, hud, languages=None):
        self.dev, self.hud, self.languages = device, hud, languages

    def sense(self, frame, texts, fresh, now):
        hud = self.hud
        targets = cues.blobs(frame, hud.targets, hud.field, **hud.target) if cues.tint(frame) <= hud.flash else None
        if targets:
            targets = [t for t in targets if not any(a <= t.x <= c and b <= t.y <= d for a, b, c, d in hud.skip)]
        for colours, shape, (left, up, right, down) in hud.own if targets else ():
            for o in cues.blobs(frame, colours, hud.field, **shape):
                targets = [t for t in targets if not (o.x - o.w / 2 - left < t.x < o.x + o.w / 2 + right and o.y - up < t.y < o.y + down)]
        return State(frame, now, targets, texts, fresh,
                     {name: pick(texts, *where) for name, where in hud.values.items()})

    @staticmethod
    def picture(state, hand, folder):
        im = state.frame.copy()
        for b in state.targets or []:
            cv2.rectangle(im, (int(b.x - b.w / 2), int(b.y - b.h / 2)), (int(b.x + b.w / 2), int(b.y + b.h / 2)), (0, 255, 0), 6)
        if hand.at:
            cv2.circle(im, tuple(int(v) for v in hand.at), 40, (0, 255, 255), 6)
        cv2.imwrite(f"{folder}/live-{time.strftime('%H%M%S')}.jpg", cv2.resize(im, None, fx=0.35, fy=0.35))

    def run(self, seconds, step, keep=None, every=4):
        """Call step(state, hand) for every frame. Returns "over" when the battle screen is gone, "time", or what step returned.

        keep: folder for a picture every few seconds, with the targets it saw boxed, to check the aim afterwards.
        """
        start, seen, missing, kept, self.frames = time.time(), 0, 0, -every, 0
        with Hand(self.dev) as hand, Reader(self.languages) as reader:
            while time.time() - start < seconds:
                frame = self.dev.screenshot()
                reader.offer(frame)
                self.frames += 1
                fresh = reader.count != seen
                if fresh:
                    seen = reader.count
                    missing = 0 if pick(reader.result, *self.hud.alive) else missing + 1
                    if missing >= 5:     # effects hide the clock for a moment; a finished battle keeps it hidden
                        return "over"
                if not seen:
                    continue
                state = self.sense(frame, reader.result, fresh, time.time() - start)
                if keep and state.time >= kept + every:
                    kept = state.time
                    self.picture(state, hand, keep)
                said = step(state, hand)
                if said:
                    return said
        return "time"
