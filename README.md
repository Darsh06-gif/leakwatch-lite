# LeakWatch Lite

A local monitoring project for the fictional UmbraSight challenge. It collects practice forum posts and simulated Telegram messages, identifies client companies and generates alerts for human review.

## Quick start

Use Python 3.10 or newer. From the project directory, run

```powershell
python -m pip install -r requirements.txt
python main.py
python -m pytest
```

The application starts its own loopback forum server. Requests are spaced at least one second apart. The full run and integration test each take about 30 seconds. Missing links and the malformed thread produce warnings.

On Windows, open PowerShell in the project directory with

```powershell
cd "D:\New folder\leakwatch-lite"
```

## Project structure

```text
leakwatch-lite/
├── main.py                     # Run the complete pipeline
├── scraper.py                  # Forum and Telegram ingestion
├── cleaner.py                  # Cleaning, normalization, masking and deduplication
├── matcher.py                  # Company matching and evaluation
├── alerts.py                   # Alert types, severity, actions and reports
├── settings.json               # Request pacing, context and severity rules
├── requirements.txt            # Python dependencies
├── pytest.ini                  # Test configuration
├── README.md
├── PROJECT_GUIDE.md            # Architecture, workflow and testing details
├── ETHICS.md
├── .gitignore
├── data/                       # Unchanged starter-kit inputs
│   ├── mock_forum/             # Two indexes and 25 thread pages
│   ├── telegram_messages.json
│   ├── watchlist.json
│   ├── leet_map.json
│   ├── labels_sample.json
│   └── README.txt
├── tests/
│   └── test_leakwatch.py        # Unit and integration tests
└── output/
    ├── posts.json              # Masked, cleaned and matched posts
    ├── alerts.json             # Generated alerts
    ├── alerts_report.md        # Company and severity summaries
    └── evaluation_report.md    # Matching metrics
```

## How the files work together

1. `scraper.py` reads the local forum and Telegram JSON.
2. `cleaner.py` cleans and normalizes text, masks emails and merges duplicates.
3. `matcher.py` identifies companies and calculates matching metrics.
4. `alerts.py` classifies matched posts, assigns severity and renders reports.
5. `main.py` runs these steps and writes the files in `output/`.

Edit `settings.json` to adjust request timing, context clues and severity thresholds. The supplied files in `data/` remain unchanged.

## Matching and alerts

The matcher uses the supplied watchlist and character map. It recognizes aliases, domains and spaced or hyphenated disguises. Ambiguous short names require nearby context. Multiple supported companies are retained for review.

Alert rules check phishing, fake app, credential leak and data sale indicators in that order, then default to other. Phishing and credential leaks are high severity. Data sale claims of at least 10,000 explicitly stated records, rows, lines or users are high. Other data sales and fake apps are medium. Other mentions are low. Settings are in `settings.json`. All claims require human verification.

## Measured results

The supplied kit produced 58 forum posts and 122 Telegram messages. After merging 18 duplicates, 162 unique posts remained and 51 alerts were generated. On the 40 labeled posts, micro precision, recall and F1 were each 1.000. These results describe only the supplied sample.

The complete test suite passed 28 tests, including an integration run against the starter kit. Successful execution ends with

```text
[INFO] Completed: 58 forum, 122 Telegram, 162 unique, 51 alerts
```

## Limitations and improvements

Rules may miss unfamiliar disguises or misleading context. Duplicate references are retained, and email addresses are masked in stored outputs. A larger independently labeled dataset would help evaluate generalization.

See `PROJECT_GUIDE.md` for design and testing details and `ETHICS.md` for responsible handling.

## Viewing the practice forum

Forum URLs in the outputs are paths relative to the project root. Telegram URLs are null because the input has no link. To browse the local forum, run `python -m http.server 8000 --bind 127.0.0.1 --directory data/mock_forum` and open `http://localhost:8000/index.html`.

The challenge asks for a GitHub submission link and also asks for confidentiality. Confirm permitted repository visibility with the organizer before sharing.
