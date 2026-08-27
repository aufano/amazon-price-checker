from __future__ import annotations

import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Iterator
from urllib.parse import urlparse

from amazon_price_checker.config import get_settings

ASIN_RE = re.compile(r"/(?:dp|gp/product|gp/aw/d)/([A-Z0-9]{10})", re.IGNORECASE)


@dataclass
class Product:
    id: int
    asin: str
    url: str
    name: str | None
    title: str | None
    min_price: Decimal | None
    max_price: Decimal | None
    last_price: Decimal | None
    last_checked_at: str | None
    active: bool
    created_at: str


def display_name(product: Product) -> str:
    if product.name:
        return product.name
    if product.title:
        return product.title
    return product.asin


@dataclass
class PricePoint:
    t: str
    price: Decimal


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def extract_asin(url: str) -> str:
    match = ASIN_RE.search(url)
    if not match:
        raise ValueError("No se pudo extraer el ASIN de la URL de Amazon")
    return match.group(1).upper()


def normalize_amazon_url(url: str) -> str:
    asin = extract_asin(url)
    parsed = urlparse(url)
    host = parsed.netloc or "www.amazon.es"
    if "amazon." not in host:
        raise ValueError("La URL debe ser de Amazon")
    return f"https://{host}/dp/{asin}"


def _to_decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def _row_to_product(row: sqlite3.Row) -> Product:
    return Product(
        id=row["id"],
        asin=row["asin"],
        url=row["url"],
        name=row["name"],
        title=row["title"],
        min_price=_to_decimal(row["min_price"]),
        max_price=_to_decimal(row["max_price"]),
        last_price=_to_decimal(row["last_price"]),
        last_checked_at=row["last_checked_at"],
        active=bool(row["active"]),
        created_at=row["created_at"],
    )


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = get_settings().database_path
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                asin TEXT NOT NULL UNIQUE,
                url TEXT NOT NULL,
                name TEXT,
                title TEXT,
                min_price REAL,
                max_price REAL,
                last_price REAL,
                last_checked_at TEXT,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                price REAL NOT NULL,
                checked_at TEXT NOT NULL,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_price_history_product
                ON price_history(product_id, checked_at);
            """
        )
        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(products)")
        }
        if "name" not in columns:
            conn.execute("ALTER TABLE products ADD COLUMN name TEXT")


def list_products(*, active_only: bool = False) -> list[Product]:
    with connect() as conn:
        if active_only:
            rows = conn.execute(
                "SELECT * FROM products WHERE active = 1 ORDER BY id"
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM products ORDER BY id").fetchall()
    return [_row_to_product(r) for r in rows]


def get_product(product_id: int) -> Product | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM products WHERE id = ?", (product_id,)
        ).fetchone()
    return _row_to_product(row) if row else None


def add_product(
    url: str,
    name: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
) -> Product:
    asin = extract_asin(url)
    normalized = normalize_amazon_url(url)
    clean_name = name.strip() if name and name.strip() else None
    now = _utc_now()
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO products (asin, url, name, min_price, max_price, active, created_at)
            VALUES (?, ?, ?, ?, ?, 1, ?)
            """,
            (
                asin,
                normalized,
                clean_name,
                float(min_price) if min_price is not None else None,
                float(max_price) if max_price is not None else None,
                now,
            ),
        )
        product_id = int(cur.lastrowid)
    product = get_product(product_id)
    assert product is not None
    return product


def update_product(
    product_id: int,
    *,
    name: str | None | object = ...,
    min_price: Decimal | None | object = ...,
    max_price: Decimal | None | object = ...,
    active: bool | object = ...,
    title: str | None | object = ...,
) -> Product | None:
    product = get_product(product_id)
    if product is None:
        return None

    new_name = product.name if name is ... else name
    new_min = product.min_price if min_price is ... else min_price
    new_max = product.max_price if max_price is ... else max_price
    new_active = product.active if active is ... else bool(active)
    new_title = product.title if title is ... else title

    with connect() as conn:
        conn.execute(
            """
            UPDATE products
            SET name = ?, min_price = ?, max_price = ?, active = ?, title = ?
            WHERE id = ?
            """,
            (
                new_name,
                float(new_min) if new_min is not None else None,
                float(new_max) if new_max is not None else None,
                1 if new_active else 0,
                new_title,
                product_id,
            ),
        )
    return get_product(product_id)


def delete_product(product_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        return cur.rowcount > 0


def record_price(
    product_id: int,
    price: Decimal,
    *,
    title: str | None = None,
) -> None:
    now = _utc_now()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO price_history (product_id, price, checked_at)
            VALUES (?, ?, ?)
            """,
            (product_id, float(price), now),
        )
        if title:
            conn.execute(
                """
                UPDATE products
                SET last_price = ?, last_checked_at = ?, title = ?
                WHERE id = ?
                """,
                (float(price), now, title, product_id),
            )
        else:
            conn.execute(
                """
                UPDATE products
                SET last_price = ?, last_checked_at = ?
                WHERE id = ?
                """,
                (float(price), now, product_id),
            )


def get_history(product_id: int, *, limit: int = 500) -> list[PricePoint]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT price, checked_at
            FROM price_history
            WHERE product_id = ?
            ORDER BY checked_at ASC
            LIMIT ?
            """,
            (product_id, limit),
        ).fetchall()
    return [PricePoint(t=row["checked_at"], price=Decimal(str(row["price"]))) for row in rows]
