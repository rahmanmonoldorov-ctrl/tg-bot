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
async def help_command(update, context):
    await update.message.reply_text(
        "/start — приветствие\n"
        "/help — список команд\n"
        "/last [N] — последние сохранённые сообщения\n"
        "Просто пришли текст или фото (с подписью или без) — отвечу с помощью ИИ."
    )
async def help_command(update, context):
    await update.message.reply_text(
        "/start — приветствие\n"
        "/help — список команд\n"
        "/last [N] — последние сохранённые сообщения\n"
        "Текстовые запросы — работают (Groq). Фото временно недоступно по региону; включим после деплоя на VPS."
    )
