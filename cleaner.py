"""Clean, normalize, mask and deduplicate posts."""
import hashlib
import json
import re
import unicodedata
from html import unescape
from pathlib import Path

from bs4 import BeautifulSoup


# JSON inputs

def load_json(path):
    with Path(path).open(encoding="utf-8-sig") as stream:
        return json.load(stream)


# Text cleaning

def clean_text(text):
    plain = BeautifulSoup(unescape(text or ""), "html.parser").get_text(" ")
    return " ".join(unicodedata.normalize("NFKC", plain).split())


# Character normalization

def load_map(path):
    mapping = load_json(path)
    if not isinstance(mapping, dict) or any(len(k) != 1 or not isinstance(v, str)
                                             for k, v in mapping.items()):
        raise ValueError("Invalid character map")
    return mapping


def normalize(text, mapping):
    # Preserve email/domain tokens, including standalone @domain references.
    parts = re.split(r"([\w.*+-]*@[\w-]+(?:\.[\w-]+)+)", text.lower())
    return "".join(part if i % 2 else "".join(mapping.get(c, c) for c in part)
                   for i, part in enumerate(parts))


# Email privacy

EMAIL = re.compile(r"(?<![\w.*+-])([\w.*+-]+)@([\w-]+(?:\.[\w-]+)+)")


def mask_emails(text):
    return EMAIL.sub(lambda m: m.group(1)[0] + "***@" + m.group(2), text or "")


# Duplicate detection

def fingerprint(text):
    canonical = " ".join(re.sub(r"[^\w\s]", "", text.lower()).split())
    return hashlib.sha256(canonical.encode()).hexdigest() if canonical else None


def deduplicate(posts):
    unique, seen = [], {}
    for post in posts:
        key = fingerprint(post["normalized_text"])
        reference = {k: post.get(k) for k in ("post_id", "source", "url", "date", "author", "title")}
        if key and key in seen:
            target = seen[key]
            target["duplicate_post_ids"].append(post.get("post_id"))
            target["provenance"].append(reference)
        else:
            record = dict(post, duplicate_post_ids=[], provenance=[reference])
            unique.append(record)
            if key:
                seen[key] = record
    return unique
