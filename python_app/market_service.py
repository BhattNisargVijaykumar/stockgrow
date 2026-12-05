"""
Market Data Service for StockGrow.
Fetches live NSE/BSE stock quotes, searches tickers, and computes/fetches
MCX & Ahmedabad local jeweller (Tanishq, Kalyan, Manek Chowk, etc.) gold/silver rates.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any

import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

# Curated popular Indian stocks (used for quick search & offline fallback)
POPULAR_STOCKS: dict[str, dict[str, Any]] = {
    "RELIANCE.NS": {"name": "Reliance Industries Ltd", "exchange": "NSE", "price": 1284.50, "prev_close": 1269.20, "sector": "Energy"},
    "TCS.NS": {"name": "Tata Consultancy Services", "exchange": "NSE", "price": 3892.40, "prev_close": 3918.00, "sector": "IT"},
    "HDFCBANK.NS": {"name": "HDFC Bank Ltd", "exchange": "NSE", "price": 1712.80, "prev_close": 1695.40, "sector": "Banking"},
    "INFY.NS": {"name": "Infosys Ltd", "exchange": "NSE", "price": 1845.25, "prev_close": 1829.00, "sector": "IT"},
    "TATAMOTORS.NS": {"name": "Tata Motors Ltd", "exchange": "NSE", "price": 842.60, "prev_close": 861.10, "sector": "Auto"},
    "SBIN.NS": {"name": "State Bank of India", "exchange": "NSE", "price": 818.90, "prev_close": 809.50, "sector": "Banking"},
    "ITC.NS": {"name": "ITC Ltd", "exchange": "NSE", "price": 476.35, "prev_close": 472.80, "sector": "FMCG"},
    "ICICIBANK.NS": {"name": "ICICI Bank Ltd", "exchange": "NSE", "price": 1298.40, "prev_close": 1285.00, "sector": "Banking"},
    "TITAN.NS": {"name": "Titan Company Ltd (Tanishq)", "exchange": "NSE", "price": 3425.00, "prev_close": 3398.50, "sector": "Consumer"},
    "KALYANKJIL.NS": {"name": "Kalyan Jewellers India Ltd", "exchange": "NSE", "price": 564.20, "prev_close": 558.40, "sector": "Jewellery"},
    "BHARTIARTL.NS": {"name": "Bharti Airtel Ltd", "exchange": "NSE", "price": 1624.75, "prev_close": 1610.00, "sector": "Telecom"},
    "LT.NS": {"name": "Larsen & Toubro Ltd", "exchange": "NSE", "price": 3590.10, "prev_close": 3612.00, "sector": "Infra"},
    "ASIANPAINT.NS": {"name": "Asian Paints Ltd", "exchange": "NSE", "price": 2480.30, "prev_close": 2505.00, "sector": "Consumer"},
    "MARUTI.NS": {"name": "Maruti Suzuki India Ltd", "exchange": "NSE", "price": 12140.00, "prev_close": 12050.00, "sector": "Auto"},
    "SUNPHARMA.NS": {"name": "Sun Pharmaceutical Ind", "exchange": "NSE", "price": 1815.60, "prev_close": 1799.20, "sector": "Pharma"},
    "ADANIENT.NS": {"name": "Adani Enterprises Ltd", "exchange": "NSE", "price": 2512.45, "prev_close": 2490.00, "sector": "Conglomerate"},
    "BAJFINANCE.NS": {"name": "Bajaj Finance Ltd", "exchange": "NSE", "price": 7120.00, "prev_close": 7065.00, "sector": "Finance"},
}

DEFAULT_BULLION_VENDORS = [
    {
        "source_name": "MCX India (Futures)",
        "category": "MCX",
        "city": "Mumbai / National",
        "gold_24k_10g": 78450.00,
        "gold_22k_10g": 71910.00,
        "gold_18k_10g": 58840.00,
        "silver_1kg": 93200.00,
        "making_charge_note": "Spot / Futures Benchmark (Excl. GST)",
        "spread_24k": 0,
        "spread_silver": 0,
    },
    {
        "source_name": "Manek Chowk Bullion",
        "category": "AHMEDABAD_LOCAL",
        "city": "Ahmedabad",
        "gold_24k_10g": 78600.00,
        "gold_22k_10g": 72050.00,
        "gold_18k_10g": 58950.00,
        "silver_1kg": 93500.00,
        "making_charge_note": "Local Bullion Cash/RTGS Rate",
        "spread_24k": 150,
        "spread_silver": 300,
    },
    {
        "source_name": "Zaveri Bazaar Ahmedabad",
        "category": "AHMEDABAD_LOCAL",
        "city": "Ahmedabad",
        "gold_24k_10g": 78650.00,
        "gold_22k_10g": 72100.00,
        "gold_18k_10g": 58990.00,
        "silver_1kg": 93600.00,
        "making_charge_note": "Local Wholesale Rate",
        "spread_24k": 200,
        "spread_silver": 400,
    },
    {
        "source_name": "Tanishq (C.G. Road)",
        "category": "BRANDED",
        "city": "Ahmedabad",
        "gold_24k_10g": 79850.00,
        "gold_22k_10g": 73200.00,
        "gold_18k_10g": 59900.00,
        "silver_1kg": 95400.00,
        "making_charge_note": "Making charges 8% - 14% extra",
        "spread_24k": 1400,
        "spread_silver": 2200,
    },
    {
        "source_name": "Kalyan Jewellers (SG Highway)",
        "category": "BRANDED",
        "city": "Ahmedabad",
        "gold_24k_10g": 79600.00,
        "gold_22k_10g": 72980.00,
        "gold_18k_10g": 59720.00,
        "silver_1kg": 95100.00,
        "making_charge_note": "Making charges 7% - 12% extra",
        "spread_24k": 1150,
        "spread_silver": 1900,
    },
    {
        "source_name": "Malabar Gold (Satellite)",
        "category": "BRANDED",
        "city": "Ahmedabad",
        "gold_24k_10g": 79500.00,
        "gold_22k_10g": 72890.00,
        "gold_18k_10g": 59650.00,
        "silver_1kg": 94900.00,
        "making_charge_note": "One India One Gold Rate",
        "spread_24k": 1050,
        "spread_silver": 1700,
    },
    {
        "source_name": "Joyalukkas (Prahlad Nagar)",
        "category": "BRANDED",
        "city": "Ahmedabad",
        "gold_24k_10g": 79550.00,
        "gold_22k_10g": 72920.00,
        "gold_18k_10g": 59680.00,
        "silver_1kg": 95000.00,
        "making_charge_note": "Making charges 6.5% - 12% extra",
        "spread_24k": 1100,
        "spread_silver": 1800,
    },
]

_QUOTE_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_BULLION_CACHE: tuple[float, dict[str, Any]] | None = None
CACHE_TTL_SECONDS = 60


def _fetch_yahoo_chart(symbol: str) -> dict[str, Any] | None:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1d&range=3mo"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=2.5)
        if resp.status_code != 200:
            return None
        data = resp.json()
        result = data.get("chart", {}).get("result")
        if not result:
            return None
        node = result[0]
        meta = node.get("meta", {})
        price = meta.get("regularMarketPrice")
        if price is None:
            return None
        price = float(price)

        timestamps = node.get("timestamp") or []
        raw_closes = (node.get("indicators", {}).get("quote") or [{}])[0].get("close") or []
        points = [(ts, float(c)) for ts, c in zip(timestamps, raw_closes) if c is not None]
        closes = [c for _, c in points]

        prev_close = meta.get("previousClose")
        if prev_close is None:
            if len(closes) >= 2:
                prev_close = closes[-2]
            else:
                prev_close = meta.get("chartPreviousClose") or price
        prev_close = float(prev_close)

        change = round(price - prev_close, 2)
        change_pct = round((change / prev_close) * 100, 2) if prev_close else 0.0

        now_ts = time.time()
        def _avg_since(days: int) -> float:
            cutoff = now_ts - (days * 86400)
            vals = [c for ts, c in points if ts >= cutoff]
            if not vals:
                vals = closes[-days:] if closes else [price]
            return round(sum(vals) / len(vals), 2)

        avg_15d = _avg_since(15)
        avg_1m = _avg_since(30)
        avg_3m = _avg_since(90)

        def _pct(avg: float) -> float:
            return round(((price - avg) / avg) * 100, 2) if avg else 0.0

        return {
            "symbol": symbol.upper(),
            "name": meta.get("longName") or meta.get("shortName") or POPULAR_STOCKS.get(symbol.upper(), {}).get("name", symbol.upper()),
            "exchange": meta.get("exchangeName", "NSE"),
            "currency": meta.get("currency", "INR"),
            "price": round(price, 2),
            "prev_close": round(prev_close, 2),
            "change": change,
            "change_pct": change_pct,
            "avg_15d": avg_15d,
            "pct_vs_15d": _pct(avg_15d),
            "avg_1m": avg_1m,
            "pct_vs_1m": _pct(avg_1m),
            "avg_3m": avg_3m,
            "pct_vs_3m": _pct(avg_3m),
            "day_high": round(float(meta.get("regularMarketDayHigh") or price), 2),
            "day_low": round(float(meta.get("regularMarketDayLow") or price), 2),
            "is_live": True,
            "updated_at": datetime.now().strftime("%H:%M:%S"),
        }
    except Exception:
        return None


def get_stock_quote(symbol: str, force_refresh: bool = False) -> dict[str, Any]:
    sym = symbol.strip().upper()
    now = time.time()
    if not force_refresh and sym in _QUOTE_CACHE:
        ts, cached = _QUOTE_CACHE[sym]
        if now - ts < CACHE_TTL_SECONDS:
            return cached

    live = _fetch_yahoo_chart(sym)
    if live:
        _QUOTE_CACHE[sym] = (now, live)
        return live

    # Fallback to reference data
    base = POPULAR_STOCKS.get(sym)
    fallback_exchange = "BSE" if sym.endswith(".BO") else "NSE"
    if not base and sym.endswith(".BO"):
        base = POPULAR_STOCKS.get(sym[:-3] + ".NS")
    if base:
        price = base["price"]
        prev_close = base["prev_close"]
        change = round(price - prev_close, 2)
        change_pct = round((change / prev_close) * 100, 2) if prev_close else 0.0
        quote = {
            "symbol": sym,
            "name": base["name"],
            "exchange": fallback_exchange if sym.endswith((".BO", ".NS")) else base["exchange"],
            "currency": "INR",
            "price": price,
            "prev_close": prev_close,
            "change": change,
            "change_pct": change_pct,
            "avg_15d": round(price * 0.992, 2),
            "pct_vs_15d": 0.81,
            "avg_1m": round(price * 0.985, 2),
            "pct_vs_1m": 1.52,
            "avg_3m": round(price * 0.965, 2),
            "pct_vs_3m": 3.63,
            "day_high": round(price * 1.012, 2),
            "day_low": round(price * 0.988, 2),
            "is_live": False,
            "updated_at": datetime.now().strftime("%H:%M:%S"),
        }
        _QUOTE_CACHE[sym] = (now, quote)
        return quote

    return {
        "symbol": sym,
        "name": sym,
        "exchange": "NSE",
        "currency": "INR",
        "price": 0.0,
        "prev_close": 0.0,
        "change": 0.0,
        "change_pct": 0.0,
        "day_high": 0.0,
        "day_low": 0.0,
        "is_live": False,
        "error": "Quote unavailable offline",
        "updated_at": datetime.now().strftime("%H:%M:%S"),
    }


def search_stocks(query: str, exchange_filter: str = "ALL") -> list[dict[str, Any]]:
    """
    Search Indian stocks across both NSE (.NS) and BSE (.BO) using Yahoo Finance
    public search API, with local fallback if offline.
    """
    q = query.strip()
    ex_filter = exchange_filter.strip().upper()

    if not q:
        results = []
        for sym, info in POPULAR_STOCKS.items():
            base = sym.replace(".NS", "").replace(".BO", "")
            if ex_filter in ("ALL", "NSE"):
                results.append({"symbol": f"{base}.NS", "name": info["name"], "exchange": "NSE", "sector": info["sector"]})
            if ex_filter in ("ALL", "BSE"):
                results.append({"symbol": f"{base}.BO", "name": info["name"], "exchange": "BSE", "sector": info["sector"]})
        return results[:24]

    # Try Yahoo Finance search first (region=IN prioritizes Indian NSE & BSE stocks)
    try:
        url = (
            f"https://query1.finance.yahoo.com/v1/finance/search"
            f"?q={requests.utils.quote(q)}&quotesCount=50&newsCount=0&lang=en-IN&region=IN"
        )
        resp = requests.get(url, headers=HEADERS, timeout=3)
        if resp.status_code == 200:
            quotes = resp.json().get("quotes", [])
            indian_results = []
            other_results = []
            seen = set()

            for item in quotes:
                sym = (item.get("symbol") or "").upper()
                if not sym or sym in seen:
                    continue
                if item.get("quoteType") not in ("EQUITY", "ETF", "INDEX", None):
                    continue

                exch_disp = (item.get("exchDisp") or item.get("exchange") or "").upper()
                is_nse = sym.endswith(".NS") or exch_disp in ("NSE", "NSI")
                is_bse = sym.endswith(".BO") or exch_disp in ("BSE", "BOM")

                if is_nse:
                    exch_label = "NSE"
                elif is_bse:
                    exch_label = "BSE"
                else:
                    exch_label = exch_disp or "GLOBAL"

                name = item.get("longname") or item.get("shortname") or sym
                sector = item.get("sector") or "Equity"

                # Map Indian NSE <-> BSE counterparts so single-exchange filters still show all Indian matches
                if ex_filter == "NSE" and is_bse:
                    ns_sym = sym[:-3] + ".NS"
                    if ns_sym not in seen:
                        seen.add(ns_sym)
                        indian_results.append({"symbol": ns_sym, "name": name, "exchange": "NSE", "sector": sector})
                    continue
                if ex_filter == "BSE" and is_nse:
                    bo_sym = sym[:-3] + ".BO"
                    if bo_sym not in seen:
                        seen.add(bo_sym)
                        indian_results.append({"symbol": bo_sym, "name": name, "exchange": "BSE", "sector": sector})
                    continue

                if ex_filter == "NSE" and exch_label != "NSE":
                    continue
                if ex_filter == "BSE" and exch_label != "BSE":
                    continue

                entry = {
                    "symbol": sym,
                    "name": name,
                    "exchange": exch_label,
                    "sector": sector,
                }
                seen.add(sym)
                if exch_label in ("NSE", "BSE"):
                    indian_results.append(entry)
                else:
                    other_results.append(entry)

            # For ALL filter, include NSE/BSE counterparts if only one was returned
            if ex_filter == "ALL":
                counterparts = []
                for r in indian_results:
                    if r["symbol"].endswith(".NS"):
                        bo_sym = r["symbol"][:-3] + ".BO"
                        if bo_sym not in seen:
                            seen.add(bo_sym)
                            counterparts.append({**r, "symbol": bo_sym, "exchange": "BSE"})
                    elif r["symbol"].endswith(".BO"):
                        ns_sym = r["symbol"][:-3] + ".NS"
                        if ns_sym not in seen:
                            seen.add(ns_sym)
                            counterparts.append({**r, "symbol": ns_sym, "exchange": "NSE"})
                indian_results.extend(counterparts)

            combined = indian_results if indian_results else other_results
            if combined:
                return combined[:50]
    except Exception:
        pass

    # Local search fallback (returns both NSE and BSE)
    q_low = q.lower()
    matches = []
    for sym, info in POPULAR_STOCKS.items():
        base = sym.replace(".NS", "").replace(".BO", "")
        if q_low in sym.lower() or q_low in info["name"].lower() or q_low in info["sector"].lower():
            if ex_filter in ("ALL", "NSE"):
                matches.append({"symbol": f"{base}.NS", "name": info["name"], "exchange": "NSE", "sector": info["sector"]})
            if ex_filter in ("ALL", "BSE"):
                matches.append({"symbol": f"{base}.BO", "name": info["name"], "exchange": "BSE", "sector": info["sector"]})
    return matches[:12]


def compute_live_mcx_and_vendors(db_rates: list[dict[str, Any]] | None = None, force_refresh: bool = False) -> dict[str, Any]:
    """
    Computes live MCX-equivalent Gold (24K/22K/18K per 10g) & Silver (per 1kg)
    using international COMEX Gold (GC=F), Silver (SI=F), and USD/INR (USDINR=X),
    calibrated with Indian customs/GST parity, and derives Ahmedabad vendor rates.
    Cached for 60s and fetched in parallel for fast initial page loads.
    """
    global _BULLION_CACHE
    now = time.time()
    if not force_refresh and not db_rates and _BULLION_CACHE and (now - _BULLION_CACHE[0] < CACHE_TTL_SECONDS):
        return _BULLION_CACHE[1]

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_gold = pool.submit(_fetch_yahoo_chart, "GC=F")
        f_silver = pool.submit(_fetch_yahoo_chart, "SI=F")
        f_fx = pool.submit(_fetch_yahoo_chart, "USDINR=X")
        gold_usd = f_gold.result()
        silver_usd = f_silver.result()
        usdinr = f_fx.result()

    is_live = bool(gold_usd and silver_usd and usdinr)

    if is_live:
        # 1 troy ounce = 31.1034768 grams
        # Indian landed parity factor ~ 1.095 (import duty + 3% GST + local premium)
        fx = usdinr["price"]
        parity = 1.095
        mcx_24k_10g = round((gold_usd["price"] / 31.1034768) * 10 * fx * parity, -1)
        mcx_silver_1kg = round((silver_usd["price"] / 31.1034768) * 1000 * fx * parity, -1)
    else:
        mcx_24k_10g = 78450.00
        mcx_silver_1kg = 93200.00

    # Build vendor list from DB overrides or defaults
    base_vendors = DEFAULT_BULLION_VENDORS
    db_map = {r["source_name"]: r for r in (db_rates or [])}

    vendors = []
    for v in base_vendors:
        name = v["source_name"]
        if is_live:
            g24 = round(mcx_24k_10g + v["spread_24k"], -1)
            g22 = round(g24 * (22 / 24), -1)
            g18 = round(g24 * (18 / 24), -1)
            s1kg = round(mcx_silver_1kg + v["spread_silver"], -1)
        elif name in db_map:
            row = db_map[name]
            g24 = float(row["gold_24k_10g"])
            g22 = float(row["gold_22k_10g"])
            g18 = float(row["gold_18k_10g"])
            s1kg = float(row["silver_1kg"])
        else:
            g24 = v["gold_24k_10g"]
            g22 = v["gold_22k_10g"]
            g18 = v["gold_18k_10g"]
            s1kg = v["silver_1kg"]

        vendors.append({
            "source_name": name,
            "category": v["category"],
            "city": v["city"],
            "gold_24k_10g": g24,
            "gold_22k_10g": g22,
            "gold_18k_10g": g18,
            "silver_1kg": s1kg,
            "making_charge_note": db_map.get(name, {}).get("making_charge_note") or v["making_charge_note"],
            "vs_mcx_24k": round(g24 - mcx_24k_10g, 2),
        })

    # Include any custom vendors added in DB that aren't in defaults
    default_names = {v["source_name"] for v in base_vendors}
    for name, row in db_map.items():
        if name not in default_names:
            g24 = float(row["gold_24k_10g"])
            vendors.append({
                "source_name": name,
                "category": row.get("category", "AHMEDABAD_LOCAL"),
                "city": row.get("city", "Ahmedabad"),
                "gold_24k_10g": g24,
                "gold_22k_10g": float(row["gold_22k_10g"]),
                "gold_18k_10g": float(row["gold_18k_10g"]),
                "silver_1kg": float(row["silver_1kg"]),
                "making_charge_note": row.get("making_charge_note") or "",
                "vs_mcx_24k": round(g24 - mcx_24k_10g, 2),
            })

    result = {
        "is_live": is_live,
        "mcx_gold_24k_10g": mcx_24k_10g,
        "mcx_gold_22k_10g": round(mcx_24k_10g * (22 / 24), -1),
        "mcx_silver_1kg": mcx_silver_1kg,
        "usdinr": round(usdinr["price"], 2) if usdinr else 84.50,
        "updated_at": datetime.now().strftime("%d %b %Y, %H:%M:%S"),
        "vendors": vendors,
    }
    if not db_rates:
        _BULLION_CACHE = (now, result)
    return result
