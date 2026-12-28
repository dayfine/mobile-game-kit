"""Coin Farm's daily chores. A task returns one sentence; "not found" in it means try again next time."""
from gamekit.report.result import Result
from gamekit.run import tasks

TASKS, task = tasks.registry()


@task("mail", daily=True)
def mail(b):
    if not b.tap_text("^Mail$") or not b.wait("^Claim all$") or not b.tap_text("^Claim all$"):
        return "mail not found"
    return "claimed the mail"


@task("harvest", hours=4)
def harvest(b):
    if not b.tap_text("^Field$") or not b.wait("^Harvest$") or not b.tap_text("^Harvest$"):
        return "field not found"
    b.see()
    new = b.find("^New: ")
    return Result("harvested", new=[{"name": new.text[5:], "rarity": "rare"}] if new else [])
