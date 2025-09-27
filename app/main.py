from __future__ import annotations
import logging
from app.config import SETTINGS
from app.bot import build_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("main")
# приглушаем болтливые логгеры
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
# если что-то ещё шумит из telegram, можно так:
# logging.getLogger("telegram").setLevel(logging.INFO)       # общий уровень
# logging.getLogger("telegram.ext").setLevel(logging.INFO)  # хендлеры/приложение


def main():
    if not SETTINGS.telegram_token:
        raise SystemExit("TELEGRAM_BOT_TOKEN не задан в .env")
    app = build_app(SETTINGS.telegram_token)
    logger.info("Starting bot polling…")
    app.run_polling(allowed_updates=["message", "edited_message", "callback_query"])

if __name__ == "__main__":
    main()
