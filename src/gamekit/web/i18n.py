"""Translate finished English text for display, so the code that decides things stays in one language.

A dictionary is <folder>/<lang>.json, {English: translation}. A key may hold placeholders: {n...} takes a number, any other
name takes text, which is translated in turn, so "daily x{n}" covers every such limit. Text with no entry stays as it is.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

LANGUAGES = ("en", "zh-TW")
KIT = Path(__file__).resolve().parent  # the web page's own words; pass it before the game's folder
PLACEHOLDER = {"n": r"[0-9][0-9,.]*", "x": r"(?![0-9][0-9,.]* ).+?"}  # by first letter; {x} never starts with a count


@lru_cache
def load(lang, *folders):
    """(exact, patterns) from every folder's dictionary, later folders winning."""
    exact, patterns = {}, []
    for f in folders:
        p = Path(f) / f"{lang}.json"
        if lang in LANGUAGES and p.exists():
            exact.update(json.loads(p.read_text(encoding="utf-8")))
    for k in [k for k in exact if re.search(r"\{\w+\}", k)]:
        parts = re.split(r"\{(\w+)\}", k)
        rx = "".join(re.escape(x) if i % 2 == 0 else f"(?P<{x}>{PLACEHOLDER.get(x[0], '.+?')})" for i, x in enumerate(parts))
        patterns.append((len("".join(parts[::2])), re.compile(rx, re.S), exact.pop(k)))
    return exact, sorted(patterns, key=lambda p: -p[0])  # most literal text first


def tr(text, lang, *folders):
    exact, patterns = load(lang, *folders)
    if not isinstance(text, str) or text in exact:
        return exact.get(text, text)
    for _, rx, out in patterns:
        if m := rx.fullmatch(text):
            return out.format(**{k: tr(v, lang, *folders) for k, v in m.groupdict().items()})
    return text


def tr_fields(data, keys, lang, *folders):
    """Translate the values of `keys` anywhere in nested data. Names stay as they are: other data refers to them."""
    def one(v):
        return [tr(x, lang, *folders) for x in v] if isinstance(v, list) else tr(v, lang, *folders)
    if isinstance(data, list):
        return [tr_fields(x, keys, lang, *folders) for x in data]
    if not isinstance(data, dict):
        return data
    return {k: one(v) if k in keys else tr_fields(v, keys, lang, *folders) for k, v in data.items()}
