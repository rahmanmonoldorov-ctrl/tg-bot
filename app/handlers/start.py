# app/handlers/start.py
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler

def register_start_handlers(app):
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await help_command(update, context)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    txt = (
        "Привет! Я твой AI-бот 🤖\n\n"
        "/start — приветствие\n"
        "/help — список команд\n"
        "/last [N] — последние сохранённые сообщения (по умолчанию 5)\n"
        "/stats — статистика\n"
        "/delid <id> — удалить запись по id (если ваша)\n\n"
        "Просто отправь текст или фото с подписью."
    )
    await update.message.reply_text(txt)
