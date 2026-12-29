"""A run as a Discord card: the game's colour and name, a block per topic, the totals as the footer.

run_card() makes one from the records result.py keeps. A program with its own records calls card() with its own blocks.
"""
import json
from pathlib import Path

from .digest import blocks, totals

GREY = 0x99AAB5


def card(title, parts, footer="", color=GREY, note=""):
    """parts: [(heading, text)], empty texts left out. The result goes to discord.send(). Long texts are cut to what Discord takes."""
    cut = lambda text, n: text if len(text) <= n else text[:n - 1] + "…"
    return {"title": cut(title, 256), "description": cut(note, 1000), "color": color, "footer": {"text": cut(footer, 500)},
            "fields": [{"name": cut(head, 100), "value": cut(text, 700)} for head, text in parts if text][:5]}


def run_card(game, rows, color=GREY, pulls=None):
    """pulls: what a pull costs, {"gems": (300, "pulls")}. That balance then also says how many it pays for."""
    if not rows:
        return card(game, [("Needs a look", "the run did nothing, see routine.log")], color=color)
    done, change = totals(rows, pulls)
    return card(game, [(head, "\n".join(lines)) for head, lines in blocks(rows)] + [("Balances", "\n".join(change))], done, color)


def finder(characters, folder):
    """find(name) for pictures(): characters is a JSON list of {"name", "portrait"}, folder holds <portrait>.jpg."""
    def find(name):  # the list is read at each call, since a run may add to it
        for c in json.loads(Path(characters).read_text()):
            if c["name"] == name and c.get("portrait"):
                path = Path(folder) / f"{c['portrait']}.jpg"
                return path if path.exists() else None
    return find


def pictures(rows, find):
    """One picture of the run's rare pulls and new characters, in the order the card names them, as [JPEG bytes] for discord.send().

    find(name) gives the path of a character's picture, or None. [] when there is none to show. Needs the device extra (OpenCV)."""
    names = dict.fromkeys(c["name"] for key in ("rare", "new") for r in rows for c in r["facts"].get(key, []))
    paths = [p for p in map(find, names) if p]
    if not paths:
        return []
    import cv2
    tiles = [cv2.resize(t, (200, 280)) for t in (cv2.imread(str(p)) for p in paths[:20]) if t is not None]
    if not tiles:
        return []
    wide = min(5, len(tiles))
    tiles += [tiles[0] * 0] * (-len(tiles) % wide)
    sheet = cv2.vconcat([cv2.hconcat(tiles[i:i + wide]) for i in range(0, len(tiles), wide)])
    return [cv2.imencode(".jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()]
