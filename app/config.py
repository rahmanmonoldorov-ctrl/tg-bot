# app/config.py
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

def _split_ints(s: str) -> list[int]:
    if not s:
        return []
    out = []
    for p in s.replace(",", " ").split():
        try:
            out.append(int(p))
        except Exception:
            pass
    return out

@dataclass
class Settings:
    telegram_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    db_path: str = os.getenv("DB_PATH", "./data/bot.db")

    default_lang: str = os.getenv("DEFAULT_LANG", "ru")
    default_style: str = os.getenv("DEFAULT_STYLE", "detailed")  # detailed | concise

    yc_folder_id: str = os.getenv("YC_FOLDER_ID", "")
    yc_iam_token: str = os.getenv("YC_IAM_TOKEN", "")
    yc_gpt_model: str = os.getenv("YC_GPT_MODEL", "yandexgpt-lite")

SETTINGS = Settings()
