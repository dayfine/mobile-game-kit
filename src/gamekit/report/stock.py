"""What is in stock: balances of one or more accounts, what changed since last time, and how many pulls they pay for."""
from datetime import date
from pathlib import Path


def amount(now, before=None, cost=0, word="pulls"):
    """amount(124, 100, 12, "packs") -> "124 (+24) = 10 packs"."""
    change = f" ({now - before:+,})" if before is not None and before != now else ""
    return f"{now:,}{change}" + (f" = {now // cost:,} {word}" if cost else "")


def by_account(key, scans, cost=0, word="pulls"):
    """One line per account that has the balance `key`. scans: {account: [older balances, ..., newest balances]}."""
    out = []
    for account, seen in sorted(scans.items()):
        if (now := seen[-1].get(key)) is not None:
            out.append(f"{account}: {amount(now, seen[-2].get(key) if len(seen) > 1 else None, cost, word)}")
    return "\n".join(out)


def weekly(stamp, post, today=None):
    """Call post() at the first run of each calendar week and return what it said; None when this week is done.

    stamp: a file that remembers the week. Only "sent" counts, so a failed post is tried again at the next run."""
    stamp, week = Path(stamp), "{0}-W{1:02}".format(*(today or date.today()).isocalendar())
    if stamp.exists() and stamp.read_text() == week:
        return None
    said = post()
    if said == "sent":
        stamp.write_text(week)
    return said
