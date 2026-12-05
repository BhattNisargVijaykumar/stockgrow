# StockGrow — Personal & Client Portfolio + MCX/Ahmedabad Bullion UI

A modern Python (FastAPI + Tailwind + Chart.js) UI backed by a PHP + MySQL (`phpMyAdmin`) REST API for tracking:
- **Personal & Client Stock Portfolios** with instant green/red **Profit & Negative (Loss)** indicators and interactive charts.
- **Bookmarked Stocks** (pinned first) + **Live Stock Search & Quote Fetcher** (NSE/BSE).
- **MCX & Ahmedabad Gold/Silver Rates** comparing MCX futures parity with **Tanishq, Kalyan Jewellers, Malabar Gold, Joyalukkas, Manek Chowk Bullion, and Zaveri Bazaar Ahmedabad**.
- **Shareable Read-Only Client Links** (`/share/<token>`) so you can share live portfolio reports with clients.

---

## Project Structure

- `database.sql` — MySQL schema & seed data for **phpMyAdmin**
- `php_backend/` — PHP PDO REST API (`config.php`, `api/clients.php`, `api/bookmarks.php`, `api/portfolio.php`, `api/bullion.php`)
- `python_app/` — Python FastAPI UI & market data service (`app.py`, `market_service.py`, `storage.py`, `templates/index.html`)
- `start.bat` — One-click Windows launcher for the Python UI

---

## Setup with XAMPP & phpMyAdmin

1. **Start Apache & MySQL** in the **XAMPP Control Panel**.
2. **Import the database in phpMyAdmin**:
   - Open `http://localhost/phpmyadmin`
   - Click **Import** → Choose `f:\stockGrow\database.sql` → Click **Go**.
3. **Connect the PHP backend**:
   - Copy (or symlink) `f:\stockGrow\php_backend` to `C:\xampp\htdocs\stockgrow\php_backend`
   - Verify it works by visiting: `http://localhost/stockgrow/php_backend/api/clients.php`
   - *(Optional)* If you host `php_backend` at a different URL, set `PHP_API_URL` before running Python.
4. **Run the Python UI**:
   - Double-click `start.bat` (or run `python -m uvicorn app:app --port 8000` inside `python_app/`)
   - Open `http://127.0.0.1:8000` in your browser.

> **Note:** If XAMPP/MySQL is not running yet, StockGrow automatically runs in **Local SQLite Mode** so you can still preview and test every screen immediately, and switches to **PHP + MySQL (phpMyAdmin)** automatically as soon as XAMPP is started.
