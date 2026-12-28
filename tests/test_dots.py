"""Red marks on a drawn page."""
from collections import namedtuple

import cv2
import numpy as np

from gamekit.screen import dots

RED, WHITE = (40, 30, 230), (255, 255, 255)
T = namedtuple("T", "text x y")


def test_marks():
    f = np.full((1440, 2560, 3), 60, np.uint8)
    cv2.circle(f, (300, 200), 12, RED, -1)                       # a dot
    cv2.rectangle(f, (900, 380), (944, 424), RED, -1)            # an N tag
    cv2.putText(f, "N", (908, 416), cv2.FONT_HERSHEY_SIMPLEX, 1.2, WHITE, 5)
    cv2.rectangle(f, (1200, 600), (1500, 660), RED, -1)          # a red button is not a mark
    cv2.circle(f, (1800, 800), 60, RED, -1)                      # nor is a big red disc
    assert [k for k, _, _ in dots.marks(f)] == ["dot", "N"], dots.marks(f)
    assert dots.near(f, 310, 210) and not dots.near(f, 1350, 630)
    assert [n[3] for n in dots.named(f, [T("Mail", 280, 260), T("Shop", 920, 480), T("Far", 2400, 1300)])] == ["Mail", "Shop"]


def test_diamonds():
    g = np.full((1080, 1920, 3), 60, np.uint8)
    cv2.fillPoly(g, [np.array([(500, 280), (520, 300), (500, 320), (480, 300)])], RED)
    cv2.rectangle(g, (800, 280), (840, 320), RED, -1)            # a square is not a diamond
    assert [(k, abs(x - 500) < 3, abs(y - 300) < 3) for k, x, y in dots.diamonds(g)] == [("diamond", True, True)], dots.diamonds(g)
