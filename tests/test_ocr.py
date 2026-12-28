"""Real text reading on a drawn page (macOS only, like the module)."""
import cv2
import numpy as np

from gamekit.screen import ocr


def test_read():
    f = np.full((720, 1280, 3), 255, np.uint8)
    cv2.putText(f, "Claim all", (400, 380), cv2.FONT_HERSHEY_SIMPLEX, 3, (0, 0, 0), 6)
    t = next(t for t in ocr.read(f, scale=1) if "Claim" in t.text)
    assert abs(t.x - 620) < 60 and abs(t.y - 350) < 40
