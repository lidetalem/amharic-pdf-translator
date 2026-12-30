"""Desktop application entry point: python main.py"""
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from dotenv import load_dotenv  # noqa: E402

from desktop.gui import App  # noqa: E402

load_dotenv()
Path("logs").mkdir(exist_ok=True)
logging.basicConfig(filename="logs/app.log", level=logging.WARNING,
                    format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
App().mainloop()
