"""Who the player wants: <game folder>/wishlist.json holds {character name: level}. It is personal, so keep it out of git."""
import json
from pathlib import Path

LEVELS = ("must", "want", "skip")


def load(folder):
    p = Path(folder) / "wishlist.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def put(folder, name, level):
    """Set one character's level; any other level clears it."""
    wishes = load(folder)
    wishes.pop(name, None)
    if level in LEVELS:
        wishes[name] = level
    tmp = Path(folder) / "wishlist.json.tmp"
    tmp.write_text(json.dumps(wishes, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(Path(folder) / "wishlist.json")
