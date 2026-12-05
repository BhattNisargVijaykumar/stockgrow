import sys
from pathlib import Path

# Add python_app directory to sys.path so relative imports (market_service, storage) resolve on Vercel
ROOT_DIR = Path(__file__).resolve().parent.parent
PYTHON_APP_DIR = ROOT_DIR / "python_app"
if str(PYTHON_APP_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_APP_DIR))

from app import app  # noqa: E402, F401
