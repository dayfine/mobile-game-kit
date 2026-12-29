import json

import pytest

from gamekit.web import offers

BOOK = {"checked": "2026-01-31", "money": {"unit": "gems", "usd_per_unit": 0.01}, "pull": {"units": 100, "items": {"ticket": 1}},
        "worth": {"ticket": 100}, "assumed": ["ticket"]}


def price(cost, **items):
    return offers.price({"name": "x", "page": "", "price": cost, "items": items}, BOOK)


@pytest.mark.parametrize("cost, items, verdict", [
    ("free", {"gems": 10}, "take it"),
    ("$1.00", {"gems": 200}, "good value"),
    ("$1.00", {"gems": 100}, "fair"),
    ("$1.00", {"gems": 50}, "poor value"),
    ("$1.00", {"gems": 50, "seed": 1}, "cannot price"),
    ("$1,000.00", {"gems": 100_000}, "fair"),
])
def test_verdict(cost, items, verdict):
    assert price(cost, **items)["verdict"] == verdict


def test_prices_in_currency_and_per_pull():
    assert price("1,000 gems", ticket=20)["ratio"] == 2
    assert price("$2.00", gems=100, ticket=1)["usd_per_pull"] == 1


def test_says_what_it_does_not_know():
    o = price("$1.00", ticket=1, seed=1200)
    assert o["unpriced"] == ["seed x1,200"] and o["assumed"] == ["ticket"]


@pytest.mark.parametrize("cost", ["5 dollars", "10 coins"])
def test_an_unknown_price_is_an_error(cost):
    with pytest.raises(ValueError):
        price(cost, gems=1)


def test_best_offer_first(tmp_path):
    (tmp_path / "data").mkdir()
    rows = [{"name": n, "page": "", "price": p, "items": {"gems": g}} for n, p, g in
            (("poor", "$1.00", 1), ("good", "$1.00", 300), ("better", "$1.00", 400), ("gift", "free", 1))]
    (tmp_path / "data/offers.json").write_text(json.dumps({**BOOK, "offers": rows}))
    assert [o["name"] for o in offers.load(tmp_path)] == ["gift", "better", "good", "poor"]


def test_pulls_needed():
    assert offers.pulls_needed(1, 1, 1, misses=0) == (1, 1)
    average, worst = offers.pulls_needed(0.02, 60, 0.5)
    assert worst == 120 and 50 < average < 75
