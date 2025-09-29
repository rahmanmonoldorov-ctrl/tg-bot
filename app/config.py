# app/config.py
from __future__ import annotations
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()  # подхватит .env из корня проекта

def _split_ints(s: str) -> list[int]:
    return [int(x) for x in s.split(",") if x.strip().isdigit()]

# абсолютный путь к корню репо (…/tg-bot)
BASE_DIR = Path(__file__).resolve().parents[1]

@dataclass
class Settings:
    telegram_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    # важное: превращаем относительный путь из .env в абсолютный
    db_path: str = str((BASE_DIR / os.getenv("DB_PATH", "data/bot.db")).resolve())

    provider: str = os.getenv("PROVIDER", "yandex").lower()

    # Яндекс
    yc_folder_id: str = os.getenv("YC_FOLDER_ID", "")
    yc_iam_token: str = os.getenv("YC_IAM_TOKEN", "")
    yc_gpt_model: str = os.getenv("YC_GPT_MODEL", "yandexgpt-lite")

    # поведение
    default_lang: str = os.getenv("DEFAULT_LANG", "ru")
    default_style: str = os.getenv("DEFAULT_STYLE", "concise")
    rate_limit_seconds: float = float(os.getenv("RATE_LIMIT_SECONDS", "1"))

    # админы (опционально)
    admin_ids: list[int] = field(default_factory=lambda: _split_ints(os.getenv("ADMIN_IDS", "")))

SETTINGS = Settings()
