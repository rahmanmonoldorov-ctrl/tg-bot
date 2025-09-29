# app/main.py
import asyncio
from app.config import SETTINGS
from app.db import DB
from app.bot import build_app

async def main():
    db = DB(SETTINGS.db_path)
    await db.init_db()
    app = build_app(SETTINGS.telegram_token, db)
    await app.initialize()
    await app.start()
    print("Bot started polling…")
    try:
        await app.updater.start_polling()
        await asyncio.Event().wait()
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()

if __name__ == "__main__":
    asyncio.run(main())
