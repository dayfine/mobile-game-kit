"""Watch someone play, without touching the game: save a picture and the words of each new page, to learn routes from.

From a game's folder, whose bot.py has the Bot:  python -m gamekit.play.watch [longest minutes] [stop after this many still seconds]
Writes runs/watch-<time>/NNN-HHMMSS.jpg and log.jsonl; a red mark that is on a page is logged with its nearest word.
"""
import json
import sys
import time

import cv2
import numpy as np

from ..screen import dots


def watch(b, minutes=20, still=120):
    out = b.HERE / "runs" / time.strftime("watch-%m%d-%H%M%S")
    out.mkdir(parents=True)
    end, moved, last, n = time.time() + minutes * 60, time.time(), None, 0
    with open(out / "log.jsonl", "a") as log:
        while time.time() < end and time.time() - moved < still:
            frame = b.dev.screenshot()
            tiny = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (36, 36), interpolation=cv2.INTER_AREA).astype(int)
            if last is None or np.abs(tiny - last).mean() > 6:
                last, moved, n = tiny, time.time(), n + 1
                b.see()
                name = f"{n:03d}-{time.strftime('%H%M%S')}.jpg"
                cv2.imwrite(str(out / name), cv2.resize(b.frame, None, fx=0.4, fy=0.4))
                log.write(json.dumps({"file": name, "marks": dots.named(b.frame, b.texts),
                                      "texts": [(t.text, t.x, t.y) for t in b.texts]}, ensure_ascii=False) + "\n")
                log.flush()
            time.sleep(1)
    print(out, n, "pages", time.strftime("%X"))


if __name__ == "__main__":
    sys.path.insert(0, "")
    from bot import Bot
    watch(Bot(looking=True), *map(float, sys.argv[1:]))
