@echo off
echo Starting StockGrow Portfolio & Bullion Terminal...
cd /d "%~dp0python_app"
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --reload
pause
