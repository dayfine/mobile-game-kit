"""A read-only copy of the web app as plain files, for a private web page: python -m gamekit.web.publish FOLDER OUT

OUT gets every game's data and pictures as of now. The copy cannot save choices and changes only when it is made again. It
holds what you own and want, so think about who can open it. --head adds HTML to the page's head. Needs the `web` extra.
"""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from gamekit.web import app, i18n

COLS, ROWS, W, H = 8, 5, 200, 250  # pictures per sheet, as index.html expects, and the size of each


def sheets(out, root, game, chars):
    """Hundreds of pictures are too many files, so they go on sheets, owned characters first. The pictures' names, in order."""
    from PIL import Image, ImageOps
    names = dict.fromkeys(c["portrait"] for c in sorted(chars, key=lambda c: not c["owned"]) if c.get("portrait"))
    pics = {n: p for n in names if (p := root / game / "catalog/portraits" / f"{n}.jpg").exists()}
    keys = list(pics)
    for n in range(0, len(keys), COLS * ROWS):
        sheet = Image.new("RGB", (COLS * W, ROWS * H))
        for i, k in enumerate(keys[n:n + COLS * ROWS]):
            with Image.open(pics[k]) as im:
                sheet.paste(ImageOps.fit(im.convert("RGB"), (W, H), centering=(0.5, 0)), (i % COLS * W, i // COLS * H))
        sheet.save(out / f"{game}-{n // (COLS * ROWS)}.jpg", quality=80)
    return keys


def publish(root, out, head=""):
    root, out = Path(root).resolve(), Path(out).resolve()
    if out.exists() and any(out.iterdir()) and not (out / "data").exists():
        raise SystemExit(f"{out} holds something else")
    (out / "data").mkdir(parents=True, exist_ok=True)
    html = (i18n.KIT / "index.html").read_text(encoding="utf-8")
    for old, new in ("const COPY='';", f"const COPY='{time.strftime('%Y-%m-%d %H:%M')}';"), ("</title>", "</title>" + head):
        assert html.count(old) == 1, old
        html = html.replace(old, new)
    (out / "index.html").write_text(html, encoding="utf-8")
    ready = [g["id"] for g in app.games(root) if app.has_page(root, g["id"])]
    for lang in i18n.LANGUAGES:
        (out / "data" / f"games.{lang}.json").write_bytes(app.menu(root, lang))
    todo = [(g, lang) for g in ready for lang in i18n.LANGUAGES]
    with ThreadPoolExecutor(3) as pool:
        reports = dict(zip(todo, pool.map(lambda x: json.loads(app.ask(root, x[0], action="report", lang=x[1])), todo)))
    for g in ready:
        pics = sheets(out, root, g, reports[g, i18n.LANGUAGES[0]].get("chars") or [])
        for lang in i18n.LANGUAGES:
            text = json.dumps({**reports[g, lang], "pics": pics}, ensure_ascii=False)
            (out / "data" / f"{g}.{lang}.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="python -m gamekit.web.publish")
    a.add_argument("folder")
    a.add_argument("out")
    a.add_argument("--head", default="")
    a = a.parse_args()
    publish(a.folder, a.out, a.head)
    print(sum(1 for f in Path(a.out).rglob("*") if f.is_file()), "files in", a.out)
