"""Run records, the digest, the settings file and the Discord sender. Nothing is sent."""
import json
import urllib.error
import urllib.request

import pytest

from gamekit.report import discord
from gamekit.report.card import card, run_card
from gamekit.report.digest import digest
from gamekit.report.result import RUN, Result, load, record, status
from gamekit.settings import Settings
from gamekit.settings import load as load_settings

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

    c = run_card("Game", load(tmp_path, "one"), 0xFF0000)
    assert (c["title"], c["color"], c["footer"]["text"]) == ("Game", 0xFF0000, "2 of 3 tasks done in 1 min")
    assert [f["name"] for f in c["fields"]] == ["Rare pulls", "Needs a look", "Balances"] and c["fields"][2]["value"] == "gems 5 → 30"
    assert run_card("Game", [])["fields"][0]["name"] == "Needs a look"


def test_card_fits_discord():
    c = card("t" * 999, [("empty", ""), *[("h" * 999, "v" * 9999)] * 30], "f" * 9999, note="n" * 9999)
    assert len(c["title"]) <= 256 and all(len(f["value"]) <= 1024 and f["name"][0] == "h" for f in c["fields"])
    assert len(c["title"] + c["description"] + c["footer"]["text"] + "".join(f["name"] + f["value"] for f in c["fields"])) <= 6000


def test_discord():
    sent, url = [], "https://example.test/SECRET"
    assert discord.send("x", "", lambda *a, **k: sent.append(a)) == "not set up" and not sent
    assert discord.send("y" * 3000, url, lambda q, timeout: sent.append(q)) == "sent" and len(sent[0].data) < 2000
    assert discord.send(card("Game", [("a", "b")]), url, lambda q, timeout: sent.append(q)) == "sent"
    body = json.loads(sent[1].data)
    assert body["username"] == "Game" and body["embeds"][0]["fields"] == [{"name": "a", "value": "b"}] and "content" not in body

    def fail(q, timeout):
        raise urllib.error.HTTPError(q.full_url, 404, "gone", {}, None)

    assert discord.send("x", url, fail) == "failed (http 404)"
    assert "SECRET" not in discord.send("x", "SECRET", urllib.request.urlopen)  # not even when the address is wrong


def test_settings(tmp_path):
    f = tmp_path / "config.toml"
    assert load_settings(f) == Settings()
    f.write_text('discord_webhook = "https://example.test/SECRET"\n')
    assert load_settings(f).discord_webhook.endswith("SECRET") and "SECRET" not in repr(load_settings(f))
    f.write_text('discord_webhok = "x"\n')
    with pytest.raises(TypeError):
        load_settings(f)
