"""A dimmed page, a highlighted button and a red flash, on drawn pictures."""
import cv2
import numpy as np

from gamekit.screen import cues

page = np.full((2560, 1440, 3), 150, np.uint8)
dark = np.full_like(page, 25)
flash = page.copy()
flash[..., 2] = 240


def test_cues():
    assert not cues.dimmed(page) and cues.dimmed(dark)
    lit = dark.copy()
    cv2.rectangle(lit, (1100, 1330), (1360, 1570), (255, 190, 60), 14)
    b = cues.highlighted(lit)
    assert abs(b.x - 1230) < 15 and abs(b.y - 1450) < 15
    window = dark.copy()
    cv2.circle(window, (548, 1108), 150, (200, 200, 200), -1)
    b = cues.highlighted(window)
    assert abs(b.x - 548) < 25 and abs(b.y - 1108) < 25
    assert cues.highlighted(dark) is None and cues.highlighted(page) is None
    assert cues.tint(flash) > 45 > cues.tint(page)
