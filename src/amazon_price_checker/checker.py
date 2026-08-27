from __future__ import annotations

import logging
from dataclasses import dataclass

from amazon_price_checker import db
from amazon_price_checker.notifier import maybe_notify
from amazon_price_checker.scraper import scrape_products

logger = logging.getLogger(__name__)


@dataclass
class CheckOutcome:
    product_id: int
    asin: str
    ok: bool
    price: str | None = None
    notified: str | None = None
    error: str | None = None


def run_checks() -> list[CheckOutcome]:
    products = db.list_products(active_only=True)
    if not products:
        logger.info("No hay productos activos")
        return []

    results = scrape_products([p.url for p in products])
    outcomes: list[CheckOutcome] = []

    for product, result in zip(products, results, strict=True):
        if result.error or result.price is None:
            logger.warning(
                "Fallo check %s (%s): %s",
                product.asin,
                product.id,
                result.error,
            )
            outcomes.append(
                CheckOutcome(
                    product_id=product.id,
                    asin=product.asin,
                    ok=False,
                    error=result.error or "unknown",
                )
            )
            continue

        notified = maybe_notify(product, result.price)
        db.record_price(product.id, result.price, title=result.title)
        logger.info(
            "OK %s: %s € (notify=%s)",
            product.asin,
            result.price,
            notified or None,
        )
        outcomes.append(
            CheckOutcome(
                product_id=product.id,
                asin=product.asin,
                ok=True,
                price=str(result.price),
                notified=",".join(notified) if notified else None,
            )
        )

    return outcomes
