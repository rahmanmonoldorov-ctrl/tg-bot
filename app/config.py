from __future__ import annotations
import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv(override=False)


def _split_ints(csv: str) -> list[int]:
    return [int(x.strip()) for x in csv.split(",") if x.strip().isdigit()] if csv else []


@dataclass(frozen=True)
class Settings:
    telegram_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    db_path: str = os.getenv("DB_PATH", "./bot.db")

    provider: str = os.getenv("PROVIDER", "gemini").lower()
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    text_model_gemini: str = os.getenv("TEXT_MODEL_GEMINI", "gemini-1.5-flash")
    vision_model_gemini: str = os.getenv("VISION_MODEL_GEMINI", "gemini-1.5-flash")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    text_model_groq: str = os.getenv("TEXT_MODEL_GROQ", "llama-3.1-70b")

    default_lang: str = os.getenv("DEFAULT_LANG", "ru")
    default_style: str = os.getenv("DEFAULT_STYLE", "concise")
    rate_limit_seconds: float = float(os.getenv("RATE_LIMIT_SECONDS", "1"))

    # ✅ фикс: используем default_factory для списка
    admin_ids: list[int] = field(
        default_factory=lambda: _split_ints(os.getenv("ADMIN_IDS", ""))
    )
    # app/config.py — ДОБАВИТЬ внутри Settings
    provider: str = os.getenv("PROVIDER", "yandex").lower()

    # Yandex Cloud
    yc_folder_id: str = os.getenv("YC_FOLDER_ID", "")
    yc_iam_token: str = os.getenv("YC_IAM_TOKEN", "")
    yc_gpt_model: str = os.getenv("YC_GPT_MODEL", "yandexgpt-lite")

    # Defaults
    default_lang: str = os.getenv("DEFAULT_LANG", "ru")
    default_style: str = os.getenv("DEFAULT_STYLE", "concise")
    rate_limit_seconds: int = int(os.getenv("RATE_LIMIT_SECONDS", "1"))

    # DB
    db_path: str = os.getenv("DB_PATH", "./bot.db")


SETTINGS = Settings()
