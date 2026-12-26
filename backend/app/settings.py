import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def setting(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()
