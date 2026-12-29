"""Finding small pictures on the screen: buttons, icons and tabs without text, or with text that OCR misreads.

locate() looks for one picture. A game with many keeps them in a folder with a manifest.yaml:

    close:
      file: common/close.png        # relative to the folder; or variants: [a.png, b.png], of which the best one counts
      threshold: 0.85               # how alike it must be, up to 1
      roi: [x, y, w, h]             # optional: search only here
      color_tol: 25                 # optional: average colour at most this far off; tells a grey button from an active one
      lang: en                      # optional: this picture shows words in that language
    close@ja: {file: ja/close.png}  # the same thing in another language

and asks Vision(Manifest(folder), language, device.screenshot) for them by name.
"""
import logging
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import yaml

log = logging.getLogger(__name__)
COARSE_MIN = 40  # smaller pictures than this (pixels) are searched for at full size only


@dataclass(frozen=True)
class Match:
    name: str
    x: int                       # its middle
    y: int
    score: float
    w: int
    h: int

    @property
    def box(self):
        """(left, top, width, height)"""
        return self.x - self.w // 2, self.y - self.h // 2, self.w, self.h


@dataclass
class Template:
    name: str
    images: list
    threshold: float = 0.85
    roi: tuple | None = None
    color_tol: float | None = None

    def color_ok(self, img, x, y, picture):
        """x, y: left top corner of the match in img."""
        if self.color_tol is None:
            return True
        h, w = picture.shape[:2]
        return float(np.abs(_mean(img[y:y + h, x:x + w]) - _mean(picture)).max()) <= self.color_tol


class Manifest:
    def __init__(self, folder):
        self.dir = Path(folder)
        self.path = self.dir / "manifest.yaml"
        self.entries = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        self._cache = {}

    def names(self):
        return sorted(self.entries)

    def resolve(self, name, lang=None):
        """The entry to use for a name in a language; KeyError when there is none."""
        if lang and f"{name}@{lang}" in self.entries:
            return f"{name}@{lang}"
        if name not in self.entries:
            raise KeyError(f"picture {name!r} (language {lang}) is not in {self.path}")
        if lang and self.entries[name].get("lang", lang) != lang:   # its words are in another language
            raise KeyError(f"picture {name!r} has no version for language {lang}")
        return name

    def get(self, key):
        if key not in self._cache:
            e = self.entries[key]
            images = [cv2.imread(str(self.dir / f), cv2.IMREAD_COLOR) for f in e.get("variants") or [e["file"]]]
            if any(i is None for i in images):
                raise FileNotFoundError(f"a picture of {key!r} in {self.dir} cannot be read")
            self._cache[key] = Template(key, images, e.get("threshold", 0.85), e.get("roi"), e.get("color_tol"))
        return self._cache[key]


def _mean(img):
    return img.reshape(-1, 3).mean(axis=0)


def _crop(img, roi):
    """(part of img, its left, its top)"""
    if roi is None:
        return img, 0, 0
    x, y, w, h = roi
    left, top = max(0, x), max(0, y)
    return img[top:max(top, y + h), left:max(left, x + w)], left, top


def _fits(region, picture):
    return region.shape[0] >= picture.shape[0] and region.shape[1] >= picture.shape[1]


def _scores(img, picture):
    return cv2.matchTemplate(img, picture, cv2.TM_CCOEFF_NORMED)


def _best(region, picture):
    """(left, top, score) of the best match. A big search runs at half size first and scores only the surroundings of that
    hit at full size: about four times as fast, and the score still means the same."""
    h, w = picture.shape[:2]
    left = top = 0
    if min(h, w) >= COARSE_MIN and region.size >= 4 * picture.size:
        half = [cv2.resize(i, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA) for i in (region, picture)]
        x, y = cv2.minMaxLoc(_scores(*half))[3]
        left, top = max(0, 2 * x - 6), max(0, 2 * y - 6)
        region = region[top:top + h + 12, left:left + w + 12]
    _, score, _, (x, y) = cv2.minMaxLoc(_scores(region, picture))
    return left + x, top + y, float(score)


def locate(img, picture, roi=None, name=""):
    """Where picture fits best in img, however badly: look at its score. None only when it is bigger than the area."""
    region, left, top = _crop(img, roi)
    if not _fits(region, picture):
        return None
    x, y, score = _best(region, picture)
    h, w = picture.shape[:2]
    return Match(name, left + x + w // 2, top + y + h // 2, score, w, h)


def apart(matches):
    """The best of each group that overlaps by more than half."""
    kept = []
    for m in sorted(matches, key=lambda m: -m.score):
        if all(abs(m.x - k.x) > m.w // 2 or abs(m.y - k.y) > m.h // 2 for k in kept):
            kept.append(m)
    return kept


class Vision:
    """A game's pictures on its screen. Every search takes a new screenshot unless it gets one."""

    def __init__(self, manifest, lang=None, screenshot=None):
        self.m, self.lang, self._shot = manifest, lang, screenshot
        self.last = None         # the latest screenshot

    def grab(self):
        if self._shot is None:
            raise RuntimeError("Vision has no screenshot source")
        self.last = self._shot()
        return self.last

    def _ready(self, name, img, roi):
        """(picture's entry, part of the screen to search, its left, its top)"""
        t = self.m.get(self.m.resolve(name, self.lang))
        return t, *_crop(self.grab() if img is None else img, roi or t.roi)

    def has(self, name):
        """Is there a picture of this for the language?"""
        try:
            return bool(self.m.resolve(name, self.lang))
        except KeyError:
            return False

    def find(self, name, img=None, roi=None):
        """The best match, or None when nothing is alike enough."""
        t, region, left, top = self._ready(name, img, roi)
        best = None
        for picture in t.images:
            m = locate(region, picture, name=name)
            if m and t.color_ok(region, *m.box[:2], picture) and (best is None or m.score > best.score):
                best = m
        if best is None:
            return None
        log.debug("find %s: %.3f of %.2f at %d,%d", name, best.score, t.threshold, left + best.x, top + best.y)
        return Match(name, left + best.x, top + best.y, best.score, best.w, best.h) if best.score >= t.threshold else None

    def exists(self, name, img=None):
        return self.find(name, img) is not None

    def find_all(self, name, img=None, roi=None):
        """Every match, in reading order."""
        t, region, left, top = self._ready(name, img, roi)
        hits = []
        for picture in t.images:
            if not _fits(region, picture):
                continue
            h, w = picture.shape[:2]
            scores = _scores(region, picture)
            hits += [Match(name, int(left + x + w // 2), int(top + y + h // 2), float(scores[y, x]), w, h)
                     for y, x in zip(*np.where(scores >= t.threshold)) if t.color_ok(region, x, y, picture)]
        return sorted(apart(hits), key=lambda m: (m.y, m.x))

    def count(self, name, img=None, roi=None):
        return len(self.find_all(name, img, roi))

    def which(self, names, img=None):
        """The best match among several pictures on one screenshot. One that the language lacks is left out."""
        img = self.grab() if img is None else img
        found = [m for n in names if self.has(n) and (m := self.find(n, img))]
        return max(found, key=lambda m: m.score, default=None)

    def wait_for(self, names, timeout=10, interval=0.3, on_poll=None):
        """Look until one of the pictures is there; None after timeout seconds. on_poll() runs between two looks."""
        names = [names] if isinstance(names, str) else list(names)
        end = time.monotonic() + timeout
        while not (m := self.which(names, self.grab())):
            if time.monotonic() >= end:
                return None
            if on_poll:
                on_poll()
            time.sleep(interval)
        return m


def _around(img, x, y, r):
    return img[max(0, y - r):y + r, max(0, x - r):x + r]


def badge(img, x, y, r=16, least=0.12):
    """Is there a red dot at this known place? dots.py finds dots anywhere."""
    h, s, v = cv2.split(cv2.cvtColor(_around(img, x, y, r), cv2.COLOR_BGR2HSV))
    return float((((h < 10) | (h > 160)) & (s > 90) & (v > 150)).mean()) >= least


def probe(img, points, bgr, tol, r=8):
    """Is the average colour around every point within tol of bgr?"""
    return all(float(np.abs(_mean(_around(img, x, y, r)) - np.asarray(bgr, float)).max()) <= tol for x, y in points)
