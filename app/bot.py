# app/bot.py
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
from app.handlers.start import register_start_handlers
from app.handlers.common import register_common_handlers
from app.handlers.photo import register_photo_handler
from app.db import DB

def build_app(telegram_token: str, db: DB) -> Application:
    app = Application.builder().token(telegram_token).build()
    app.bot_data["db"] = db

    register_start_handlers(app)
    register_common_handlers(app)
    register_photo_handler(app)

    async def error_handler(update, context: ContextTypes.DEFAULT_TYPE):
        try:
            if update and update.effective_message:
                await update.effective_message.reply_text("Упс, что-то пошло не так. Уже чиним 🛠️")
        except Exception:
            pass

    app.add_error_handler(error_handler)
    return app
