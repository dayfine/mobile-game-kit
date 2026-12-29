"""All your games in one page, on this Mac only: python -m gamekit.web.app FOLDER [--port 8765]

FOLDER/games.json lists the games: [{"id": "coin_farm", "name": {"en": "Coin Farm", "zh-TW": "金幣農場"}, "state": "runs once a day"}].
An id is the game's folder in FOLDER, in letters, digits and "_". FOLDER/zh-TW.json translates the states.

A game with a page.py gets its sections from there; the others show only their state. The server starts page.py for every
request, with the game's own .venv if it has one, so an edit shows at once and games cannot clash over module names. It
reads one JSON object from stdin:

    {"action": "report", "lang"}                    show the game
    {"action": "wish", "name", "level", "lang"}     the player wants this character: "must", "want", "skip" or ""
    {"action": "bought", "key", "on", "lang"}       the player marked an offer as bought

and prints the report as one JSON object, or nothing if it does not know the action. Every section is optional, and the page
hides what a game does not have: wallet, map, events, offers, chars with wishes, featured and traits (gamemap.py makes all of
these), and for games that work them out, buy, banners and routine; index.html shows the fields each one uses.
"""
import argparse
import json
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from gamekit.web import i18n


def games(root):
    return json.loads((root / "games.json").read_text(encoding="utf-8"))


def has_page(root, game):
    return (root / game / "page.py").exists()


def ask(root, game, **q):
    """Run the game's page.py; None if there is no such game or it has no page yet."""
    if game not in [g["id"] for g in games(root)] or not has_page(root, game):
        return None
    python = root / game / ".venv/bin/python"
    r = subprocess.run([str(python if python.exists() else sys.executable), "page.py"], cwd=root / game,
                       input=json.dumps(q), capture_output=True, text=True, timeout=30)
    if r.returncode:
        print(r.stderr, file=sys.stderr, flush=True)
        raise RuntimeError(f"{game}/page.py failed")
    return r.stdout.encode()


def menu(root, lang):
    """The games and the page's own text in this language."""
    i18n.load.cache_clear()  # translations edited since the server started
    p = i18n.KIT / f"{lang}.json"
    text = json.loads(p.read_text(encoding="utf-8")) if lang in i18n.LANGUAGES and p.exists() else {}
    rows = [{"id": g["id"], "name": g["name"].get(lang, g["name"]["en"]), "state": i18n.tr(g.get("state", ""), lang, i18n.KIT, root),
             "ready": has_page(root, g["id"])} for g in games(root)]
    return json.dumps({"games": rows, "text": text}, ensure_ascii=False).encode()


class Handler(BaseHTTPRequestHandler):
    def hosts(self):
        port = self.server.server_port
        return f"127.0.0.1:{port}", f"localhost:{port}"  # refuses other names that point here (DNS rebinding)

    def send(self, body, kind="application/json", code=200):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=86400" if kind == "image/jpeg" else "no-store")
        self.end_headers()
        self.wfile.write(body)

    def answer(self, game, **q):
        try:
            body = ask(self.server.root, game, **q)
        except (RuntimeError, subprocess.TimeoutExpired):
            return self.send(b"{}", code=500)
        self.send(body or b"{}", code=200 if body else 404)

    def do_GET(self):
        if self.headers.get("Host") not in self.hosts():
            return self.send(b"{}", code=403)
        u = urlsplit(self.path)
        lang = parse_qs(u.query).get("lang", ["en"])[0]
        if u.path == "/":
            return self.send((i18n.KIT / "index.html").read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/games":
            return self.send(menu(self.server.root, lang))
        if m := re.fullmatch(r"/api/report/(\w+)", u.path):
            return self.answer(m[1], action="report", lang=lang)
        if m := re.fullmatch(r"/portrait/(\w+)/(\w+)\.jpg", u.path):
            p = self.server.root / m[1] / "catalog/portraits" / f"{m[2]}.jpg"
            if p.exists():
                return self.send(p.read_bytes(), "image/jpeg")
        self.send(b"{}", code=404)

    def do_POST(self):
        # JSON only, from this page only: other websites open in the browser cannot write anything
        m = re.fullmatch(r"/api/(wish|bought)/(\w+)", self.path)
        host = self.headers.get("Host")
        if (not m or host not in self.hosts() or self.headers.get("Origin") != f"http://{host}"
                or self.headers.get("Content-Type") != "application/json"):
            return self.send(b"{}", code=403)
        try:
            d = json.loads(self.rfile.read(max(0, min(int(self.headers.get("Content-Length", 0)), 10000))))
            q = {k: d[k] for k in ("name", "level", "key", "on", "lang") if k in d}
        except (ValueError, TypeError):
            return self.send(b"{}", code=400)
        with self.server.writing:
            self.answer(m[2], action=m[1], **q)

    def log_message(self, *a):
        pass


def server(root, port=8765):
    s = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    s.root, s.writing = Path(root).resolve(), threading.Lock()
    games(s.root)  # fail now, not on the first click
    return s


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="python -m gamekit.web.app")
    a.add_argument("folder")
    a.add_argument("--port", type=int, default=8765)
    a = a.parse_args()
    s = server(a.folder, a.port)
    print(f"http://127.0.0.1:{s.server_port}", flush=True)
    s.serve_forever()
