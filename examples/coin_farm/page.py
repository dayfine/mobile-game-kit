"""What the web app shows for this game: its map, offers and characters, all from data/."""
from pathlib import Path

from gamekit.web import gamemap

if __name__ == "__main__":
    gamemap.page(Path(__file__).resolve().parent)
