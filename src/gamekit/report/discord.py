"""Post a line of text or a card to a Discord channel, if one is set up: `python -m gamekit.report.discord TEXT` posts a line by hand.

The channel's webhook URL is the setting discord_webhook. Without it nothing is sent. It is never printed or logged.
All games share the channel: a card is posted under its title, the game's name, so notifications say which game it is.
"""
import json
import sys
import urllib.error
import urllib.request
import uuid

from ..settings import SETTINGS

LIMIT = 1900  # Discord takes 2,000 characters


def send(post, url=SETTINGS.discord_webhook, opener=urllib.request.urlopen, pictures=()):
    """post: text, or a card from card.py; pictures: JPEGs as bytes, shown under the card. Returns "sent", "not set up" or "failed (why)"; never raises, and never says the URL."""
    if not url:
        return "not set up"
    what = {"content": post[:LIMIT]} if isinstance(post, str) else {"username": post["title"][:80], "embeds": [post]}
    kind = "application/json"
    if pictures and "embeds" in what:
        image = [{"image": {"url": f"attachment://{i}.jpg"}} for i in range(len(pictures))]
        what["embeds"] = [{**post, **image[0]}, *({"color": post["color"], **i} for i in image[1:])]
    body = json.dumps({**what, "allowed_mentions": {"parse": []}}).encode()
    if pictures and "embeds" in what:
        body, kind = form(body, pictures)
    try:
        # Discord refuses Python's own User-Agent
        opener(urllib.request.Request(url, body, {"Content-Type": kind, "User-Agent": "gamekit/0.1"}), timeout=30)
        return "sent"
    except urllib.error.HTTPError as e:
        return f"failed (http {e.code})"
    except Exception as e:
        return f"failed ({type(e).__name__})"


def form(body, pictures):
    """The post and its files as one multipart form: (bytes, content type)."""
    mark = uuid.uuid4().hex
    parts = [('name="payload_json"', "application/json", body)]
    parts += [(f'name="files[{i}]"; filename="{i}.jpg"', "image/jpeg", p) for i, p in enumerate(pictures)]
    out = b"".join(f"--{mark}\r\nContent-Disposition: form-data; {head}\r\nContent-Type: {kind}\r\n\r\n".encode() + data + b"\r\n" for head, kind, data in parts)
    return out + f"--{mark}--\r\n".encode(), f"multipart/form-data; boundary={mark}"


if __name__ == "__main__":
    print(send(" ".join(sys.argv[1:]) or "test"))
