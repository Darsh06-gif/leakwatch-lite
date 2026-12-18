# Project guide


---

# Architecture

LeakWatch Lite passively collects fictional forum posts and Telegram records, identifies watchlist companies and generates unverified alerts. It runs locally using Python, requests and Beautiful Soup. Inputs remain unchanged.

## System
```mermaid
flowchart LR
 F[Local forum] --> I[Ingestion]
 T[Telegram JSON] --> I
 I --> P[Processing]
 P --> D[Detection and alerting]
 D --> R[Reports and JSON]
```

## Components
```mermaid
flowchart TD
 M[Main] --> S[Scraper and loader]
 M --> P[Cleaner, normalizer, masker, deduplicator]
 M --> D[Matcher and validator]
 M --> A[Classifier, severity, generator]
 M --> R[Metrics and reports]
```

## Data flow
```mermaid
flowchart LR
 A[Source records] --> B[Unified posts]
 B --> C[Masked unique posts]
 C --> D[Company decisions]
 D --> E[Alerts]
 D --> F[Evaluation]
 E --> G[Reports]
 F --> G
```

The scraper hosts only the supplied directory on loopback and skips failed pages with warnings. Invalid configuration stops execution with an error. Outputs are local JSON and Markdown. Email masking and restricted local access reduce exposure. Rules are heuristic and cannot verify breaches.


---

# Technical design

## Principles and modules

The pipeline uses small functions, deterministic processing and local inputs. Ingestion maps source records to a common schema. Processing prepares safe text and merges duplicates. Detection identifies supported companies. Alerting classifies claims and assigns severity. Evaluation compares labeled decisions, and reporting renders measured results.

## Data models

A unified post contains `post_id`, `source`, `title`, `author`, `date`, `text` and `url`. Missing optional fields are null. Processed posts add masked `original_text`, `normalized_text`, `duplicate_post_ids` and `provenance`.

```json
{"post_id":"example","source":"telegram","title":"Telegram message","author":null,"date":null,"text":"Example","url":null,"original_text":"Example","normalized_text":"example","duplicate_post_ids":[],"provenance":[]}
```

A company in watchlist.json has an id, name, domains, brand_names and app_names. The matcher adds matched_company, company_id, match_reason, match_confidence, matching_indicators and candidates. A null company means no supported single-company decision.

```json
{"id":"example","name":"Example","domains":["example.test"],"brand_names":["Example"],"app_names":[]}
```

An alert contains company, source, post_id, date, type, severity, explanation, action and match_reason.

```json
{"company":"Example","source":"forum","post_id":"example","date":null,"type":"other","severity":"low","explanation":"The claim is unverified.","action":"Review the mention."}
```

## Text processing

The cleaner decodes entities, removes tags and collapses whitespace using Unicode NFKC. The normalizer lowercases and applies leet_map.json character substitutions. Email and domain tokens are preserved during normalization. Email local parts are masked before persistence, including original text. Fingerprints hash lowercase text with punctuation removed and whitespace collapsed. Duplicate IDs and source references remain available in provenance. Empty fingerprints are never merged.

## Matching and validation

```mermaid
flowchart LR
 T[Masked normalized text] --> M[Boundary matching]
 M --> V[Context validation]
 V --> C[Single company or null]
 V --> A[Multiple candidates for review]
```

Names allow spaces and hyphens between characters. Exact distinctive aliases and domains produce a strong rule tier. A short first name from a multiword company requires a configured clue within 80 characters and produces the contextual tier. Clues include securities, trade, demat, broker, trading, account, staff, credentials and sec. A clue followed by a hyphen is excluded to reduce trade-off matches. Multiple supported companies produce an explicit ambiguous result and no alert.

## Classification and severity

The ordered rules check phishing, fake app, credential leak and data sale, followed by other. The classifier uses phrases and keywords in the cleaned text. Severity settings specify high categories, medium categories and the large quantity threshold. A data sale with a stated quantity at or above the threshold is high. Unmatched severity rules default to low. Alerts describe claims and recommend authorized review.

## Configuration and errors

Paths resolve from the project root. settings.json controls request pacing, timeout, context clues and severity. The scraper permits only the local origin and does not follow redirects. Individual HTTP failures are logged and skipped. Invalid JSON or configuration and output write failures stop the run. Logging excludes raw post content. Missing optional source fields remain null.

## Trade-offs

The local server and deterministic rules simplify demonstrations. Character substitution can alter ordinary text, and text fingerprints can merge identical wording from different sources. Provenance preserves references for review. Rules cannot establish authenticity and may miss unfamiliar wording.


---

# Execution workflow

```mermaid
flowchart TD
 I[Forum and Telegram ingestion] --> U[Unified posts]
 U --> C[Clean text]
 C --> N[Normalize and mask]
 N --> D[Deduplicate]
 D --> M[Match companies]
 M --> V[Validate context]
 V --> E[Evaluate labels]
 V --> A[Classify and assign severity]
 A --> G[Generate alerts]
 E --> R[Write reports]
 G --> R
```

| Stage | Input and processing | Output | Failure handling |
|---|---|---|---|
| Forum ingestion | Fetch both indexes, deduplicate links, fetch each local thread with a delay | Forum posts | Log HTTP and request failures and continue |
| Telegram ingestion | Read JSON and map msg_id, channel, date and text | Telegram posts | Skip malformed records and log the count through warnings |
| Standardization | Map source fields to a common schema | Unified posts | Keep missing optional fields null |
| Cleaning | Decode entities, strip HTML and collapse whitespace | Clean text | Empty text remains empty |
| Normalization | Apply the supplied character map to lowercase text | Normalized text | Invalid map stops execution |
| Masking | Replace email local parts in stored representations | Masked text | Preserve the domain for matching |
| Deduplication | Hash canonical text and merge references | Unique posts | Keep empty fingerprints separate |
| Identification | Search watchlist names and domains at boundaries | Candidates | No candidate gives a null match |
| Validation | Require context for short names and reject multiple supported companies | Single decision or ambiguity | Retain candidates for review |
| Evaluation | Compare labeled IDs with decisions and calculate precision, recall and F1 | Confusion counts and scores | Report missing IDs |
| Classification | Apply ordered keyword rules | Alert category | Default to other |
| Severity | Apply configured categories and quantity threshold | High, medium or low | Default to low |
| Alert generation | Combine accepted match and rules | Alert | Skip unmatched posts |
| Reporting | Aggregate collected posts and alerts | JSON and Markdown files | Surface write errors |


---

# Implementation plan

| Phase | Dependencies | Deliverable | Checkpoint |
|---|---|---|---|
| 1. Inspect | Starter kit | Dataset analysis and design documents | Verify schemas, links and malformed page |
| 2. Ingest | Phase 1 | Local scraper and JSON loader | Test failures, pacing and field extraction |
| 3. Process | Phase 2 | Cleaner, map, masker and fingerprints | Check privacy and provenance |
| 4. Detect | Phase 3 | Watchlist matcher and context validation | Test aliases, disguises and ordinary words |
| 5. Alert | Phase 4 | Classifier, severity and generator | Test precedence and unmatched posts |
| 6. Integrate | Phases 2–5 | Pipeline, metrics and reports | Run actual kit and validate output files |
| 7. Verify | Phase 6 | Passing tests and updated README | Run pytest and check measured results |

Completion requires successful local execution, valid masked outputs, preserved inputs and passing tests.


---

# Testing

Run python -m pytest from the project root. Unit tests cover parsing, failures, pacing, cleaning, mapping, masking, fingerprints, matching and alert rules. Integration tests exercise the actual kit over local HTTP and verify generated files. Edge cases include unclosed markup, ambiguous names and missing fields.

Company evaluation compares each labeled post against its predicted company. A wrong company contributes a false positive for the predicted class and a false negative for the expected class. True negatives are counted per company. Precision is TP / (TP + FP), recall is TP / (TP + FN), and F1 is their harmonic mean. Undefined ratios are reported as zero. Alert type accuracy is separate and only measured where company predictions agree. Review the generated evaluation report for false positives and negatives. Acceptance requires passing tests and valid, masked outputs.


---

# Dataset inspection

The archive contains 27 HTML files, including two indexes and 25 threads. The indexes list 28 distinct thread paths. Three are missing: thread_26.html, old/thread_05.html and thread_31.html. Posts use .post with an id, .post-meta containing .author and .date, and .post-body. Thread 14 has unclosed nested posts and one missing author. Telegram is a list of 122 records with msg_id, channel, date, text and views. Eight repeated text occurrences exist before normalization. The watchlist contains three companies with ids, names, domains, brand_names and app_names. The leet map is a character-to-character JSON object. Labels contain 40 post_id, company and type entries. Ordinary uses of mitra and words such as zylophone are negative examples. No challenge PDF was present in the archive.
