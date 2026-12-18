"""Classify claims, assign severity and render reports."""
from collections import Counter
import re


# Classification

RULES = [
    ("phishing", r"phish|lookalike|login page clone|otp grabber|credential harvesting|sms template"),
    ("fake app", r"\bapk\b|modded|mod apk|outside play store|outside the play store|fake app|cloned application|counterfeit app"),
    ("credential leak", r"password|credential|\bcreds\b|logins?|stealer logs|leaked accounts"),
    ("data sale", r"\bwts\b|selling|for sale|database|\bdb\b|user export|customer export|\brows\b|\blines\b"),
]


def classify(text):
    for category, pattern in RULES:
        if re.search(pattern, text, re.I):
            return category
    return "other"


# Severity

def severity(category, text, rules):
    if category in rules["high_types"]:
        return "high"
    if category == "data sale":
        quantities = re.findall(r"\b(\d+(?:\.\d+)?)\s*(k)?\s*(?:records|rows|lines|users)\b", text, re.I)
        if any(float(n) * (1000 if k else 1) >= rules["large_quantity"] for n, k in quantities):
            return "high"
    if category in rules["medium_types"]:
        return "medium"
    return "low"


# Alert generation

ACTIONS = {
    "phishing": "Ask the security team to review reported impersonation indicators.",
    "fake app": "Review the reported app with the mobile security team.",
    "credential leak": "Escalate to identity security for verification and protective action.",
    "data sale": "Escalate the alleged exposure to the incident response team.",
    "other": "Review the mention and monitor for corroborating evidence.",
}


EXPLANATIONS = {
    "phishing": "describes possible impersonation or a deceptive login page",
    "fake app": "describes a potentially counterfeit or modified application",
    "credential leak": "mentions potentially exposed account credentials",
    "data sale": "describes an alleged sale or exposure of data",
    "other": "mentions the company without a specific alert indicator",
}


def generate(post, match, rules):
    if not match["matched_company"]:
        return None
    category = classify(post["text"])
    level = severity(category, post["text"], rules)
    return {"company": match["matched_company"], "source": post["source"],
            "post_id": post["post_id"], "date": post["date"], "url": post.get("url"),
            "type": category, "severity": level,
            "explanation": f"The post mentions {match['matched_company']} and {EXPLANATIONS[category]}. The claim is unverified.",
            "action": ACTIONS[category], "match_reason": match["match_reason"]}


# Reports

def alerts_report(collected, posts, alerts):
    sources = Counter(p["source"] for p in collected)
    companies = Counter(a["company"] for a in alerts)
    severity = Counter(a["severity"] for a in alerts)
    types = Counter(a["type"] for a in alerts)
    lines = ["# Alerts report", "", "All alerts describe unverified claims.", "",
             f"- Collected posts: {len(collected)}", f"- Unique cleaned posts: {len(posts)}",
             f"- Duplicate records: {len(collected) - len(posts)}",
             f"- Matched posts / alerts: {len(alerts)}", "", "## Source distribution"]
    for counts in (sources, companies, severity, types):
        if counts is not sources:
            lines.extend(["", {id(companies): "## Companies", id(severity): "## Severity", id(types): "## Categories"}[id(counts)]])
        lines.extend(f"- {key}: {value}" for key, value in sorted(counts.items()))
    lines.extend(["", "## Company summaries"])
    for company in sorted(companies):
        group = [alert for alert in alerts if alert["company"] == company]
        levels = Counter(alert["severity"] for alert in group)
        categories = Counter(alert["type"] for alert in group)
        level_text = ", ".join(f"{k} {v}" for k, v in sorted(levels.items()))
        type_text = ", ".join(f"{k} {v}" for k, v in sorted(categories.items()))
        lines.extend(["", f"### {company}", f"{len(group)} alerts. Severity {level_text}.",
                      f"Categories {type_text}."])
    lines.extend(["", "## Important alerts"])
    for alert in alerts:
        if alert["severity"] == "high":
            lines.append(f"- {alert['post_id']} · {alert['company']} · {alert['type']} — {alert['action']}")
    lines.extend(["", "## Recommended actions", "Verify claims through authorized internal channels. Escalate high-severity claims to incident response.",
                  "", "## Data quality", "The source is fictional. Missing pages are skipped, and duplicate references are retained. Rule-based alerts may miss novel wording."])
    return "\n".join(lines) + "\n"


def evaluation_report(result):
    lines = ["# Company matching evaluation", "",
             f"Evaluated labeled posts: {result['evaluated']}. Missing labels in collected data: {len(result['missing'])}.",
             "", "| Class | TP | FP | FN | TN | Precision | Recall | F1 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, s in [("Overall micro", result["overall"]), *result["per_company"].items()]:
        lines.append(f"| {name} | {s['tp']} | {s['fp']} | {s['fn']} | {s['tn']} | {s['precision']:.3f} | {s['recall']:.3f} | {s['f1']:.3f} |")
    lines.extend(["", "Overall counts sum one-vs-rest company decisions. TN is therefore counted once per absent company.",
                  "", "## Overall confusion matrix",
                  "| Actual / predicted | Positive | Negative |",
                  "|---|---:|---:|",
                  f"| Positive | {result['overall']['tp']} | {result['overall']['fn']} |",
                  f"| Negative | {result['overall']['fp']} | {result['overall']['tn']} |",
                  "", "## Detection errors"])
    for error in result["errors"]:
        lines.append(f"- {error['post_id']} · expected {error['expected']} · predicted {error['predicted']}")
    if not result["errors"]:
        lines.append("No detection errors in the evaluated sample.")
    lines.extend(["", "## Alert type classification",
                  f"Correct types among correctly matched positive labels: {result['type_correct']}/{result['type_total']}.",
                  "", "## Limitations", "The sample is small and fictional. Unlabeled posts are excluded. Undefined ratios are zero. Duplicate labels inherit the representative prediction."])
    if result["missing"]:
        lines.append("Missing IDs: " + ", ".join(result["missing"]))
    return "\n".join(lines) + "\n"
