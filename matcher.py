"""Match watchlist companies and evaluate predictions."""
import re

from cleaner import normalize


# Context validation

def has_context(text, start, end, clues, window=80):
    nearby = text[max(0, start - window):min(len(text), end + window)]
    return [clue for clue in clues if re.search(r"\b" + re.escape(clue) + r"\b(?!-)", nearby)]


# Company matching

def name_pattern(name):
    if "." in name:
        body = re.escape(name)
    else:
        # Permit spaced disguises such as Z y l o P a y.
        body = r"[\s-]*".join(re.escape(c) for c in name if not c.isspace() and c != "-")
    return r"(?<![\w-])" + body + r"(?![\w-])"


class CompanyMatcher:
    def __init__(self, companies, mapping, context):
        self.companies = companies
        self.mapping = mapping
        self.context = context

    def match(self, text):
        candidates = []
        for company in self.companies:
            indicators = []
            for name in dict.fromkeys(company.get("domains", []) +
                                      company.get("brand_names", []) +
                                      company.get("app_names", []) + [company["name"]]):
                # Apply the same map to watchlist aliases and post text.
                pattern = name_pattern(normalize(name, self.mapping))
                if re.search(pattern, text, re.I):
                    indicators.append(name)
            if indicators:
                candidates.append({"id": company["id"], "name": company["name"],
                                   "reason": "Distinctive name or domain",
                                   "confidence": "strong", "indicators": indicators})
                continue
            # Derive the ambiguous first token from multiword brand names.
            first = normalize(company["name"].split()[0], self.mapping)
            if len(company["name"].split()) < 2:
                continue
            for hit in re.finditer(r"\b" + re.escape(first) + r"\b", text):
                clues = has_context(text, hit.start(), hit.end(), self.context)
                if clues:
                    candidates.append({"id": company["id"], "name": company["name"],
                                       "reason": "Short name with supporting context",
                                       "confidence": "contextual", "indicators": clues})
                    break
        result = {"matched_company": None, "company_id": None, "match_reason": None,
                  "match_confidence": None, "matching_indicators": [],
                  "candidates": candidates}
        if len(candidates) == 1:
            c = candidates[0]
            result.update(matched_company=c["name"], company_id=c["id"],
                          match_reason=c["reason"], match_confidence=c["confidence"],
                          matching_indicators=c["indicators"])
        elif candidates:
            result["match_reason"] = "Multiple supported companies; manual review required"
        return result


# Evaluation

def scores(tp, fp, fn, tn):
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, precision=precision, recall=recall, f1=f1)


def evaluate(labels, posts, decisions, alerts, companies):
    # Expand duplicate IDs so each labeled original can be evaluated.
    lookup = {}
    for post, decision in zip(posts, decisions):
        for identifier in [post["post_id"], *post["duplicate_post_ids"]]:
            lookup[identifier] = decision["matched_company"]
    alert_types = {a["post_id"]: a["type"] for a in alerts}
    type_by_id = {}
    for post in posts:
        for identifier in [post["post_id"], *post["duplicate_post_ids"]]:
            type_by_id[identifier] = alert_types.get(post["post_id"])
    pairs, missing = [], []
    type_correct = type_total = 0
    for label in labels:
        pid = label["post_id"]
        if pid not in lookup:
            missing.append(pid)
            continue
        predicted, expected = lookup[pid], label["company"]
        pairs.append((pid, expected, predicted))
        if expected and predicted == expected and label.get("type"):
            type_total += 1
            type_correct += type_by_id.get(pid) == label["type"]
    per_company = {}
    for company in companies:
        name = company["name"]
        tp = sum(e == name and p == name for _, e, p in pairs)
        fp = sum(e != name and p == name for _, e, p in pairs)
        fn = sum(e == name and p != name for _, e, p in pairs)
        tn = sum(e != name and p != name for _, e, p in pairs)
        per_company[name] = scores(tp, fp, fn, tn)
    total = scores(*(sum(c[k] for c in per_company.values()) for k in ("tp", "fp", "fn", "tn")))
    errors = [{"post_id": pid, "expected": e, "predicted": p}
              for pid, e, p in pairs if e != p]
    return dict(overall=total, per_company=per_company, evaluated=len(pairs),
                missing=missing, errors=errors, type_correct=type_correct, type_total=type_total)
