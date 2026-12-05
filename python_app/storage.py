"""
Storage Adapter for StockGrow.
Uses the PHP + MySQL (phpMyAdmin) REST backend when available,
and seamlessly falls back to local SQLite if XAMPP/PHP is not running yet.
"""

from __future__ import annotations

import os
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Any

import requests

PHP_API_URL = os.getenv("PHP_API_URL", "http://127.0.0.1/stockgrow/php_backend/api").rstrip("/")
IS_VERCEL = bool(os.getenv("VERCEL"))
DEFAULT_DB_PATH = Path("/tmp/stockgrow_local.db") if IS_VERCEL else (Path(__file__).resolve().parent / "stockgrow_local.db")
SQLITE_PATH = Path(os.getenv("SQLITE_PATH", str(DEFAULT_DB_PATH)))


class StorageAdapter:
    def __init__(self) -> None:
        self._php_ok: bool | None = None
        self._php_checked_at: float = 0.0
        self._init_sqlite()

    def _init_sqlite(self) -> None:
        conn = sqlite3.connect(SQLITE_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                share_token TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL DEFAULT 1,
                symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                asset_type TEXT NOT NULL DEFAULT 'STOCK',
                exchange TEXT NOT NULL DEFAULT 'NSE',
                display_order INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(client_id, symbol)
            );
            CREATE TABLE IF NOT EXISTS portfolio_holdings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL DEFAULT 1,
                symbol TEXT NOT NULL,
                asset_name TEXT NOT NULL,
                asset_type TEXT NOT NULL DEFAULT 'STOCK',
                vendor_or_exchange TEXT NOT NULL DEFAULT 'NSE',
                quantity REAL NOT NULL,
                buy_price REAL NOT NULL,
                buy_date TEXT NOT NULL,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS bullion_rates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_name TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL DEFAULT 'AHMEDABAD_LOCAL',
                city TEXT NOT NULL DEFAULT 'Ahmedabad',
                gold_24k_10g REAL NOT NULL,
                gold_22k_10g REAL NOT NULL,
                gold_18k_10g REAL NOT NULL,
                silver_1kg REAL NOT NULL,
                making_charge_note TEXT
            );
            CREATE TABLE IF NOT EXISTS price_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL DEFAULT 1,
                symbol TEXT NOT NULL,
                asset_name TEXT NOT NULL,
                asset_type TEXT NOT NULL DEFAULT 'STOCK',
                condition TEXT NOT NULL DEFAULT 'ABOVE',
                target_price REAL NOT NULL,
                is_triggered INTEGER NOT NULL DEFAULT 0,
                triggered_at TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS notification_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER NOT NULL DEFAULT 1,
                symbol TEXT NOT NULL,
                asset_name TEXT NOT NULL,
                condition TEXT NOT NULL,
                target_price REAL NOT NULL,
                triggered_price REAL NOT NULL,
                channel TEXT NOT NULL DEFAULT 'Browser',
                message TEXT NOT NULL,
                sent_at TEXT NOT NULL
            );
            """
        )

        # Seed default client only if empty (no default bookmarks or holdings)
        if cur.execute("SELECT COUNT(*) FROM clients").fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO clients (id, name, email, phone, share_token) VALUES (?, ?, ?, ?, ?)",
                (1, "My Personal Portfolio", "owner@stockgrow.local", "+91-9876543210", "personal-portfolio-2026"),
            )
        conn.commit()
        conn.close()

    def _php_request(self, method: str, endpoint: str, **kwargs: Any) -> dict[str, Any] | None:
        if IS_VERCEL and "PHP_API_URL" not in os.environ:
            return None
        now = time.time()
        # Skip repeated network probes for 30s if PHP/MySQL is offline
        if self._php_ok is False and (now - self._php_checked_at) < 30:
            return None

        url = f"{PHP_API_URL}/{endpoint}"
        try:
            resp = requests.request(method, url, timeout=0.35, **kwargs)
            if resp.status_code < 500:
                data = resp.json()
                if isinstance(data, dict) and data.get("ok"):
                    self._php_ok = True
                    self._php_checked_at = now
                    return data
        except Exception:
            pass
        self._php_ok = False
        self._php_checked_at = now
        return None

    def get_backend_status(self) -> dict[str, Any]:
        res = self._php_request("GET", "clients.php")
        if res is not None:
            return {"mode": "php_mysql", "label": "PHP + MySQL (phpMyAdmin)", "php_api_url": PHP_API_URL}
        return {"mode": "sqlite_fallback", "label": "Local SQLite (Start XAMPP for MySQL)", "php_api_url": PHP_API_URL}

    # --- Clients ---
    def list_clients(self) -> list[dict[str, Any]]:
        res = self._php_request("GET", "clients.php")
        if res is not None:
            return res.get("clients", [])
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(r) for r in conn.execute("SELECT * FROM clients ORDER BY id ASC").fetchall()]

    def get_client_by_token(self, token: str) -> dict[str, Any] | None:
        res = self._php_request("GET", "clients.php", params={"share_token": token})
        if res is not None:
            return res.get("client")
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM clients WHERE share_token = ?", (token,)).fetchone()
            return dict(row) if row else None

    def create_client(self, name: str, email: str | None = None, phone: str | None = None) -> dict[str, Any]:
        res = self._php_request("POST", "clients.php", json={"name": name, "email": email, "phone": phone})
        if res is not None and res.get("client"):
            return res["client"]
        token = secrets.token_hex(8)
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(
                "INSERT INTO clients (name, email, phone, share_token) VALUES (?, ?, ?, ?)",
                (name, email, phone, token),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM clients WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    # --- Bookmarks ---
    def list_bookmarks(self, client_id: int = 1) -> list[dict[str, Any]]:
        res = self._php_request("GET", "bookmarks.php", params={"client_id": client_id})
        if res is not None:
            return res.get("bookmarks", [])
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM bookmarks WHERE client_id = ? ORDER BY display_order ASC, id ASC",
                (client_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def add_bookmark(self, client_id: int, symbol: str, name: str, asset_type: str = "STOCK", exchange: str = "NSE") -> None:
        res = self._php_request(
            "POST",
            "bookmarks.php",
            json={"client_id": client_id, "symbol": symbol, "name": name, "asset_type": asset_type, "exchange": exchange},
        )
        if res is not None:
            return
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.execute(
                """
                INSERT INTO bookmarks (client_id, symbol, name, asset_type, exchange, display_order)
                VALUES (?, ?, ?, ?, ?, 0)
                ON CONFLICT(client_id, symbol) DO UPDATE SET name = excluded.name, exchange = excluded.exchange
                """,
                (client_id, symbol.upper(), name, asset_type, exchange),
            )
            conn.commit()

    def remove_bookmark(self, client_id: int, symbol: str) -> None:
        res = self._php_request("DELETE", "bookmarks.php", params={"client_id": client_id, "symbol": symbol})
        if res is not None:
            return
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.execute("DELETE FROM bookmarks WHERE client_id = ? AND symbol = ?", (client_id, symbol.upper()))
            conn.commit()

    # --- Portfolio Holdings ---
    def list_holdings(self, client_id: int = 1) -> list[dict[str, Any]]:
        res = self._php_request("GET", "portfolio.php", params={"client_id": client_id})
        if res is not None:
            return res.get("holdings", [])
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM portfolio_holdings WHERE client_id = ? ORDER BY created_at DESC, id DESC",
                (client_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def add_holding(self, payload: dict[str, Any]) -> dict[str, Any]:
        res = self._php_request("POST", "portfolio.php", json=payload)
        if res is not None and res.get("holding"):
            return res["holding"]
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(
                """
                INSERT INTO portfolio_holdings
                (client_id, symbol, asset_name, asset_type, vendor_or_exchange, quantity, buy_price, buy_date, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(payload.get("client_id", 1)),
                    str(payload["symbol"]).upper(),
                    payload.get("asset_name") or payload["symbol"],
                    payload.get("asset_type", "STOCK"),
                    payload.get("vendor_or_exchange", "NSE"),
                    float(payload["quantity"]),
                    float(payload["buy_price"]),
                    payload.get("buy_date", "2026-01-01"),
                    payload.get("notes"),
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM portfolio_holdings WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def delete_holding(self, holding_id: int) -> None:
        res = self._php_request("DELETE", "portfolio.php", params={"id": holding_id})
        if res is not None:
            return
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.execute("DELETE FROM portfolio_holdings WHERE id = ?", (holding_id,))
            conn.commit()

    def update_holding(self, holding_id: int, payload: dict[str, Any]) -> None:
        res = self._php_request("PUT", "portfolio.php", json={"id": holding_id, **payload})
        if res is not None:
            return
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.execute(
                """
                UPDATE portfolio_holdings
                SET asset_type = ?, symbol = ?, asset_name = ?, vendor_or_exchange = ?,
                    quantity = ?, buy_price = ?, buy_date = ?, notes = ?
                WHERE id = ?
                """,
                (
                    payload.get("asset_type", "STOCK"),
                    str(payload["symbol"]).upper(),
                    payload.get("asset_name") or payload["symbol"],
                    payload.get("vendor_or_exchange", "NSE"),
                    float(payload["quantity"]),
                    float(payload["buy_price"]),
                    payload.get("buy_date", "2026-01-01"),
                    payload.get("notes"),
                    holding_id,
                ),
            )
            conn.commit()

    # --- Bullion Rates ---
    def list_bullion_rates(self) -> list[dict[str, Any]]:
        res = self._php_request("GET", "bullion.php")
        if res is not None:
            return res.get("rates", [])
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(r) for r in conn.execute("SELECT * FROM bullion_rates").fetchall()]

    def upsert_bullion_rate(self, payload: dict[str, Any]) -> None:
        res = self._php_request("POST", "bullion.php", json=payload)
        if res is not None:
            return
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.execute(
                """
                INSERT INTO bullion_rates (source_name, category, city, gold_24k_10g, gold_22k_10g, gold_18k_10g, silver_1kg, making_charge_note)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_name) DO UPDATE SET
                    gold_24k_10g = excluded.gold_24k_10g,
                    gold_22k_10g = excluded.gold_22k_10g,
                    gold_18k_10g = excluded.gold_18k_10g,
                    silver_1kg = excluded.silver_1kg,
                    making_charge_note = COALESCE(excluded.making_charge_note, making_charge_note)
                """,
                (
                    payload["source_name"],
                    payload.get("category", "AHMEDABAD_LOCAL"),
                    payload.get("city", "Ahmedabad"),
                    float(payload["gold_24k_10g"]),
                    float(payload["gold_22k_10g"]),
                    float(payload["gold_18k_10g"]),
                    float(payload["silver_1kg"]),
                    payload.get("making_charge_note"),
                ),
            )
            conn.commit()

    # --- Price Alerts ---
    def list_alerts(self, client_id: int = 1) -> list[dict[str, Any]]:
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM price_alerts WHERE client_id = ? ORDER BY is_triggered ASC, id DESC",
                (client_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def add_alert(self, payload: dict[str, Any]) -> dict[str, Any]:
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(
                """
                INSERT INTO price_alerts (client_id, symbol, asset_name, asset_type, condition, target_price)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    int(payload.get("client_id", 1)),
                    str(payload["symbol"]).upper(),
                    payload.get("asset_name") or payload["symbol"],
                    str(payload.get("asset_type", "STOCK")).upper(),
                    str(payload.get("condition", "ABOVE")).upper(),
                    float(payload["target_price"]),
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM price_alerts WHERE id = ?", (cur.lastrowid,)).fetchone()
            return dict(row)

    def delete_alert(self, alert_id: int) -> None:
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.execute("DELETE FROM price_alerts WHERE id = ?", (alert_id,))
            conn.commit()

    def mark_alert_triggered(self, alert_id: int, triggered_at: str) -> None:
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.execute(
                "UPDATE price_alerts SET is_triggered = 1, triggered_at = ? WHERE id = ?",
                (triggered_at, alert_id),
            )
            conn.commit()

    def reset_alert(self, alert_id: int) -> None:
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.execute(
                "UPDATE price_alerts SET is_triggered = 0, triggered_at = NULL WHERE id = ?",
                (alert_id,),
            )
            conn.commit()

    # --- Sent Notification Logs ---
    def list_notification_logs(self, client_id: int = 1, limit: int = 5) -> list[dict[str, Any]]:
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM notification_logs WHERE client_id = ? ORDER BY id DESC LIMIT ?",
                (client_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def add_notification_log(self, payload: dict[str, Any]) -> None:
        with sqlite3.connect(SQLITE_PATH) as conn:
            conn.execute(
                """
                INSERT INTO notification_logs
                (client_id, symbol, asset_name, condition, target_price, triggered_price, channel, message, sent_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(payload.get("client_id", 1)),
                    str(payload["symbol"]).upper(),
                    payload["asset_name"],
                    payload["condition"],
                    float(payload["target_price"]),
                    float(payload["triggered_price"]),
                    payload.get("channel", "Browser"),
                    payload["message"],
                    payload["sent_at"],
                ),
            )
            conn.commit()
