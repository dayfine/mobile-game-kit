"""Red marks that say "something here is new": round dots and N tags. python -m gamekit.screen.dots PICTURE... boxes them."""
import sys

import cv2
import numpy as np


def marks(frame, dot=(16, 36), tag=(36, 60)):
    """[(kind, x, y)] from the top down; kind is "dot" or "N". Sizes are in pixels of the full-size frame."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    red = (((h < 18) | (h > 172)) & (s > 150) & (v > 170)).astype(np.uint8)
    white = ((s < 70) & (v > 170)).astype(np.uint8)
    out = []
    _, _, stats, centres = cv2.connectedComponentsWithStats(red)
    for (x, y, w, hh, area), (cx, cy) in zip(stats[1:], centres[1:]):
        fill = area / (w * hh)
        if abs(w - hh) > 5:
            continue
        if dot[0] <= w <= dot[1] and 0.66 < fill < 0.9:
            out.append(("dot", int(cx), int(cy)))
        elif tag[0] <= w <= tag[1] and 0.5 < fill < 0.88 and 0.08 < white[y:y + hh, x:x + w].mean() < 0.45:
            out.append(("N", int(x + w / 2), int(y + hh / 2)))
    return sorted(out, key=lambda m: m[2])


def diamonds(frame, side=(30, 60)):
    """[("diamond", x, y)]: slightly see-through red diamonds, with "!", "N" or a count inside."""
    h, s, v = cv2.split(cv2.cvtColor(frame, cv2.COLOR_BGR2HSV))
    red = (((h < 14) | (h > 170)) & (s > 90) & (v > 150)).astype(np.uint8)
    out = []
    _, labels, stats, _ = cv2.connectedComponentsWithStats(red)
    for i, (x, y, w, hh, area) in enumerate(stats[1:], 1):
        if side[0] <= w <= side[1] and abs(w - hh) <= 6 and 0.28 < area / (w * hh) < 0.58:
            shape = labels[y:y + hh, x:x + w] == i
            c = w // 5  # a diamond leaves the corners of its box empty
            if max(shape[:c, :c].mean(), shape[:c, -c:].mean(), shape[-c:, :c].mean(), shape[-c:, -c:].mean()) < 0.1:
                out.append(("diamond", int(x + w / 2), int(y + hh / 2)))
    return sorted(out, key=lambda m: m[2])


def near(frame, x, y, r=60, **sizes):
    return any(abs(a - x) < r and abs(b - y) < r for _, a, b in marks(frame, **sizes))


def named(frame, texts, **sizes):
    """Each mark with the nearest text at or below it, usually the label of its button."""
    out = []
    for kind, x, y in marks(frame, **sizes):
        close = [(abs(t.x - x) + abs(t.y - y), t.text) for t in texts if len(t.text) > 1 and -40 < t.y - y < 170 and abs(t.x - x) < 260]
        out.append((kind, x, y, min(close)[1] if close else "?"))
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        f = cv2.imread(p)
        print(p, marks(f))
