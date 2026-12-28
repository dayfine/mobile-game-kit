"""Run records, the digest, the settings file and the Discord sender. Nothing is sent."""
import urllib.error
import urllib.request

import pytest

from gamekit.report import discord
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


def test_discord():
    sent, url = [], "https://example.test/SECRET"
    assert discord.send("x", "", lambda *a, **k: sent.append(a)) == "not set up" and not sent
    assert discord.send("y" * 3000, url, lambda q, timeout: sent.append(q)) == "sent" and len(sent[0].data) < 2000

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
