from __future__ import annotations
import logging
from telegram.ext import Application, CommandHandler
from app.handlers.start import start, help_command

logger = logging.getLogger(__name__)

def build_app(telegram_token: str) -> Application:
    app = Application.builder().token(telegram_token).build()

    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))

    # Ошибки
    async def error_handler(update, context):
        logger.exception("Unhandled error", exc_info=context.error)
        try:
            if update and update.effective_message:
                await update.effective_message.reply_text("Упс, что-то пошло не так. Уже чиним 🔧")
        except Exception:
            pass
    app.add_error_handler(error_handler)

    return app
