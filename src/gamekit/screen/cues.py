"""Visual cues every game uses: a dimmed screen, the button a tutorial highlights, glowing shapes of a colour.

Colours are HSV ranges ((h, s, v) low, (h, s, v) high), OpenCV's scale (hue 0-180). A colour that wraps around red, or
comes in several kinds, is a list of ranges. Everything takes and returns full-size frame coordinates.
"""
import difflib
import re
from collections import namedtuple

import cv2
import numpy as np

Blob = namedtuple("Blob", "x y w h size")  # centre, width, height, matching pixels (at quarter scale)
SCALE = 4
RED = [((0, 150, 170), (8, 255, 255)), ((172, 150, 170), (180, 255, 255))]
LIGHT_BLUE = [((88, 60, 215), (112, 255, 255))]


def small(frame):
    return cv2.resize(frame, None, fx=1 / SCALE, fy=1 / SCALE, interpolation=cv2.INTER_AREA)


def mask(frame, colours):
    """Which quarter-size pixels have one of the colours."""
    hsv = cv2.cvtColor(small(frame), cv2.COLOR_BGR2HSV)
    return np.bitwise_or.reduce([cv2.inRange(hsv, lo, hi) for lo, hi in colours])


def blobs(frame, colours, area=None, side=(12, 10000), ratio=(0, 100), join=5, pixels=1, fill=0):
    """Connected shapes of a colour inside area (x1, y1, x2, y2), biggest first.

    side: shortest and longest width or height allowed; ratio: allowed width / height; join: gap closed, quarter pixels;
    fill: least share of its box a shape covers (thin streaks such as tracers cover little).
    """
    x1, y1, x2, y2 = area or (0, 0, frame.shape[1], frame.shape[0])
    m = cv2.morphologyEx(mask(frame[y1:y2, x1:x2], colours), cv2.MORPH_CLOSE, np.ones((join, join), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(m)
    out = [Blob((x + w / 2) * SCALE + x1, (y + h / 2) * SCALE + y1, w * SCALE, h * SCALE, int(size))
           for x, y, w, h, size in stats[1:]]
    return sorted((b for b in out if side[0] <= min(b.w, b.h) and max(b.w, b.h) <= side[1]
                   and ratio[0] <= b.w / b.h <= ratio[1] and b.size >= max(pixels, fill * b.w * b.h / SCALE ** 2)), key=lambda b: -b.size)


def dimmed(frame, level=70):
    """The page is darkened behind a dialog, a lesson or a reward (a dark scene also counts: use it with other cues)."""
    return float(np.median(cv2.cvtColor(small(frame), cv2.COLOR_BGR2GRAY))) < level


def tint(frame):
    """How red the whole picture is, as when hit: about 0 normally, above 45 in a red flash."""
    b, g, r = np.median(small(frame).reshape(-1, 3), axis=0)
    return float(r - (b + g) / 2)


def highlighted(frame, texts=(), colours=LIGHT_BLUE, box=(0, 0)):
    """The button a tutorial wants tapped, or None: a glowing outline, else a bright round window on a dimmed page.

    box: top and bottom of the lesson's own text box, whose portrait can glow in the same colour.
    """
    framed = [b for b in blobs(frame, colours, side=(80, 10000), join=7) if not box[0] < b.y < box[1] and max(b.w, b.h) >= 112]
    if framed:
        return max(framed, key=lambda b: b.w * b.h)
    if not dimmed(frame):
        return None
    grey = cv2.cvtColor(small(frame), cv2.COLOR_BGR2GRAY)
    for t in texts:  # text is bright too, but it is the lesson, not the button
        x, y, w = t.x / SCALE, t.y / SCALE, t.w / SCALE / 2
        grey[max(0, int(y - 14)):int(y + 14), max(0, int(x - w - 6)):int(x + w + 6)] = 0
    found = cv2.HoughCircles(cv2.medianBlur(grey, 5), cv2.HOUGH_GRADIENT, 1.5, 80, param1=120, param2=40, minRadius=25, maxRadius=80)
    if found is None:
        return None

    def light(c):
        x, y, r = c
        return grey[max(0, int(y - r / 2)):int(y + r / 2), max(0, int(x - r / 2)):int(x + r / 2)].mean()
    x, y, r = max(found[0], key=light)
    return Blob(float(x * SCALE), float(y * SCALE), float(r * 8), float(r * 8), 0) if light((x, y, r)) > 100 else None


def page_key(texts):
    """What a page says, without what flickers (numbers, stray letters): the same page gives the same key."""
    return "".join(re.findall(r"[\u4e00-\u9fff]|[A-Za-z]{4,}", " ".join(t.text for t in texts)))


def ring(frame, radius, box=None, strength=38):
    """(x, y, r) of the clearest circle with a radius in the given range, such as a scope or a joystick; None without one."""
    x0, y0, x1, y1 = box or (0, 0, frame.shape[1], frame.shape[0])
    grey = cv2.medianBlur(cv2.cvtColor(small(frame[y0:y1, x0:x1]), cv2.COLOR_BGR2GRAY), 3)
    found = cv2.HoughCircles(grey, cv2.HOUGH_GRADIENT, 1.5, 60, param1=120, param2=strength,
                             minRadius=int(radius[0] / SCALE), maxRadius=int(radius[1] / SCALE))
    if found is None:
        return None
    x, y, r = (float(v) * SCALE for v in found[0][0])
    return x + x0, y + y0, r


class Lesson:
    """Decides what to tap in a tutorial: "next", then the highlighted button, in turn, while the text stays the same."""

    def __init__(self, following, patience=4):
        self.following, self.patience = following, patience   # following: pattern of the "tap for next" label
        self.key, self.tries = None, 0

    def tap(self, frame, texts):
        """(x, y, what), or None when there is no lesson, or it wants something other than a tap (such as aiming)."""
        label = next((t for t in texts if re.search(self.following, t.text)), None)
        if not label:
            return None
        key = page_key([t for t in texts if -300 < t.y - label.y < 60])   # the lesson's own box: banners behind it rotate
        same = self.key is not None and difflib.SequenceMatcher(None, key, self.key).ratio() > 0.75
        self.key, self.tries = key, self.tries + 1 if same else 0
        if self.tries >= self.patience:
            return None
        button = highlighted(frame, texts, box=(label.y - 230, label.y + 40)) if self.tries % 2 else None
        return (button.x, button.y, "highlighted") if button else (label.x, label.y, "next")
