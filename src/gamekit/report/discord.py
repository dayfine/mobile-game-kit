"""Post a run's digest to a Discord channel, if one is set up: `python -m gamekit.report.discord TEXT` posts a line by hand.

The webhook URL is the first line of ~/.config/gamekit/discord-webhook (chmod 600), or of the file
named by GAMEKIT_DISCORD_WEBHOOK_FILE. It is a secret: it is never printed or logged. No file means nothing is sent.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

LIMIT = 1900  # Discord takes 2,000 characters


def webhook():
    path = Path(os.environ.get("GAMEKIT_DISCORD_WEBHOOK_FILE") or Path.home() / ".config/gamekit/discord-webhook")
    url = (path.read_text().splitlines() or [""])[0].strip() if path.is_file() else ""
    return url if url.startswith("https://") else ""


def send(text, opener=urllib.request.urlopen):
    """Returns "sent", "not set up" or "failed (why)"; never raises, and never says the URL."""
    url = webhook()
    if not url:
        return "not set up"
    body = json.dumps({"content": text[:LIMIT], "allowed_mentions": {"parse": []}}).encode()
    try:
        # Discord refuses Python's own User-Agent
        opener(urllib.request.Request(url, body, {"Content-Type": "application/json", "User-Agent": "gamekit/0.1"}), timeout=10)
        return "sent"
    except urllib.error.HTTPError as e:
        return f"failed (http {e.code})"
    except Exception as e:
        return f"failed ({type(e).__name__})"


if __name__ == "__main__":
    print(send(" ".join(sys.argv[1:]) or "test"))
