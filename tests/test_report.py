"""Run records, the digest and the Discord sender. Nothing is sent."""
import urllib.error

from gamekit.report import discord
from gamekit.report.digest import digest
from gamekit.report.result import RUN, Result, load, record, status

pulls = Result("pulled 10", rare=[{"name": "A", "rarity": "UR"}], new=[])


def test_result():
    assert [status(t) for t in ("claimed", "page not found", "waiting for tickets")] == ["done", "failed", "waiting"]
    assert pulls == "pulled 10" and pulls.facts == {"rare": [{"name": "A", "rarity": "UR"}]}


def test_digest(tmp_path, monkeypatch):
    monkeypatch.setenv(RUN, "one")
    record(tmp_path, "mail", "failed", "page not found", 5, {"gems": 10}, before={"gems": 5})
    record(tmp_path, "mail", "done", "claimed", 5, {"gems": 10})
    record(tmp_path, "pulls", "done", pulls, 50, {"gems": 30})
    record(tmp_path, "shop", "refused", "near 'buy'", 1)
    monkeypatch.setenv(RUN, "two")
    record(tmp_path, "mail", "done", "claimed")
    text = digest("Game", load(tmp_path, "one"))
    lines = text.split("\n")
    assert lines[1] == "Rare pulls: A (UR)" and lines[2].startswith("Needs a look: shop refused") and "mail" not in text, text
    assert lines[3] == "2 of 3 tasks done in 1 min; gems 5 → 30", text
    assert len(load(tmp_path, "two")) == 1 and digest("Game", []) == ""


def test_discord(tmp_path, monkeypatch):
    hook = tmp_path / "hook"
    monkeypatch.setenv("GAMEKIT_DISCORD_WEBHOOK_FILE", str(hook))
    sent = []
    assert discord.send("x", lambda *a, **k: sent.append(a)) == "not set up" and not sent
    hook.write_text("https://example.test/SECRET\n")
    assert discord.send("y" * 3000, lambda q, timeout: sent.append(q)) == "sent" and len(sent[0].data) < 2000

    def fail(q, timeout):
        raise urllib.error.HTTPError(q.full_url, 404, "gone", {}, None)

    assert discord.send("x", fail) == "failed (http 404)"
