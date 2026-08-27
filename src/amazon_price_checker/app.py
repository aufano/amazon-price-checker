from __future__ import annotations

import logging
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from amazon_price_checker import db
from amazon_price_checker.checker import run_checks
from amazon_price_checker.db import display_name
from amazon_price_checker.scheduler import start_scheduler, stop_scheduler

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = ROOT / "templates"
STATIC_DIR = ROOT / "static"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
_check_running = False

app = FastAPI(title="Amazon ES Price Checker")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _parse_optional_price(value: str | None) -> Decimal | None:
    if value is None:
        return None
    text = value.strip().replace(",", ".")
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise HTTPException(status_code=400, detail=f"Precio inválido: {value}") from exc


@app.on_event("startup")
def on_startup() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    db.init_db()
    start_scheduler()


@app.on_event("shutdown")
def on_shutdown() -> None:
    stop_scheduler()


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    products = db.list_products()
    return templates.TemplateResponse(
        request,
        "index.html",
        {"products": products, "error": None},
    )


@app.post("/products", response_model=None)
def create_product(
    request: Request,
    name: str = Form(...),
    url: str = Form(...),
    min_price: str = Form(""),
    max_price: str = Form(""),
):
    try:
        product = db.add_product(
            url.strip(),
            name=name.strip(),
            min_price=_parse_optional_price(min_price),
            max_price=_parse_optional_price(max_price),
        )
        return RedirectResponse(url=f"/products/{product.id}", status_code=303)
    except ValueError as exc:
        products = db.list_products()
        return templates.TemplateResponse(
            request,
            "index.html",
            {"products": products, "error": str(exc)},
            status_code=400,
        )
    except Exception as exc:
        # unique asin
        msg = str(exc)
        if "UNIQUE" in msg.upper():
            msg = "Ese ASIN ya está registrado"
        products = db.list_products()
        return templates.TemplateResponse(
            request,
            "index.html",
            {"products": products, "error": msg},
            status_code=400,
        )


@app.get("/products/{product_id}", response_class=HTMLResponse)
def product_detail(request: Request, product_id: int) -> HTMLResponse:
    product = db.get_product(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    history = db.get_history(product_id)
    return templates.TemplateResponse(
        request,
        "product.html",
        {
            "product": product,
            "display_name": display_name(product),
            "history": history,
            "chart_labels": [point.t for point in history],
            "chart_prices": [float(point.price) for point in history],
        },
    )


@app.post("/products/{product_id}")
def update_product_form(
    product_id: int,
    name: str = Form(""),
    min_price: str = Form(""),
    max_price: str = Form(""),
    active: str | None = Form(None),
) -> RedirectResponse:
    clean_name = name.strip() or None
    product = db.update_product(
        product_id,
        name=clean_name,
        min_price=_parse_optional_price(min_price),
        max_price=_parse_optional_price(max_price),
        active=active == "on",
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return RedirectResponse(url=f"/products/{product_id}", status_code=303)


@app.post("/products/{product_id}/delete")
def delete_product_form(product_id: int) -> RedirectResponse:
    db.delete_product(product_id)
    return RedirectResponse(url="/", status_code=303)


@app.get("/api/products/{product_id}/history")
def api_history(product_id: int) -> JSONResponse:
    product = db.get_product(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    history = db.get_history(product_id)
    return JSONResponse(
        [
            {"t": point.t, "price": float(point.price)}
            for point in history
        ]
    )


def _run_checks_job() -> None:
    global _check_running
    try:
        run_checks()
    finally:
        _check_running = False


@app.post("/api/check")
def api_check(background_tasks: BackgroundTasks) -> JSONResponse:
    global _check_running
    if _check_running:
        return JSONResponse(
            {"status": "busy", "message": "Ya hay un check en curso"},
            status_code=409,
        )
    _check_running = True
    background_tasks.add_task(_run_checks_job)
    return JSONResponse({"status": "started"})


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
