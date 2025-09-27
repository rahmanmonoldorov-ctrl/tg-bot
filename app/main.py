# app/main.py
from __future__ import annotations
import logging
import asyncio

from app.config import SETTINGS
from app.bot import build_app
from app.db import DB

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("main")


def main() -> None:
    if not SETTINGS.telegram_token:
        raise SystemExit("TELEGRAM_BOT_TOKEN не задан в .env")

    # init DB (async) в отдельном временном цикле
    db = DB(SETTINGS.db_path)
    asyncio.run(db.init_db())

    app = build_app(SETTINGS.telegram_token, db)

    # ✅ создаём и назначаем event loop для run_polling()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    logger.info("Starting bot polling…")
    app.run_polling(allowed_updates=["message", "edited_message", "callback_query"])


if __name__ == "__main__":
    main()

