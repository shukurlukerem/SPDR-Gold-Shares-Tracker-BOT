#!/usr/bin/env python3
import re
import time
import logging
import requests
from typing import Optional
import os
from dotenv import load_dotenv

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

load_dotenv()
# =========================
# Config (placeholders)
# =========================

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
TARGET_URL = "https://finance.yahoo.com/quote/GLD/?guccounter=1&guce_referrer=aHR0cHM6Ly93d3cuZ29vZ2xlLmNvbS8&guce_referrer_sig=AQAAAJXjMWGP8Rvg8fuyNdX7wW4-9jHgq2n8cZBJuMYTJ1US3KNwpEnkB53ePaPYJJkXCRR-4NgtwsPamEB68gqlR3CZANDTfNCLQrIIEQtTVjbs6WHLWjewhwHBAcNIUSJFMITqRS2U_NBXPLiiEy9Rm0oeEDC0jCVIatkQ54xrK5QQ"
TARGET_XPATH = "/html/body/div[2]/div[3]/main/section/section/section/section/section[1]/div[2]/div[1]/section/div/section/div[1]/span[1]"
COEFFICIENT = float(os.getenv("COEFFICIENT"))
CHECK_INTERVAL_SECONDS = int(os.getenv("CHECK_INTERVAL_SECONDS", ))


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)



# Retry/backoff settings
MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 5

# Driver health settings
MAX_REFRESH_FAILURES = 3

# =========================
# Logging
# =========================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

# =========================
# Telegram
# =========================

def send_telegram_message(token: str, chat_id: str, text: str) -> None:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text}
    try:
        resp = requests.post(url, json=payload, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as exc:
        logging.error("Telegram send failed: %s", exc)

# =========================
# Selenium setup
# =========================

def build_driver() -> webdriver.Chrome:
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument(f"--user-agent={USER_AGENT}")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--lang=en-US")

    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(30)
    return driver

# =========================
# Scrape + compute
# =========================

def fetch_and_compute(driver: webdriver.Chrome) -> float:
    driver.get(TARGET_URL)

    wait = WebDriverWait(driver, 20)
    elem = wait.until(EC.presence_of_element_located((By.XPATH, TARGET_XPATH)))

    raw_text = elem.text.strip()
    cleaned = re.sub(r"[^0-9.\-]", "", raw_text)

    if not cleaned:
        raise ValueError(f"Could not parse numeric value from text: {raw_text}")

    value = float(cleaned)
    return value * COEFFICIENT

# =========================
# Helpers
# =========================

def with_retries(fn, max_retries: int, backoff_seconds: int) -> float:
    last_exc: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            logging.warning("Attempt %d/%d failed: %s", attempt, max_retries, exc)
            if attempt < max_retries:
                time.sleep(backoff_seconds)
    if last_exc:
        raise last_exc
    raise RuntimeError("Unknown error in retry wrapper")

# =========================
# Main loop
# =========================

def main():
    driver: Optional[webdriver.Chrome] = None
    refresh_failures = 0
    last_sent_value: Optional[float] = None

    try:
        driver = build_driver()

        while True:
            try:
                result = with_retries(
                    lambda: fetch_and_compute(driver),
                    MAX_RETRIES,
                    RETRY_BACKOFF_SECONDS,
                )

                # Keep sending every cycle; add a tiny suffix if unchanged to avoid anti-spam issues
                if last_sent_value is not None and result == last_sent_value:
                    message = f"Calculated value: {result:.4f} (unchanged)"
                else:
                    message = f"Calculated value: {result:.4f}"

                logging.info(message)
                send_telegram_message(BOT_TOKEN, CHAT_ID, message)
                last_sent_value = result

            except Exception as exc:
                logging.error("Scrape/compute error: %s", exc)

            # Refresh to keep session fresh; recreate driver on repeated failures
            try:
                if driver:
                    driver.refresh()
                    refresh_failures = 0
            except Exception as refresh_exc:
                refresh_failures += 1
                logging.warning(
                    "Refresh failed (%d/%d): %s",
                    refresh_failures,
                    MAX_REFRESH_FAILURES,
                    refresh_exc,
                )

                if refresh_failures >= MAX_REFRESH_FAILURES:
                    logging.error("Recreating WebDriver after repeated refresh failures")
                    try:
                        if driver:
                            driver.quit()
                    finally:
                        driver = build_driver()
                    refresh_failures = 0

            time.sleep(CHECK_INTERVAL_SECONDS)

    except Exception as outer_exc:
        logging.critical("Fatal error: %s", outer_exc)

    finally:
        if driver:
            driver.quit()
            logging.info("WebDriver closed.")

if __name__ == "__main__":
    main()
