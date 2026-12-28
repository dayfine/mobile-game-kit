"""Targets and steering on drawn pictures and a pretend world."""
import cv2
import numpy as np

from gamekit.play.live import DragAim, Hud, Live, Stick, pick
from gamekit.screen import cues
from gamekit.screen.ocr import Text

page = np.full((2560, 1440, 3), 150, np.uint8)
flash = page.copy()
flash[..., 2] = 240


def test_targets():
    foe = page.copy()
    cv2.circle(foe, (900, 700), 30, (30, 30, 240), -1)
    cv2.circle(foe, (300, 2200), 30, (30, 30, 240), -1)  # outside the field
    hud = Hud(alive=((0, 0, 1440, 120), r"\d\d:\d\d"), targets=cues.RED, field=(0, 200, 1440, 1480), values={"ammo": ((0, 200, 1440, 1700), r"^\d{3}$")})
    s = Live(None, hud).sense(foe, [Text("120", 500, 900, 50, 20, 1)], True, 0)
    assert len(s.targets) == 1 and abs(s.targets[0].x - 900) < 10 and s.values["ammo"].text == "120"
    assert Live(None, hud).sense(flash, [], True, 0).targets is None and pick([], *hud.alive) is None

    bar = foe.copy()
    cv2.rectangle(bar, (400, 1200), (700, 1225), (255, 170, 20), -1)   # my health bar with a red status icon on it
    cv2.rectangle(bar, (420, 1150), (460, 1190), (30, 30, 240), -1)
    hud.own = [([((95, 150, 190), (112, 255, 255))], dict(side=(12, 400), ratio=(5, 40), join=3), (80, 100, 20, 20))]
    assert [round(t.x, -2) for t in Live(None, hud).sense(bar, [], True, 0).targets] == [900]


class Finger:
    at = None
    def down(self, x, y): self.at = (x, y)
    def move(self, x, y): self.at = (x, y)
    def up(self): self.at = None


def test_crosshair_that_drifts():
    # a crosshair that really moves 1.87x while the bot believes 1.73x, over a background that shifts as it aims
    aim, hand, cursor, foe_at = DragAim(1.73, (60, 1000, 1380, 2000)), Finger(), (718, 1279), [728, 375]
    for _ in range(12):
        if not hand.at:
            aim.grip(hand, cursor, foe_at)
        was = hand.at
        aim.toward(hand, cursor, foe_at)
        if hand.at:
            dx, dy = hand.at[0] - was[0], hand.at[1] - was[1]
            cursor = (cursor[0] + dx * 1.87, cursor[1] + dy * 1.87)
            foe_at[1] -= dy * 0.36
    assert abs(cursor[0] - foe_at[0]) < 10 and abs(cursor[1] - foe_at[1]) < 10, (cursor, foe_at)


# a view that slides after the crosshair with a delay: knowing about it must settle on the target, and overshoot less
def chase(pan, steps=15):
    aim, hand, x, view, most = DragAim(1.87, (60, 1000, 1380, 2000), (pan, 0)), Finger(), 300, 0, 0
    aim.grip(hand, (x, 900), (1200, 900))
    for _ in range(steps):
        was = hand.at
        aim.toward(hand, (x, 900), (1200 + view, 900))
        if not hand.at:
            aim.grip(hand, (x, 900), (1200 + view, 900))
            continue
        x += (hand.at[0] - was[0]) * 1.87
        view += (-0.7 * (x - 300) - view) * 0.5
        most = max(most, x)
    return abs(x - 1200 - view), most


def test_sliding_view():
    (off, most), (_, most_plain) = chase(0.7), chase(0)
    assert off < 15 and most < most_plain - 50


def test_stick():
    # a character steered by a joystick
    stick, hand, me = Stick((330, 1130), 150), Finger(), [600, 1000]
    for i in range(200):
        if stick.toward(hand, me, (1500, 400)):
            break
        me[0] += (hand.at[0] - 330) * 0.15
        me[1] += (hand.at[1] - 1130) * 0.15
    assert i < 199 and hand.at is None
