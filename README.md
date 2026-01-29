# Asset Monitor (Selenium + Telegram)

Monitor an asset price from a webpage with Selenium, apply a coefficient, and send updates to a Telegram chat every 3 minutes.

## Features
- Headless Chrome scraping with explicit waits
- Robust retry/backoff on transient failures
- Auto-recreate WebDriver after repeated refresh failures
- Telegram bot notifications every cycle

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
Edit the placeholders at the top of `asset_monitor.py`:
- `BOT_TOKEN`
- `CHAT_ID`
- `TARGET_URL`
- `TARGET_XPATH`
- `COEFFICIENT` (optional)

## Run
```bash
python3 asset_monitor.py
```

## Notes
- Selenium Manager (bundled with Selenium 4.6+) typically downloads a matching ChromeDriver automatically.
- If you see Chrome/Driver crashes, update Chrome and `selenium`.
- Keep your bot token private. If you accidentally exposed it, rotate it in BotFather.

## License
MIT
