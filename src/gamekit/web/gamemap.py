"""Where everything in a game is, and what the web page shows for a game that has such a map.

<game folder>/data/map.json holds:

    title     the game's name
    intro     what to know first, a list of sentences
    next      what to do next, a list of sentences
    wallet    {currency: amount}
    events    [{"name", "chars", "cost", "ends", "note"}]
    rows      [{"part", "name", "where", "what", "when", "locked"?}]: one thing, how to get there, what it gives or costs,
              how often, and why it is not open yet; `part` and `when` are from the lists below
    traits    optional, what characters can be filtered by: [{"key", "label", "all", "text"?}], for example
              {"key": "tier", "label": "Tier", "all": "All tiers", "text": "Tier {x}"}

data/offers.json (see offers.py) and data/characters.json are optional. A character is {"name", "name_en"?, "rarity", "owned",
"portrait"?} plus its traits; a portrait is the name of a picture, catalog/portraits/<portrait>.jpg.

`python -m gamekit.web.gamemap FOLDER...` writes each map as MAP.md in its folder.
"""
import json
import sys
from pathlib import Path

from gamekit.web import i18n, offers as shop, wishes

PARTS = ("Characters", "Pulls", "Items", "Currencies", "Story", "Stages to repeat", "Quests", "Challenges", "Upgrades",
         "Offers", "Events", "Free income", "Social")
WHEN = ("any time", "several times a day", "daily", "weekly", "monthly", "one time", "during the event")
# the fields that are text to translate; names stay as they are, because lists refer to each other by them
TEXT = {"part", "when", "locked", "verdict", "limit", "ends", "cost", "price", "unpriced", "assumed", "note", "page", "label", "all", "text"}


def load(folder):
    m = json.loads((Path(folder) / "data/map.json").read_text(encoding="utf-8"))
    for r in m["rows"]:
        if r["part"] not in PARTS or r["when"] not in WHEN:
            raise ValueError(f"{folder} map: unknown part or time in {r}")
    m["rows"].sort(key=lambda r: PARTS.index(r["part"]))
    return m


def markdown(folder):
    m = load(folder)
    out = [f"# {m['title']}: where everything is", "", "Written by `python -m gamekit.web.gamemap` from `data/map.json`; edit that file.", ""]
    out += [x + "\n" for x in m["intro"]] + ["## Do next", ""] + [f"{i}. {x}" for i, x in enumerate(m["next"], 1)] + [""]
    part = None
    for r in m["rows"]:
        if r["part"] != part:
            part = r["part"]
            out += ["", f"## {part}", "", "| What | Where | Gives or costs | How often | Open |", "|---|---|---|---|---|"]
        out.append(f"| {r['name']} | {r['where']} | {r['what']} | {r['when']} | {r.get('locked') or 'yes'} |")
    return "\n".join(out) + "\n"


def report(folder, lang):
    """What the web page shows; app.py lists the sections."""
    folder = Path(folder)
    m = load(folder)
    traits = m.get("traits", [])
    r = {"map": {k: m[k] for k in ("intro", "next", "rows")}, "wallet": list(m["wallet"].items()), "events": m["events"], "traits": traits}
    if (folder / "data/offers.json").exists():
        r["offers"] = shop.load(folder)
    p = folder / "data/characters.json"
    if p.exists():
        r |= {"chars": json.loads(p.read_text(encoding="utf-8")), "wishes": wishes.load(folder),
              "featured": [c for e in m["events"] for c in e.get("chars", [])]}
    return i18n.tr_fields(r, TEXT | {t["key"] for t in traits}, lang, i18n.KIT, folder)


def page(folder):
    """The whole of a simple game's page.py: answer one request of the web app."""
    q = json.loads(sys.stdin.read() or "{}")
    action = q.get("action", "report")
    if action == "wish" and (Path(folder) / "data/characters.json").exists():
        wishes.put(folder, str(q["name"]), q.get("level"))
    elif action != "report":  # nothing to record for this game: the server answers 404
        return
    json.dump(report(folder, q.get("lang", "en")), sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    for f in map(Path, sys.argv[1:]):
        (f / "MAP.md").write_text(markdown(f), encoding="utf-8")
        print(f / "MAP.md")
