"""Pictures on drawn screens: place, colour, language, several at once, and waiting."""
import cv2
import numpy as np
import pytest

from gamekit.screen import match
from gamekit.screen.match import Manifest, Vision, badge, locate, probe

rng = np.random.default_rng(1)


def icon(w, h):
    return cv2.resize(rng.integers(0, 255, (6, 6, 3), np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)


BIG, SMALL, WIDE = icon(80, 60), icon(24, 24), icon(100, 40)


def screen(*placed):
    img = np.full((800, 600, 3), 120, np.uint8)
    for p, x, y in placed:
        img[y:y + p.shape[0], x:x + p.shape[1]] = p
    return img


@pytest.fixture
def vision(tmp_path):
    for name, p in dict(big=BIG, small=SMALL, wide=WIDE).items():
        cv2.imwrite(str(tmp_path / f"{name}.png"), p)
    (tmp_path / "manifest.yaml").write_text("""
any: {variants: [small.png, wide.png]}
bright: {file: big.png, color_tol: 20}
plain: {file: big.png}
corner: {file: small.png, roi: [500, 700, 100, 100]}
word: {file: big.png, lang: en}
word@ja: {file: small.png}
missing: {file: nowhere.png}
""")
    return Vision(Manifest(tmp_path))


@pytest.mark.parametrize("p", [BIG, SMALL])      # with and without the search at half size
@pytest.mark.parametrize("x, y", [(0, 0), (301, 415), (520, 740)])
def test_locate(p, x, y):
    m = locate(screen((p, x, y)), p)
    assert m.box == (x, y, p.shape[1], p.shape[0]) and m.score > 0.99
    assert locate(screen(), p).score < 0.5
    assert locate(screen(), p, roi=(0, 0, 10, 10)) is None


def test_find(vision):
    page = screen((BIG, 100, 200))
    m = vision.find("plain", page)
    assert (m.name, m.x, m.y) == ("plain", 140, 230)
    assert vision.find("plain", page, roi=(90, 190, 200, 200)) == m
    assert vision.find("plain", page, roi=(300, 0, 200, 800)) is None
    assert vision.find("plain", screen()) is None
    with pytest.raises(FileNotFoundError):
        vision.find("missing", page)


def test_colour(vision):
    dark = screen((np.uint8(BIG * 0.4), 100, 200))
    assert vision.exists("plain", dark) and not vision.exists("bright", dark)
    assert vision.exists("bright", screen((BIG, 100, 200)))
    assert vision.count("bright", dark) == 0


def test_only_in_its_corner(vision):
    assert not vision.exists("corner", screen((SMALL, 10, 10)))
    assert vision.find("corner", screen((SMALL, 10, 10), (SMALL, 550, 750))).box[:2] == (550, 750)


def test_find_all_with_variants_of_different_size(vision):
    found = vision.find_all("any", screen((WIDE, 300, 50), (SMALL, 20, 60), (SMALL, 20, 90)))
    assert [m.box for m in found] == [(300, 50, 100, 40), (20, 60, 24, 24), (20, 90, 24, 24)]


def test_languages(vision):
    vision.lang = "ja"
    assert vision.find("word", screen((SMALL, 10, 10))).w == 24
    vision.lang = "ko"
    assert not vision.has("word") and vision.has("plain") and not vision.has("unknown")
    assert vision.which(["word", "plain"], screen((BIG, 10, 10))).name == "plain"
    with pytest.raises(KeyError, match="ko"):
        vision.find("word", screen())


def test_wait_for(vision, monkeypatch):
    monkeypatch.setattr(match.time, "sleep", lambda s: None)
    pages, polled = iter([screen(), screen(), screen((BIG, 10, 10))]), []
    vision._shot = lambda: next(pages)
    assert vision.wait_for("plain", on_poll=lambda: polled.append(1)).x == 50 and len(polled) == 2
    vision._shot = screen
    assert vision.wait_for(["plain", "any"], timeout=0) is None


def test_badge_and_probe():
    img = screen()
    cv2.circle(img, (100, 100), 12, (40, 40, 230), -1)
    assert badge(img, 102, 98) and not badge(img, 300, 300)
    assert probe(img, [(300, 300), (400, 400)], (120, 120, 120), 5) and not probe(img, [(300, 300), (100, 100)], (120, 120, 120), 5)
