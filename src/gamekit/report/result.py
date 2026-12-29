"""What a run did: one record per task, appended to runs.jsonl in the game's folder.

A task returns a sentence, or Result(sentence, rare=[...], new=[...]) when it has facts worth reporting.
Each is stored under the id of its run. digest.py reads only that file, so anything that shows results needs to
know nothing about a game.
"""
import json
import os
import time
from pathlib import Path

RUN = "GAMEKIT_RUN"  # environment variable: the id shared by every step of one unattended run
FAILED = ("not found", "no reward popup")  # words of a result that did not work; tried again at the next run
WAITING = ("waiting",)                     # nothing wrong, only too early; tried again too


class Result(str):
    """A task's sentence plus facts. rare and new are lists of {"name", "rarity"}."""
    def __new__(cls, text, **facts):
        self = super().__new__(cls, text)
        self.facts = {k: v for k, v in facts.items() if v}
        return self


def status(text):
    return "failed" if any(w in text for w in FAILED) else "waiting" if any(w in text for w in WAITING) else "done"


def record(here, task, state, text, seconds=0, holdings=None, shots=None, before=None):
    """holdings, before: balances after and before the task. state: done, waiting, failed, refused (a tap was blocked), yielded (a person took over) or stopped (premium currency went down)."""
    row = dict(run=os.environ.get(RUN) or "by-hand", time=time.strftime("%Y-%m-%d %H:%M:%S"), task=task, state=state,
               text=str(text), seconds=round(seconds), facts=getattr(text, "facts", {}), before=before, holdings=holdings, shots=shots)
    with (Path(here) / "runs.jsonl").open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load(here, run):
    path = Path(here) / "runs.jsonl"
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()] if path.exists() else []
    return [r for r in rows if r["run"] == run]
