"""What a game's shop sells and whether it is worth it, from <game folder>/data/offers.json:

{"checked": "2026-01-31", "money": {"unit": "gems", "usd_per_unit": 0.01}, "pull": {"units": 300, "items": {"ticket": 1}},
 "worth": {"ticket": 300}, "assumed": ["ticket"],
 "offers": [{"name", "page", "price": "free" | "$4.99" | "880 gems", "items": {item: count}, "limit", "ends", "note"}]}

A unit is the game's premium currency at its normal bulk price, so a ratio of 2 means twice what plain currency would give.
Many games double the first purchase of currency, so that is the bar for "good value". Items with no known price count as
nothing and are listed, so a verdict can only be too low. "assumed" names the items whose worth is a guess.

`python -m gamekit.web.offers FOLDER` prints the list, best first.
"""
import json
import re
from pathlib import Path

GOOD, FAIR = 2, 0.95
ORDER = ("take it", "good value", "fair", "cannot price", "poor value")


def price(o, book):
    unit, usd = book["money"]["unit"], book["money"]["usd_per_unit"]
    worth = {unit: 1, **book["worth"]}
    known = sum(n * worth[i] for i, n in o["items"].items() if i in worth)
    unpriced = [f"{i} x{n:,}" for i, n in o["items"].items() if i not in worth]
    if o["price"] == "free":
        cost = 0
    elif m := re.fullmatch(r"\$([\d,]+(?:\.\d+)?)", o["price"]):
        cost = float(m[1].replace(",", ""))
    elif m := re.fullmatch(rf"([\d,]+) {re.escape(unit)}", o["price"]):
        cost = int(m[1].replace(",", "")) * usd
    else:
        raise ValueError(f"unknown price in {o}")
    ratio = known * usd / cost if cost else None
    pulls = o["items"].get(unit, 0) / book["pull"]["units"] + sum(o["items"].get(i, 0) * k for i, k in book["pull"]["items"].items())
    verdict = ("take it" if not cost else "good value" if ratio >= GOOD else "fair" if ratio >= FAIR else
               "cannot price" if unpriced else "poor value")
    return {"name": o["name"], "page": o["page"], "price": o["price"], "limit": o.get("limit", ""),
            "ends": f"about {o['ends']}" if o.get("ends") else "",
            "worth_usd": round(known * usd, 2) if known else None, "ratio": round(ratio, 2) if ratio else None,
            "usd_per_pull": round(cost / pulls, 2) if cost and pulls else None, "pulls": round(pulls, 1),
            "verdict": verdict, "code": verdict, "unpriced": unpriced,
            "assumed": [i for i in o["items"] if i in book.get("assumed", ())], "note": o.get("note", ""), "seen": [[book["checked"]]]}


def load(folder):
    book = json.loads((Path(folder) / "data/offers.json").read_text(encoding="utf-8"))
    return sorted((price(o, book) for o in book["offers"]), key=lambda o: (ORDER.index(o["verdict"]), -(o["ratio"] or 0)))


def pulls_needed(rate, pity, share, misses=1):
    """(average, worst) pulls for a featured character: pity guarantees a top pull, and after `misses` others the next one is the target.

    `rate` is the chance of a top pull, `share` the part of those that is the target. Assumes a flat rate until pity, so the
    true average may be a little lower.
    """
    one = (1 - (1 - rate) ** pity) / rate
    return round(one * sum((1 - share) ** k for k in range(misses + 1))), pity * (misses + 1)


if __name__ == "__main__":
    import sys
    for o in load(sys.argv[1]):
        print(f"{o['verdict']:12} {o['ratio'] or '-':>5}  {o['price']:>10} worth ${o['worth_usd'] or 0:<7} "
              f"per pull {o['usd_per_pull'] or '-':<6} {o['name']}  {', '.join(o['unpriced'])}")
