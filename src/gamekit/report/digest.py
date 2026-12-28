"""One short digest of a whole run, from the records result.py keeps."""


def digest(game, rows):
    """The run in a few lines: pulls first, then what needs a person, then totals. "" when nothing ran."""
    if not rows:
        return ""
    last = {r["task"]: r for r in rows}  # a task tried twice counts as its last try
    out = []
    for key, title in (("rare", "Rare pulls"), ("new", "New characters")):
        got = [c for r in rows for c in r["facts"].get(key, [])]
        if got:
            out.append(f"{title}: " + ", ".join(f"{c['name']} ({c['rarity']})" for c in got))
    bad = [r for r in last.values() if r["state"] in ("failed", "refused", "stopped")]
    if bad:
        out.append("Needs a look: " + "; ".join(f"{r['task']} {r['state']}: {r['text'][:80]}" for r in bad))
    held = [h for r in rows for h in (r.get("before"), r["holdings"]) if h]
    change = [f"{k} {held[0].get(k)} → {v}" if held[0].get(k) != v else f"{k} {v}" for k, v in held[-1].items() if v is not None] if held else []
    done = sum(r["state"] == "done" for r in last.values())
    out.append(f"{done} of {len(last)} tasks done in {sum(r['seconds'] for r in rows) / 60:.0f} min" + (f"; {', '.join(change)}" if change else ""))
    return f"**{game}**\n" + "\n".join(out)
