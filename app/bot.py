# app/bot.py
from __future__ import annotations

import logging
from telegram.ext import Application, CommandHandler, MessageHandler, filters

from app.db import DB
from app.handlers.start import start, help_command, cmd_last
from app.handlers.common import handle_text
from app.handlers.photo import handle_photo
from app.handlers.settings import register_settings_handlers

logger = logging.getLogger(__name__)

def build_app(telegram_token: str, db: DB) -> Application:
    app = Application.builder().token(telegram_token).build()
    app.bot_data["db"] = db

    # Команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("last", cmd_last))

    # Фото и текст
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    # Обработчик ошибок
    async def error_handler(update, context):
        logger.exception("Unhandled error", exc_info=context.error)
        try:
            if update and update.effective_message:
                await update.effective_message.reply_text(
                    "Упс, что-то пошло не так. Уже чиним 🛠️"
                )
        except Exception:
            pass

    app.add_error_handler(error_handler)

    # Хендлеры для настроек
    register_settings_handlers(app)

    return app
