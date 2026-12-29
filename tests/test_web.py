"""The web app with the example game: its data, its own words, and that only its own page may use it."""
import json
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from gamekit.web import app, gamemap, i18n, publish, wishes

EXAMPLES = Path(__file__).parent.parent / "examples"
JSON = "application/json"


@pytest.fixture
def root(tmp_path):
    shutil.copytree(EXAMPLES, tmp_path / "games", ignore=shutil.ignore_patterns("wishlist.json*", "catalog", "__pycache__", ".venv"))
    i18n.load.cache_clear()
    return tmp_path / "games"


@pytest.fixture
def call(root):
    s = app.server(root, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def call(path, data=None, **headers):
        headers = {k.replace("_", "-"): v.replace("SELF", f"http://127.0.0.1:{s.server_port}") for k, v in headers.items()}
        r = urllib.request.Request(f"http://127.0.0.1:{s.server_port}{path}", None if data is None else json.dumps(data).encode(), headers)
        try:
            with urllib.request.urlopen(r, timeout=20) as f:
                return f.status, f.read()
        except urllib.error.HTTPError as e:
            return e.code, b""
    yield call
    s.shutdown()
    s.server_close()


def test_menu_and_report_in_both_languages(call):
    games = json.loads(call("/api/games?lang=zh-TW")[1])["games"]
    assert [(g["name"], g["state"], g["ready"]) for g in games] == [("金幣農場", "每天執行一次", True), ("Rice Town", "尚未開始", False)]
    en, zh = (json.loads(call(f"/api/report/coin_farm?lang={x}")[1]) for x in ("en", "zh-TW"))
    assert en["offers"][0]["verdict"] == "take it" and zh["offers"][0]["verdict"] == "免費，直接拿"
    assert [r["part"] for r in zh["map"]["rows"]] == ["挑戰", "商品", "免費收益", "免費收益"]
    assert [r["locked"] for r in zh["map"]["rows"] if r.get("locked")] == ["農場 5 級"]
    assert zh["traits"][0]["text"] == "{x} 級" and zh["chars"][0]["soil"] == "黏土"
    assert [c["name"] for c in zh["chars"]] == [c["name"] for c in en["chars"]]  # names are the wishlist's keys


def test_the_page_records_a_wish(call, root):
    wish = {"name": "Blue corn", "level": "must"}
    status, body = call("/api/wish/coin_farm", wish, Content_Type=JSON, Origin="SELF")
    assert status == 200 and json.loads(body)["wishes"] == wishes.load(root / "coin_farm") == {"Blue corn": "must"}
    assert call("/api/bought/coin_farm", {"key": "x", "on": True}, Content_Type=JSON, Origin="SELF")[0] == 404


def test_refuses_other_websites(call, root):
    wish = {"name": "Blue corn", "level": "must"}
    assert call("/api/games", Host="evil.example")[0] == 403
    assert call("/api/wish/coin_farm", wish, Content_Type=JSON, Origin="http://evil.example")[0] == 403
    assert call("/api/wish/coin_farm", wish, Content_Type="text/plain", Origin="SELF")[0] == 403
    assert not wishes.load(root / "coin_farm")


def test_serves_only_listed_games_and_portraits(call, root):
    (root / "coin_farm/catalog/portraits").mkdir(parents=True)
    (root / "coin_farm/catalog/portraits/red_bean.jpg").write_bytes(b"picture")
    assert call("/portrait/coin_farm/red_bean.jpg") == (200, b"picture")
    (root / "other").mkdir()
    (root / "other/page.py").write_text("print('{}')")
    for path in ("/api/report/other", "/api/report/rice_town", "/portrait/coin_farm/..%2fx.jpg", "/games.json"):
        assert call(path)[0] == 404, path


def test_a_broken_page_is_an_error_not_a_crash(call, root):
    (root / "coin_farm/page.py").write_text("raise SystemExit(1)")
    assert call("/api/report/coin_farm")[0] == 500
    assert call("/api/games")[0] == 200


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_the_page_script_parses(tmp_path):
    (tmp_path / "page.js").write_text((i18n.KIT / "index.html").read_text(encoding="utf-8").split("<script>")[1].split("</script>")[0], encoding="utf-8")
    assert subprocess.run(["node", "--check", tmp_path / "page.js"], capture_output=True, text=True).stderr == ""


def test_every_text_on_the_page_has_a_translation():
    page = (i18n.KIT / "index.html").read_text(encoding="utf-8")
    words = json.loads((i18n.KIT / "zh-TW.json").read_text(encoding="utf-8"))
    used = {w for rx in (r"\bt\('([^']+)'", r"title:'([^']+)'", r"say\('([^']+)'\)") for w in re.findall(rx, page)}
    for head in re.findall(r"table\(\[([^\]]+)\]", page):
        used |= {w for w in re.findall(r"'([^']*)'", head) if w}
    assert len(used) > 60
    assert not used - set(words)
    assert not {w for w in (*gamemap.PARTS, *gamemap.WHEN) if w not in words}


def test_a_map_as_text(root):
    text = gamemap.markdown(root / "coin_farm")
    assert "## Challenges" in text and "| Fair | My farm > Fair | Seeds | weekly | farm level 5 |" in text
    p = root / "coin_farm/data/map.json"
    p.write_text(p.read_text().replace('"weekly"', '"sometimes"'))
    with pytest.raises(ValueError):
        gamemap.load(root / "coin_farm")


def test_the_copy_is_complete_and_never_overwrites_other_files(root, tmp_path):
    image = pytest.importorskip("PIL.Image")
    (root / "coin_farm/catalog/portraits").mkdir(parents=True)
    image.new("RGB", (30, 60), "red").save(root / "coin_farm/catalog/portraits/red_bean.jpg")
    p = root / "coin_farm/data/characters.json"
    p.write_text(json.dumps([{**c, "portrait": "red_bean"} if c["name"] == "Red bean" else c for c in json.loads(p.read_text())]))
    out = tmp_path / "copy"
    publish.publish(root, out, head='<meta name="x" content="y">')
    assert {p.name for p in out.iterdir()} == {"index.html", "data", "coin_farm-0.jpg"}
    assert "const COPY='';" not in (out / "index.html").read_text() and 'name="x"' in (out / "index.html").read_text()
    assert json.loads((out / "data/coin_farm.zh-TW.json").read_text())["pics"] == ["red_bean"]
    with pytest.raises(SystemExit):
        publish.publish(root, root)
