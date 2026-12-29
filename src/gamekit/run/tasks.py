"""Run every routine task that is due: a game's script [--all] [--list] [--only TASK...] [--skip TASK...]

A game registers its tasks with `TASKS, task = tasks.registry()` and calls main(Bot, TASKS, timezone of its day).
What succeeded is remembered in the game's state.json. A refused tap quarantines its task until someone looks at it;
premium currency going down stops the whole run, and so does a person who starts using the game.
"""
import argparse
import csv
import json
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone

from ..device.guard import TakenOver
from ..play.bot import Refused, Spent
from ..report import result as report


def registry():
    tasks = {}

    def task(name, hours=None, daily=False):
        """hours: due again after N hours. daily: once per game day (every task is due again on a new day)."""
        def add(fn):
            tasks[name] = dict(run=fn, hours=hours, daily=daily)
            return fn
        return add
    return tasks, task


def due(spec, last, offset, now=None):
    """offset: hours from UTC at which the game's day starts at 00:00."""
    now = now or time.time()
    day = lambda ts: datetime.fromtimestamp(ts, timezone(timedelta(hours=offset))).date()
    return not last or day(last) != day(now) or bool(spec["hours"] and now - last >= spec["hours"] * 3600)


def note_time(here, task, seconds, result):
    """times.csv: how long each task took (`python -m gamekit.run.times FOLDER` sums it up)."""
    path = here / "times.csv"
    fresh = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if fresh:
            w.writerow(["time", "task", "seconds", "result"])
        w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), task, round(seconds), result[:80]])


def main(Bot, tasks, offset, argv=None):
    try:
        run(Bot, tasks, offset, argv)
    except TakenOver as e:
        sys.exit(f"STOP: {e}")


def run(Bot, tasks, offset, argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--skip", nargs="*", default=[])
    a = ap.parse_args(argv)
    unknown = [n for n in (a.only or []) + a.skip if n not in tasks]
    if unknown:
        ap.error(f"no such task: {', '.join(unknown)} (there are: {', '.join(tasks)})")
    path = Bot.HERE / "state.json"
    state = json.loads(path.read_text()) if path.exists() else {}
    save = lambda: path.write_text(json.dumps(state, indent=1))
    todo = [n for n, s in tasks.items() if (n in a.only if a.only else a.all or due(s, state.get(n), offset))]
    todo = [n for n in todo if n not in a.skip and (a.only or n not in state.get("blocked", {}))]
    if a.list or not todo:
        return print("due:", ", ".join(todo) or "nothing")
    b = Bot()
    if not b.home():
        sys.exit("cannot reach the lobby")
    before = b.holdings()
    print("start", before, flush=True)
    for n in todo:
        began, result, had = time.time(), "stopped", before
        try:
            result = tasks[n]["run"](b)
            before = b.record(n, before) or before
        except Spent as e:
            report.record(b.HERE, n, "stopped", str(e), time.time() - began, None, b.log_dir.name)
            state["blocked"] = {**state.get("blocked", {}), n: str(e)}
            save()
            sys.exit(f"STOP {n}: {e}")
        except TakenOver as e:
            report.record(b.HERE, n, "yielded", str(e), time.time() - began, None, b.log_dir.name)
            raise
        except Refused as e:
            b.see()
            t = b.find(b.CANCEL)
            if t:
                b.dev.tap(t.x, t.y)
            state["blocked"] = {**state.get("blocked", {}), n: str(e)}
            save()
            report.record(b.HERE, n, "refused", str(e), time.time() - began, None, b.log_dir.name)
            print(f"{n}: QUARANTINED, {e} (see {b.log_dir.name})", flush=True)
            b.record(n, before)
            continue
        except Exception:
            traceback.print_exc(limit=2)
            result = "not found (error)"
        finally:
            note_time(b.HERE, n, time.time() - began, result)
        print(f"{n}: {result}  {before} {time.time() - began:.0f}s", flush=True)
        verdict = report.status(result)
        report.record(b.HERE, n, verdict, result, time.time() - began, before, b.log_dir.name, had)
        if verdict == "done":
            state[n] = time.time()
            save()
