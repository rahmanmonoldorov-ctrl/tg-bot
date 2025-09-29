# app/main.py
import asyncio
import signal

from app.config import SETTINGS
from app.db import DB
from app.bot import build_app


async def main():
    db = DB(SETTINGS.db_path)
    await db.init_db()

    app = build_app(SETTINGS.telegram_token, db)

    # Ручной жизненный цикл + updater.polling
    await app.initialize()
    await app.start()

    # Запускаем polling (как у тебя в рабочем варианте)
    await app.updater.start_polling()

    print("🚀 Bot started. Press Ctrl+C to stop…")

    # Ожидаем сигнал остановки
    stop_event = asyncio.Event()

    def _stop(*_):
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _stop)
        except NotImplementedError:
            # Windows: сигнал-хэндлеры могут быть недоступны — отловим KeyboardInterrupt ниже
            pass

    try:
        # Ждём Ctrl+C / SIGTERM
        await stop_event.wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        # Корректно останавливаемся (важен порядок)
        try:
            await app.updater.stop()
        except Exception:
            pass
        await app.stop()
        await app.shutdown()
        print("🛑 Bot stopped cleanly.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        # На случай если Ctrl+C прилетит до запуска цикла
        pass
