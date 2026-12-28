"""Post a run's digest to a Discord channel, if one is set up: `python -m gamekit.report.discord TEXT` posts a line by hand.

The channel's webhook URL is the setting discord_webhook. Without it nothing is sent. It is never printed or logged.
"""
import json
import sys
import urllib.error
import urllib.request

from ..settings import SETTINGS

LIMIT = 1900  # Discord takes 2,000 characters


def send(text, url=SETTINGS.discord_webhook, opener=urllib.request.urlopen):
    """Returns "sent", "not set up" or "failed (why)"; never raises, and never says the URL."""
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
