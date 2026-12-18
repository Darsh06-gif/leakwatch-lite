"""Collect local forum posts and simulated Telegram messages."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import logging
from threading import Thread
import time
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from cleaner import load_json

LOG = logging.getLogger(__name__)


# Local forum

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@contextmanager
def local_forum(directory):
    handler = partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def parse_index(html, base):
    soup = BeautifulSoup(html, "html.parser")
    return [urljoin(base, a["href"]) for a in
            soup.select(".thread-list a[href]")]


def parse_thread(html, url):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one(".thread-title")
    posts = []
    for block in soup.select(".post"):
        if block.find_parent(class_="post"):
            LOG.warning("Nested post markup in %s; recovering fields", urlsplit(url).path)
        # The malformed page nests posts. Restrict fields to this block.
        def field(selector):
            for node in block.select(selector):
                if node.find_parent(class_="post") is block:
                    parts = []
                    for string in node.find_all(string=True):
                        if string.find_parent(class_="post") is not block:
                            continue
                        if string.find_parent(class_="notice") or string.find_parent("p"):
                            continue
                        parts.append(str(string).strip())
                    return " ".join(p for p in parts if p) or None
            return None

        post = {"post_id": block.get("id"), "source": "forum",
                      "title": title.get_text(" ", strip=True) if title else None,
                      "author": field(".author"), "date": field(".date"),
                      "text": field(".post-body") or "", "url": url}
        if any(post[key] is None for key in ("post_id", "title", "author", "date")) or not post["text"]:
            LOG.warning("Incomplete post fields in %s", urlsplit(url).path)
        posts.append(post)
    return posts


def scrape(base, interval=1, timeout=5, get=requests.get, sleep=time.sleep):
    if interval < 1:
        raise ValueError("Request interval must be at least one second")
    origin = urlsplit(base)
    if origin.hostname != "127.0.0.1" or origin.scheme != "http":
        raise ValueError("Only loopback HTTP is permitted")
    requested = False

    def fetch(url):
        nonlocal requested
        parsed = urlsplit(url)
        if (parsed.scheme, parsed.netloc) != (origin.scheme, origin.netloc):
            LOG.warning("Skipped nonlocal forum link")
            return None
        if requested:
            sleep(interval)
        requested = True
        try:
            response = get(url, timeout=timeout, allow_redirects=False)
            if response.status_code != 200:
                LOG.warning("Forum page %s returned HTTP %s", parsed.path, response.status_code)
                return None
            return response.text
        except requests.RequestException as exc:
            LOG.warning("Forum page %s failed (%s)", parsed.path, type(exc).__name__)
            return None

    links = []
    for index in ("index.html", "index2.html"):
        url = urljoin(base, index)
        html = fetch(url)
        if html is not None:
            links.extend(parse_index(html, url))
    posts = []
    for url in dict.fromkeys(links):
        html = fetch(url)
        if html is not None:
            posts.extend(parse_thread(html, url))
    return posts


# Telegram messages

def load_messages(path):
    records = load_json(path)
    if not isinstance(records, list):
        raise ValueError("Telegram input must be a list")
    posts = []
    for record in records:
        if (not isinstance(record, dict) or not isinstance(record.get("text"), str)
                or not isinstance(record.get("msg_id"), str) or not record["msg_id"]):
            LOG.warning("Skipped malformed Telegram record")
            continue
        posts.append({"post_id": record.get("msg_id"), "source": "telegram",
                      "title": "Telegram message", "author": record.get("channel"),
                      "date": record.get("date"), "text": record["text"], "url": None})
    return posts
