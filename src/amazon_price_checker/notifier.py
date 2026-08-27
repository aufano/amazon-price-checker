from __future__ import annotations

import logging
from decimal import Decimal

import httpx

from amazon_price_checker.config import get_settings
from amazon_price_checker.db import Product, display_name

logger = logging.getLogger(__name__)


def alerts_for_price_change(
    previous: Decimal | None,
    current: Decimal,
    min_price: Decimal | None,
    max_price: Decimal | None,
) -> list[str]:
    """Return alert kinds when price changed and is below configured thresholds."""
    if previous is not None and previous == current:
        return []

    kinds: list[str] = []
    if min_price is not None and current < min_price:
        kinds.append("min")
    if max_price is not None and current < max_price:
        kinds.append("chollo")
    return kinds


def build_message(product: Product, price: Decimal, kind: str) -> str:
    name = display_name(product)
    if kind == "min":
        return (
            f"Buen descuento: {name}\n"
            f"Precio actual: {price} € (< {product.min_price} €)\n"
            f"{product.url}"
        )
    return (
        f"Chollo: {name}\n"
        f"Precio actual: {price} € (< {product.max_price} €)\n"
        f"{product.url}"
    )


def send_telegram(text: str) -> bool:
    settings = get_settings()
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        logger.warning("Telegram no configurado; se omite notificación")
        return False

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        response = httpx.post(
            url,
            json={
                "chat_id": settings.telegram_chat_id,
                "text": text,
                "disable_web_page_preview": False,
            },
            timeout=20.0,
        )
        response.raise_for_status()
        return True
    except Exception:
        logger.exception("Error enviando mensaje a Telegram")
        return False


def maybe_notify(product: Product, new_price: Decimal) -> list[str]:
    kinds = alerts_for_price_change(
        product.last_price,
        new_price,
        product.min_price,
        product.max_price,
    )
    sent: list[str] = []
    for kind in kinds:
        message = build_message(product, new_price, kind)
        if send_telegram(message):
            sent.append(kind)
    return sent
