# SPDR Gold Shares (GLD) Tracker Bot

A resilient Python service that scrapes the live SPDR Gold Shares (**GLD**) price
from a financial web page using **Selenium**, applies a configurable coefficient,
and pushes the result to a **Telegram** chat on a fixed interval.

The project demonstrates a small but complete real-world automation pipeline:
headless browser control, fault tolerance, secure configuration, and a
third-party messaging integration.

---

## Architecture

### Overview

The system is a single long-running process built around one continuous
**monitoring loop**. Each cycle it scrapes a value, transforms it, and delivers
it — with several layers of error handling so the process survives transient
network and browser failures without manual intervention.

```
        ┌──────────────────────────────────────────────────────────────┐
        │                     asset_monitor.py (process)                 │
        │                                                                │
        │   ┌──────────────┐     ┌───────────────┐     ┌─────────────┐   │
        │   │   Config &   │     │   Selenium    │     │  Transform  │   │
        │   │  Secrets     │────▶│   Scraper     │────▶│  (× coeff.) │   │
        │   │  (.env)      │     │ (headless     │     │             │   │
        │   └──────────────┘     │  Chrome)      │     └──────┬──────┘   │
        │                        └───────┬───────┘            │          │
        │                                │                    ▼          │
        │                        ┌───────▼───────┐     ┌─────────────┐   │
        │                        │ Retry / Back- │     │  Telegram   │   │
        │                        │ off + Driver  │     │  Notifier   │   │
        │                        │ Health Mgmt   │     │ (Bot API)   │   │
        │                        └───────────────┘     └──────┬──────┘   │
        │                                                     │          │
        └─────────────────────────────────────────────────────┼─────────┘
                                                               │
                          External services                    ▼
   ┌────────────────────────┐                      ┌────────────────────────┐
   │  Finance web page       │◀── HTTP (browser) ──│   Telegram Bot API      │
   │  (GLD quote)            │                      │   api.telegram.org      │
   └────────────────────────┘                      └────────────────────────┘
                                                               │
                                                               ▼
                                                       ┌───────────────┐
                                                       │ Telegram chat │
                                                       │  (user/group) │
                                                       └───────────────┘
```

### Components

| Component | Responsibility | Key code |
|-----------|----------------|----------|
| **Configuration layer** | Loads secrets and tunables from a `.env` file via `python-dotenv`, keeping credentials out of source control. | `load_dotenv()`, module-level constants |
| **Selenium scraper** | Drives a headless Chrome instance, navigates to the target page, and waits for the price element to render before extracting it. | `build_driver()`, `fetch_and_compute()` |
| **Transform step** | Cleans the scraped text (strips currency symbols/whitespace), parses it to a float, and multiplies by a configurable coefficient. | `fetch_and_compute()` |
| **Resilience layer** | Wraps scraping in bounded retries with backoff, and recreates the WebDriver after repeated refresh failures. | `with_retries()`, driver-health logic in `main()` |
| **Telegram notifier** | Posts the computed value to the Telegram Bot API over HTTPS, failing gracefully if the API is unreachable. | `send_telegram_message()` |
| **Monitoring loop** | Orchestrates the cycle on a fixed interval and owns the driver lifecycle. | `main()` |

### Data flow (one cycle)

1. **Navigate** — the headless browser loads the GLD quote page.
2. **Wait & extract** — an explicit `WebDriverWait` blocks until the price element
   is present, then reads its text.
3. **Parse & compute** — non-numeric characters are stripped via regex, the value
   is parsed to a float and multiplied by `COEFFICIENT`.
4. **Notify** — the result is logged and sent to the configured Telegram chat.
   Unchanged values are tagged `(unchanged)` to avoid anti-spam rejections.
5. **Refresh & sleep** — the page is refreshed to keep the session warm, then the
   loop sleeps for `CHECK_INTERVAL_SECONDS` before repeating.

### Design decisions

- **Headless Chrome over a plain HTTP request.** The target price is rendered by
  client-side JavaScript, so a real browser is required to obtain the final DOM.
- **Explicit waits, not `sleep`.** `WebDriverWait` + `expected_conditions` makes
  scraping deterministic and avoids brittle fixed delays.
- **Layered fault tolerance.** Two independent mechanisms keep the process alive:
  per-cycle retries with backoff (`MAX_RETRIES`, `RETRY_BACKOFF_SECONDS`) for
  transient scrape errors, and **self-healing driver recreation** after
  `MAX_REFRESH_FAILURES` consecutive refresh failures.
- **Secrets via environment.** Tokens and chat IDs are read from `.env` (which is
  git-ignored) rather than hardcoded, so the repository is safe to share.
- **Graceful shutdown.** A `finally` block guarantees the WebDriver is always
  closed, preventing orphaned Chrome processes.

---

## Tech stack

- **Python 3.9+**
- **Selenium 4** — headless Chrome automation (driver auto-managed by Selenium Manager)
- **requests** — Telegram Bot API calls
- **python-dotenv** — environment-based configuration

---

## Requirements

- Python 3.9+
- Google Chrome installed
- `pip` packages from `requirements.txt`

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root:

```env
BOT_TOKEN=your_telegram_bot_token
CHAT_ID=your_chat_id
COEFFICIENT=1.0
CHECK_INTERVAL_SECONDS=180
```

The scrape target (`TARGET_URL`, `TARGET_XPATH`) is configured at the top of
`asset_monitor.py`.

## Run

```bash
python3 asset_monitor.py
```

## Notes

- Selenium Manager (bundled with Selenium 4.6+) typically downloads a matching
  ChromeDriver automatically.
- If you see Chrome/Driver crashes, update Chrome and `selenium`.
- Keep your bot token private. If it is ever exposed, rotate it in BotFather.

## License

MIT
