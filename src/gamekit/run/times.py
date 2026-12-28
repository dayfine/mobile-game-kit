"""Where a routine spends its time: python -m gamekit.run.times FOLDER [DAYS], slowest first. Reads FOLDER/times.csv."""
import csv
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path


def summary(rows, days=7, now=None):
    """[(task, seconds a day, times run, average, longest)], the most expensive first."""
    since = (now or datetime.now()) - timedelta(days=days)
    rows = [(datetime.fromisoformat(r["time"]), r["task"], int(r["seconds"])) for r in rows]
    rows = [r for r in rows if r[0] >= since]
    span = len({r[0].date() for r in rows}) or 1
    by = defaultdict(list)
    for _, task, s in rows:
        by[task].append(s)
    return sorted(((t, sum(v) / span, len(v), sum(v) / len(v), max(v)) for t, v in by.items()), key=lambda r: -r[1])


if __name__ == "__main__":
    path = Path(sys.argv[1]) / "times.csv"
    if not path.exists():
        sys.exit(f"nothing timed yet: {path}")
    out = summary(csv.DictReader(path.open()), int(sys.argv[2]) if len(sys.argv) > 2 else 7)
    print(f"{'task':16}{'s/day':>7}{'runs':>6}{'avg':>6}{'max':>6}")
    for task, day, n, avg, top in out:
        print(f"{task:16}{day:7.0f}{n:6}{avg:6.0f}{top:6}")
    print(f"{'total':16}{sum(r[1] for r in out):7.0f}")
