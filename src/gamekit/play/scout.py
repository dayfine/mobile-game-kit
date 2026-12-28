"""Record pages for a game's map, only looking: NAME=X,Y[;X,Y...] ... -> catalog/map/NAME.jpg + index.json

Each route starts at the main screen. X,Y taps a point, @word taps that text on the current page, < goes back, and any
other word taps the main screen's menu entry that matches it. +NAME=... continues from the current screen instead,
which is much faster. All taps use the purchase guard. The last screen of each route is saved.
"""
import json
import time

import cv2
import numpy as np

from .bot import Refused


LOST = "main screen not reached"


def follow(b, route, stay=False):
    if not stay and not b.home():
        return LOST
    for step in filter(None, route.split(";")):
        if step == "<":
            b.back()
        elif step[0].isdigit():
            b.tap(*map(int, step.split(",")), wait=0)
        else:
            t = b.find(step[1:]) if step[0] == "@" else b.sidebar(step)
            if not t:
                return f"'{step}' not on screen"
            b.tap(t.x, t.y, wait=0)
        b.settle()
    return None


def main(b, args, badges=lambda frame, texts: []):
    out = b.HERE / "catalog" / "map"
    out.mkdir(parents=True, exist_ok=True)
    index = out / "index.json"
    cat = json.loads(index.read_text()) if index.exists() else {}
    cells, path = [], ""
    b.see()
    for arg in args:
        name, route = arg.lstrip("+").split("=", 1)
        stay = arg[0] == "+"
        try:
            problem = follow(b, route, stay)
        except Refused as e:
            problem = str(e)
        path = f"{path};{route}" if stay else route
        words = [(t.text, t.x, t.y) for t in b.texts if len(t.text) > 1]
        print(f"## {name} [{route}] {problem or ''}\n{words}\nBADGES {badges(b.frame, b.texts)}", flush=True)
        h, w = b.frame.shape[:2]
        small = cv2.resize(b.frame, (1280, 720) if w > h else (720, 1280))
        cells.append(small)
        if not problem:
            cv2.imwrite(str(out / f"{name}.jpg"), small)
            cat[name] = dict(seen=time.strftime("%Y-%m-%d"), route=path, text=[w[0] for w in words])
            index.write_text(json.dumps(cat, ensure_ascii=False, indent=1))
        elif problem == LOST:                                     # every later route would fail the same way
            break
    if cells:
        (b.HERE / "frames").mkdir(exist_ok=True)
        size, across = cells[0].shape[1::-1], 2 if cells[0].shape[1] > cells[0].shape[0] else 4
        cells = [cv2.resize(c, size) for c in cells]
        cells += [np.zeros_like(cells[0])] * (-len(cells) % across)
        cv2.imwrite(str(b.HERE / "frames" / "ab.jpg"), np.vstack([np.hstack(cells[i:i + across]) for i in range(0, len(cells), across)]))
