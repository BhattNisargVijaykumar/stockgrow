"""
StockGrow FastAPI Application
Serves the modern Portfolio, Stock Watchlist, and MCX/Ahmedabad Bullion UI,
and bridges live Python market data with the PHP + MySQL (phpMyAdmin) backend.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from market_service import (
    compute_live_mcx_and_vendors,
    get_stock_quote,
    search_stocks,
)
from storage import StorageAdapter

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="StockGrow — Portfolio & Bullion Terminal", version="1.0.0")
storage = StorageAdapter()


class BookmarkCreate(BaseModel):
    client_id: int = 1
    symbol: str
    name: str
    asset_type: str = "STOCK"
    exchange: str = "NSE"


class HoldingCreate(BaseModel):
    client_id: int = 1
    symbol: str
    asset_name: str
    asset_type: str = "STOCK"
    vendor_or_exchange: str = "NSE"
    quantity: float = Field(gt=0)
    buy_price: float = Field(gt=0)
    buy_date: str = "2026-01-01"
    notes: str | None = None


class ClientCreate(BaseModel):
    name: str
    email: str | None = None
    phone: str | None = None


class BullionUpdate(BaseModel):
    source_name: str
    category: str = "AHMEDABAD_LOCAL"
    city: str = "Ahmedabad"
    gold_24k_10g: float = Field(gt=0)
    gold_22k_10g: float = Field(gt=0)
    gold_18k_10g: float = Field(gt=0)
    silver_1kg: float = Field(gt=0)
    making_charge_note: str | None = None


def _enrich_portfolio(client_id: int, force_refresh: bool = False) -> dict[str, Any]:
    holdings = storage.list_holdings(client_id)
    bullion_data = compute_live_mcx_and_vendors(storage.list_bullion_rates(), force_refresh=force_refresh)

    stock_symbols = list({h["symbol"] for h in holdings if str(h["asset_type"]).upper() == "STOCK"})
    quotes_map: dict[str, dict[str, Any]] = {}
    if stock_symbols:
        with ThreadPoolExecutor(max_workers=min(8, len(stock_symbols))) as pool:
            futures = {sym: pool.submit(get_stock_quote, sym, force_refresh) for sym in stock_symbols}
            quotes_map = {sym: fut.result() for sym, fut in futures.items()}

    mcx_24k = bullion_data["mcx_gold_24k_10g"]
    mcx_22k = bullion_data["mcx_gold_22k_10g"]
    mcx_silver = bullion_data["mcx_silver_1kg"]

    # Map vendor-specific gold/silver prices if vendor matches
    vendor_lookup = {v["source_name"].lower(): v for v in bullion_data["vendors"]}

    enriched_holdings = []
    total_invested = 0.0
    total_current = 0.0
    winners = 0
    losers = 0

    for h in holdings:
        qty = float(h["quantity"])
        buy_price = float(h["buy_price"])
        invested = round(qty * buy_price, 2)
        asset_type = str(h["asset_type"]).upper()
        vendor = str(h.get("vendor_or_exchange") or "")

        if asset_type == "STOCK":
            quote = quotes_map.get(h["symbol"]) or get_stock_quote(h["symbol"], force_refresh=force_refresh)
            current_price = float(quote["price"]) if quote["price"] > 0 else buy_price
            day_change_pct = float(quote.get("change_pct", 0.0))
            is_live = bool(quote.get("is_live", False))
        else:
            v_match = next(
                (v for k, v in vendor_lookup.items() if vendor.lower() in k or k in vendor.lower()),
                None,
            )
            if asset_type == "GOLD_24K":
                current_price = float(v_match["gold_24k_10g"]) if v_match else mcx_24k
            elif asset_type == "GOLD_22K":
                current_price = float(v_match["gold_22k_10g"]) if v_match else mcx_22k
            else:
                current_price = float(v_match["silver_1kg"]) if v_match else mcx_silver
            day_change_pct = 0.0
            is_live = bullion_data["is_live"]

        current_val = round(qty * current_price, 2)
        pnl = round(current_val - invested, 2)
        pnl_pct = round((pnl / invested) * 100, 2) if invested > 0 else 0.0

        total_invested += invested
        total_current += current_val
        if pnl >= 0:
            winners += 1
        else:
            losers += 1

        enriched_holdings.append({
            **h,
            "quantity": qty,
            "buy_price": buy_price,
            "current_price": round(current_price, 2),
            "invested_value": invested,
            "current_value": current_val,
            "pnl": pnl,
            "pnl_pct": pnl_pct,
            "day_change_pct": day_change_pct,
            "is_positive": pnl >= 0,
            "is_live": is_live,
        })

    net_pnl = round(total_current - total_invested, 2)
    net_pnl_pct = round((net_pnl / total_invested) * 100, 2) if total_invested > 0 else 0.0

    return {
        "holdings": enriched_holdings,
        "summary": {
            "total_invested": round(total_invested, 2),
            "total_current": round(total_current, 2),
            "net_pnl": net_pnl,
            "net_pnl_pct": net_pnl_pct,
            "is_positive": net_pnl >= 0,
            "winners": winners,
            "losers": losers,
            "total_count": len(enriched_holdings),
        },
        "bullion": bullion_data,
    }


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"share_mode": False, "share_token": "", "shared_client_name": ""},
    )


@app.get("/share/{token}", response_class=HTMLResponse)
def shared_portfolio_page(request: Request, token: str):
    client = storage.get_client_by_token(token)
    if not client:
        raise HTTPException(status_code=404, detail="Shared portfolio link not found")
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "share_mode": True,
            "share_token": token,
            "shared_client_name": client["name"],
            "shared_client_id": client["id"],
        },
    )


@app.get("/api/health")
def health():
    return {"ok": True, "backend": storage.get_backend_status()}


@app.get("/api/clients")
def api_list_clients():
    return {"ok": True, "clients": storage.list_clients(), "backend": storage.get_backend_status()}


@app.post("/api/clients")
def api_create_client(payload: ClientCreate):
    client = storage.create_client(payload.name, payload.email, payload.phone)
    return {"ok": True, "client": client}


@app.get("/api/bookmarks")
def api_get_bookmarks(client_id: int = 1, refresh: bool = False):
    bookmarks = storage.list_bookmarks(client_id)
    if not bookmarks:
        return {"ok": True, "bookmarks": []}
    with ThreadPoolExecutor(max_workers=min(8, len(bookmarks))) as pool:
        quotes = list(pool.map(lambda b: get_stock_quote(b["symbol"], force_refresh=refresh), bookmarks))
    enriched = [{**b, "quote": q} for b, q in zip(bookmarks, quotes)]
    return {"ok": True, "bookmarks": enriched}


@app.post("/api/bookmarks")
def api_add_bookmark(payload: BookmarkCreate):
    storage.add_bookmark(payload.client_id, payload.symbol, payload.name, payload.asset_type, payload.exchange)
    return {"ok": True}


@app.delete("/api/bookmarks/{symbol}")
def api_delete_bookmark(symbol: str, client_id: int = 1):
    storage.remove_bookmark(client_id, symbol)
    return {"ok": True}


@app.get("/api/stocks/search")
def api_search_stocks(q: str = "", exchange: str = "ALL"):
    return {"ok": True, "results": search_stocks(q, exchange_filter=exchange)}


@app.get("/api/stocks/quote/{symbol}")
def api_stock_quote(symbol: str, refresh: bool = False):
    return {"ok": True, "quote": get_stock_quote(symbol, force_refresh=refresh)}


@app.get("/api/bullion/rates")
def api_bullion_rates():
    db_rates = storage.list_bullion_rates()
    return {"ok": True, **compute_live_mcx_and_vendors(db_rates)}


@app.post("/api/bullion/rates")
def api_upsert_bullion_rate(payload: BullionUpdate):
    storage.upsert_bullion_rate(payload.model_dump())
    return {"ok": True}


@app.get("/api/portfolio/{client_id}")
def api_get_portfolio(client_id: int, refresh: bool = False):
    return {"ok": True, **_enrich_portfolio(client_id, force_refresh=refresh)}


@app.post("/api/portfolio")
def api_add_holding(payload: HoldingCreate):
    holding = storage.add_holding(payload.model_dump())
    return {"ok": True, "holding": holding}


@app.put("/api/portfolio/{holding_id}")
def api_update_holding(holding_id: int, payload: HoldingCreate):
    storage.update_holding(holding_id, payload.model_dump())
    return {"ok": True}


@app.delete("/api/portfolio/{holding_id}")
def api_delete_holding(holding_id: int):
    storage.delete_holding(holding_id)
    return {"ok": True}
