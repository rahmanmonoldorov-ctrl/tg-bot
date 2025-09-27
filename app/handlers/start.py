from __future__ import annotations
from telegram import Update
from telegram.ext import ContextTypes

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я твой AI-бот 🤖\n"
        "Отправь /help, чтобы увидеть команды."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/start — приветствие\n"
        "/help — список команд\n"
        "Просто пришли текст или фото — позже научу это обрабатывать."
    )
