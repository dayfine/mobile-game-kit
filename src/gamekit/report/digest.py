"""What matters in a whole run, from the records result.py keeps: digest() as a few lines of text, card.py as a card."""


def blocks(rows):
    """[(heading, [line, ...])]: pulls first, then what needs a person. A heading with nothing under it is left out."""
    out = []
    for key, title in (("rare", "Rare pulls"), ("new", "New characters")):
        got = [c for r in rows for c in r["facts"].get(key, [])]
        out.append((title, [f"{c['name']} ({c['rarity']})" for c in got]))
    bad = [r for r in last_tries(rows) if r["state"] in ("failed", "refused", "stopped")]
    out.append(("Needs a look", [f"{r['task']} {r['state']}: {r['text'][:80]}" for r in bad]))
    out.append(("Stopped early", [f"{r['text']} ({r['task']})" for r in rows if r["state"] == "yielded"]))
    return [b for b in out if b[1]]


def last_tries(rows):
    return list({r["task"]: r for r in rows}.values())  # a task tried twice counts as its last try


def totals(rows, pulls=None):
    """("2 of 3 tasks done in 1 min", ["gems 5 → 30", "gold 7"]); pulls as in card.py adds "= 2 pulls" to a balance."""
    held = [h for r in rows for h in (r.get("before"), r["holdings"]) if h]
    change = [f"{k} {held[0].get(k)} → {v}" if held[0].get(k) != v else f"{k} {v}" for k, v in held[-1].items() if v is not None] if held else []
    for i, (k, v) in enumerate((k, v) for k, v in (held[-1].items() if held else ()) if v is not None):
        if k in (pulls or {}):
            cost, word = pulls[k]
            change[i] += f" = {v // cost} {word}"
    last = [r for r in last_tries(rows) if r["state"] != "yielded"]
    return f"{sum(r['state'] == 'done' for r in last)} of {len(last)} tasks done in {sum(r['seconds'] for r in rows) / 60:.0f} min", change


def digest(game, rows):
    """The run in a few lines: pulls first, then what needs a person, then totals. "" when nothing ran."""
    if not rows:
        return ""
    done, change = totals(rows)
    out = [f"{head}: " + ("; " if head == "Needs a look" else ", ").join(lines) for head, lines in blocks(rows)]
    return "\n".join([f"**{game}**", *out, done + (f"; {', '.join(change)}" if change else "")])
