from __future__ import annotations

import logging
import random
import re
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from playwright.sync_api import Browser, Page, sync_playwright

logger = logging.getLogger(__name__)

PRICE_SELECTORS = [
    "#corePrice_feature_div .a-price .a-offscreen",
    "#corePriceDisplay_desktop_feature_div .a-price .a-offscreen",
    "#priceblock_ourprice",
    "#priceblock_dealprice",
    "#priceblock_saleprice",
    "span.a-price[data-a-size='xl'] .a-offscreen",
    "span.a-price[data-a-size='large'] .a-offscreen",
    "#apex_desktop .a-price .a-offscreen",
    "#tp_price_block_total_price_ww .a-offscreen",
]

CAPTCHA_SELECTORS = [
    "#captchacharacters",
    "form[action*='validateCaptcha']",
]


@dataclass
class ScrapeResult:
    url: str
    price: Decimal | None
    title: str | None
    error: str | None = None


def parse_price(text: str) -> Decimal | None:
    cleaned = text.strip()
    cleaned = cleaned.replace("\xa0", " ").replace("€", "").replace("EUR", "")
    cleaned = cleaned.strip()
    # Spanish format: 1.234,56 or 429,00
    cleaned = re.sub(r"[^\d,.]", "", cleaned)
    if not cleaned:
        return None
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _is_captcha(page: Page) -> bool:
    title = (page.title() or "").lower()
    if "captcha" in title or "robot" in title:
        return True
    for selector in CAPTCHA_SELECTORS:
        if page.query_selector(selector):
            return True
    return False


def _extract_title(page: Page) -> str | None:
    el = page.query_selector("#productTitle")
    if el:
        text = (el.inner_text() or "").strip()
        return text or None
    return None


def _extract_price(page: Page) -> Decimal | None:
    for selector in PRICE_SELECTORS:
        elements = page.query_selector_all(selector)
        for el in elements:
            text = (el.inner_text() or "").strip()
            if not text:
                # offscreen spans sometimes need text_content
                text = (el.text_content() or "").strip()
            price = parse_price(text)
            if price is not None and price > 0:
                return price
    return None


def scrape_product(url: str, browser: Browser | None = None) -> ScrapeResult:
    owns_browser = browser is None
    playwright_cm = None
    try:
        if owns_browser:
            playwright_cm = sync_playwright().start()
            browser = playwright_cm.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled"],
            )
        assert browser is not None

        context = browser.new_context(
            locale="es-ES",
            timezone_id="Europe/Madrid",
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            extra_http_headers={"Accept-Language": "es-ES,es;q=0.9"},
        )
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=45_000)
        page.wait_for_timeout(1500)

        if _is_captcha(page):
            logger.warning("CAPTCHA detectado para %s", url)
            context.close()
            return ScrapeResult(url=url, price=None, title=None, error="captcha")

        title = _extract_title(page)
        price = _extract_price(page)
        context.close()

        if price is None:
            return ScrapeResult(
                url=url, price=None, title=title, error="price_not_found"
            )
        return ScrapeResult(url=url, price=price, title=title, error=None)
    except Exception as exc:
        logger.exception("Error scrapeando %s", url)
        return ScrapeResult(url=url, price=None, title=None, error=str(exc))
    finally:
        if owns_browser and browser is not None:
            browser.close()
        if playwright_cm is not None:
            playwright_cm.stop()


def scrape_products(urls: list[str]) -> list[ScrapeResult]:
    results: list[ScrapeResult] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        try:
            for i, url in enumerate(urls):
                results.append(scrape_product(url, browser=browser))
                if i < len(urls) - 1:
                    time.sleep(random.uniform(3, 8))
        finally:
            browser.close()
    return results
