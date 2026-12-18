from alerts import classify
from alerts import generate
from alerts import severity
import pytest
from main import ROOT, load_json
from cleaner import load_map, normalize
from matcher import CompanyMatcher
import json
import re
import shutil
from main import ROOT
from main import run
from cleaner import clean_text
from cleaner import mask_emails
from cleaner import deduplicate, fingerprint
from types import SimpleNamespace
import requests
from scraper import parse_index, parse_thread, scrape
from scraper import load_messages


RULES = dict(large_quantity=10000, high_types=["credential leak", "phishing"],
             medium_types=["fake app", "data sale"])


def test_categories_and_precedence():
    assert classify("phishing kit with password") == "phishing"
    assert classify("fake APK") == "fake app"
    assert classify("staff logins") == "credential leak"
    assert classify("selling database") == "data sale"
    assert classify("ordinary mention") == "other"


def test_severity():
    assert severity("data sale", "35k rows", RULES) == "high"
    assert severity("data sale", "12 records", RULES) == "medium"
    assert severity("phishing", "", RULES) == "high"
    assert severity("other", "", RULES) == "low"


def test_alert_requires_match_and_uses_cautious_language():
    post = dict(text="selling database", source="forum", post_id="f", date=None,
                url="data/mock_forum/thread_01.html")
    assert generate(post, {"matched_company": None}, RULES) is None
    alert = generate(post, {"matched_company": "Example", "match_reason": "name"}, RULES)
    assert alert["type"] == "data sale"
    assert "unverified" in alert["explanation"]
    assert alert["action"]
    assert alert["url"] == post["url"]


@pytest.fixture
def matcher():
    return CompanyMatcher(load_json(ROOT / "data/watchlist.json")["companies"],
                          load_map(ROOT / "data/leet_map.json"),
                          ["securities", "trade", "demat", "broker", "trading", "account", "staff", "credentials", "sec"])


@pytest.mark.parametrize("text,expected", [
    ("Zyl0P4y Wallet", "ZyloPay"), ("zylo-pay", "ZyloPay"),
    ("Z y l o P a y", "ZyloPay"), ("@mitrasec.test", "Mitra Securities"),
    ("m1tra-sec staff logins", "Mitra Securities"),
    ("Mitra Trade app", "Mitra Securities"),
    ("INDRAVATI B4NK", "Indravati Co-operative Bank"),
    ("Indravati Mobile", "Indravati Co-operative Bank"),
    ("thanks mitra for helping", None), ("zylophone", None),
    ("mitra trade-off between price and quality", None), ("nothing relevant", None),
])
def test_matching(matcher, text, expected):
    result = matcher.match(normalize(text, matcher.mapping))
    assert result["matched_company"] == expected


def test_multiple_companies_are_explicit(matcher):
    result = matcher.match("zylopay and mitra securities")
    assert result["matched_company"] is None
    assert len(result["candidates"]) == 2


def test_watchlist_aliases_use_the_same_character_map():
    company = {"id": "bankone", "name": "B4nk One", "brand_names": [],
               "app_names": [], "domains": []}
    matcher = CompanyMatcher([company], {"4": "a"}, [])
    assert matcher.match("bank one")["company_id"] == "bankone"


@pytest.mark.integration
def test_actual_kit(tmp_path):
    shutil.copytree(ROOT / "data", tmp_path / "data")
    shutil.copy2(ROOT / "settings.json", tmp_path / "settings.json")
    posts, alerts, evaluation = run(tmp_path)
    for name in ("posts.json", "alerts.json", "alerts_report.md", "evaluation_report.md"):
        assert (tmp_path / "output" / name).is_file()
    for name in ("posts.json", "alerts.json"):
        text = (tmp_path / "output" / name).read_text(encoding="utf-8")
        assert isinstance(json.loads(text), list)
        assert not re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]+", text)
    assert any(p["source"] == "forum" for p in posts)
    assert any(p["source"] == "telegram" for p in posts)
    assert sum(1 + len(p["duplicate_post_ids"]) for p in posts) > len(posts)
    assert all(a["company"] and a["type"] in {"data sale", "credential leak", "fake app", "phishing", "other"} for a in alerts)
    assert all(all(key in a for key in ("source", "date", "url", "severity", "explanation", "action"))
               for a in alerts)
    assert all((tmp_path / a["url"]).is_file() for a in alerts if a["source"] == "forum")
    assert all(a["url"] is None for a in alerts if a["source"] == "telegram")
    assert all("original_text" in p and "normalized_text" in p for p in posts)
    assert evaluation["evaluated"] == 40
    assert not evaluation["missing"]


def test_clean():
    assert clean_text("  <b>Hello</b>&nbsp;  world\n &amp; more ") == "Hello world & more"
    assert clean_text("") == ""


def test_dynamic_normalization():
    mapping = load_map(ROOT / "data/leet_map.json")
    assert normalize("Zyl0P4y m1tra-sec $ECURITIES", mapping) == "zylopay mitra-sec securities"
    assert normalize("accounts @mitrasec.test", mapping) == "accounts @mitrasec.test"
    assert normalize("X!", {"!": "z"}) == "xz"


def test_mask():
    assert mask_emails("rahul@zylopay.test and a@other.test") == "r***@zylopay.test and a***@other.test"
    assert mask_emails("plain") == "plain"


def test_fingerprint_and_provenance():
    assert fingerprint(" Hello,   WORLD! ") == fingerprint("hello world")
    assert fingerprint("different") != fingerprint("hello world")
    def post(pid, text):
        return dict(post_id=pid, source="telegram", normalized_text=text, url=None)
    result = deduplicate([post("a", "Hello, world!"), post("b", "hello world"), post("c", "other")])
    assert len(result) == 2
    assert result[0]["duplicate_post_ids"] == ["b"]
    assert [p["post_id"] for p in result[0]["provenance"]] == ["a", "b"]


def test_index_and_thread():
    assert parse_index('<ul class="thread-list"><a href="a.html">A</a></ul>',
                       "http://127.0.0.1/") == ["http://127.0.0.1/a.html"]
    html = '<h1 class="thread-title">Title</h1><div class="post" id="f-1"><span class="author">A</span><span class="date">D</span><div class="post-body">Body</div></div>'
    post = parse_thread(html, "thread.html")[0]
    assert (post["post_id"], post["author"], post["date"], post["text"]) == ("f-1", "A", "D", "Body")


def test_malformed_and_missing_fields():
    html = '<div class="post" id="a"><div class="post-body">First<div class="post" id="b"><div class="post-body">Second<p class="notice">Notice'
    posts = parse_thread(html, "x")
    assert [p["text"] for p in posts] == ["First", "Second"]
    assert posts[0]["author"] is None and posts[1]["date"] is None


def test_scrape_skips_failures_deduplicates_and_paces():
    calls, sleeps = [], []
    def get(url, **kwargs):
        calls.append(url)
        if url.endswith("bad"):
            raise requests.ConnectionError()
        if "index" in url:
            return SimpleNamespace(status_code=200, text='<ul class="thread-list"><a href="ok">a</a><a href="bad">b</a><a href="missing">c</a></ul>')
        if url.endswith("missing"):
            return SimpleNamespace(status_code=404)
        return SimpleNamespace(status_code=200, text='<div class="post" id="f"><div class="post-body">Text</div></div>')
    posts = scrape("http://127.0.0.1:1234/", get=get, sleep=sleeps.append)
    assert len(posts) == 1
    assert len(calls) == 5 and sleeps == [1] * 4


def test_reject_external_origin_and_short_delay():
    with pytest.raises(ValueError):
        scrape("https://example.test/")
    with pytest.raises(ValueError):
        scrape("http://127.0.0.1/", interval=0)


def test_maps_valid_records_and_skips_malformed(tmp_path):
    path = tmp_path / "messages.json"
    path.write_text(json.dumps([
        {"msg_id": "t-1", "channel": "Practice", "date": "2026-11-01", "text": "Hello"},
        {"msg_id": "t-2", "text": None},
        {"text": "Missing identifier"},
        None,
    ]), encoding="utf-8")
    assert load_messages(path) == [{
        "post_id": "t-1", "source": "telegram", "title": "Telegram message",
        "author": "Practice", "date": "2026-11-01", "text": "Hello", "url": None,
    }]


def test_rejects_wrong_top_level_schema(tmp_path):
    path = tmp_path / "messages.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="must be a list"):
        load_messages(path)
