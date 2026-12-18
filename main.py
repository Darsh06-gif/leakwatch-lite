"""Run the LeakWatch Lite pipeline from any working directory."""
import json
import logging
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit

from alerts import alerts_report, evaluation_report, generate
from cleaner import clean_text, deduplicate, load_json, load_map, mask_emails, normalize
from matcher import CompanyMatcher, evaluate
from scraper import load_messages, local_forum, scrape

ROOT = Path(__file__).resolve().parent
LOG = logging.getLogger(__name__)


def setup_logging():
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")


def run(root=ROOT):
    setup_logging()
    root = Path(root)
    LOG.info("Starting LeakWatch Lite")
    settings = load_json(root / "settings.json")
    companies = load_json(root / "data/watchlist.json")["companies"]
    mapping = load_map(root / "data/leet_map.json")
    LOG.info("Scraping local forum")
    with local_forum(root / "data/mock_forum") as base:
        forum = scrape(base, settings["request_interval"], settings["request_timeout"])
    for post in forum:
        post["url"] = "data/mock_forum/" + urlsplit(post["url"]).path.lstrip("/")
    LOG.info("Loading Telegram messages")
    collected = forum + load_messages(root / "data/telegram_messages.json")
    LOG.info("Cleaning, masking and normalizing posts")
    cleaned = []
    for post in collected:
        safe = {key: mask_emails(value) if isinstance(value, str) else value
                for key, value in post.items()}
        safe["original_text"] = mask_emails(unescape(post["text"]))
        safe["text"] = mask_emails(clean_text(safe["text"]))
        safe["normalized_text"] = normalize(safe["text"], mapping)
        cleaned.append(safe)
    LOG.info("Removing duplicates")
    posts = deduplicate(cleaned)
    LOG.info("Matching companies")
    matcher = CompanyMatcher(companies, mapping, settings["mitra_context"])
    decisions = []
    for post in posts:
        decision = matcher.match(post["normalized_text"])
        decisions.append(decision)
        post.update(decision)
    LOG.info("Generating alerts and evaluating predictions")
    alerts = [alert for post, decision in zip(posts, decisions)
              if (alert := generate(post, decision, settings["severity"]))]
    labels = load_json(root / "data/labels_sample.json")["labels"]
    result = evaluate(labels, posts, decisions, alerts, companies)
    overall = result["overall"]
    LOG.info("Company matching on %d labeled posts: precision %.3f, recall %.3f, F1 %.3f",
             result["evaluated"], overall["precision"], overall["recall"], overall["f1"])
    LOG.info("Writing reports")
    output = root / "output"
    output.mkdir(parents=True, exist_ok=True)
    for name, data in (("posts.json", posts), ("alerts.json", alerts)):
        (output / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "alerts_report.md").write_text(alerts_report(collected, posts, alerts), encoding="utf-8")
    (output / "evaluation_report.md").write_text(evaluation_report(result), encoding="utf-8")
    LOG.info("Completed: %d forum, %d Telegram, %d unique, %d alerts",
             len(forum), len(collected) - len(forum), len(posts), len(alerts))
    return posts, alerts, result

if __name__ == "__main__":
    run()
