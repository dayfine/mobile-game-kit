"""A run as a Discord card: the game's colour and name, a block per topic, the totals as the footer.

run_card() makes one from the records result.py keeps. A program with its own records calls card() with its own blocks.
"""
from .digest import blocks, totals

GREY = 0x99AAB5


def card(title, parts, footer="", color=GREY, note=""):
    """parts: [(heading, text)], empty texts left out. The result goes to discord.send(). Long texts are cut to what Discord takes."""
    cut = lambda text, n: text if len(text) <= n else text[:n - 1] + "…"
    return {"title": cut(title, 256), "description": cut(note, 2000), "color": color, "footer": {"text": cut(footer, 500)},
            "fields": [{"name": cut(head, 100), "value": cut(text, 700)} for head, text in parts if text][:4]}


def run_card(game, rows, color=GREY):
    if not rows:
        return card(game, [("Needs a look", "the run did nothing, see routine.log")], color=color)
    done, change = totals(rows)
    return card(game, [(head, "\n".join(lines)) for head, lines in blocks(rows)] + [("Balances", "\n".join(change))], done, color)
