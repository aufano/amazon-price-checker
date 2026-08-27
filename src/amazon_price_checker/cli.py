from __future__ import annotations

import argparse
import json
import logging
import sys

from amazon_price_checker import db
from amazon_price_checker.checker import run_checks
from amazon_price_checker.scraper import scrape_product


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="amazon-check")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("run", help="Ejecuta un ciclo de comprobación")

    scrape_p = sub.add_parser("scrape", help="Scrape una URL (debug)")
    scrape_p.add_argument("url")

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    db.init_db()

    if args.command == "run":
        outcomes = run_checks()
        print(json.dumps([o.__dict__ for o in outcomes], ensure_ascii=False, indent=2))
        return 0

    if args.command == "scrape":
        result = scrape_product(args.url)
        print(
            json.dumps(
                {
                    "url": result.url,
                    "price": str(result.price) if result.price else None,
                    "title": result.title,
                    "error": result.error,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if result.price is not None else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
