# app/handlers/start.py
from __future__ import annotations

from telegram import Update
from telegram.ext import ContextTypes

from app.db import DB
from app.utils import split_into_chunks


def _db(context: ContextTypes.DEFAULT_TYPE) -> DB:
    return context.application.bot_data["db"]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "Привет! Я твой AI-бот 🤖\n"
        "Отправь /help, чтобы увидеть команды."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "/start — приветствие\n"
        "/help — список команд\n"
        "/last [N] — последние сохранённые сообщения (по умолчанию 5)\n\n"
        "Также можно писать так: /last7 или /last[3]"
    )


# --------- /last ---------
def _parse_last_count(text: str) -> int:
    """
    Поддерживаем:
      /last          -> 5 (по умолчанию)
      /last7         -> 7
      /last 7        -> 7
      /last[7]       -> 7
    Ограничиваем 1..50
    """
    DEFAULT = 5
    if not text:
        return DEFAULT

    import re
    m = re.search(r"(\d+)", text)
    if not m:
        return DEFAULT

    n = int(m.group(1))
    if n < 1:
        n = DEFAULT
    if n > 50:
        n = 50
    return n


async def cmd_last(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    raw = msg.text or ""
    n = _parse_last_count(raw)

    rows = await _db(context).fetch_last_messages(limit=n)
    if not rows:
        await msg.reply_text("Пока ещё нет сохранённых сообщений.")
        return

    # Формируем читаемый список
    lines: list[str] = []
    for r in rows:
        dt = r.get("created_at", "")
        user = r.get("username") or r.get("user_id") or "user"
        msg_type = r.get("msg_type", "?")
        content = (r.get("content") or "").strip()
        preview = content[:70] + ("…" if len(content) > 70 else "")
        lines.append(f"{dt} @{user} [{msg_type}]: {preview}")

    text_out = "\n".join(lines)
    for chunk in split_into_chunks(text_out, 4000):
        await msg.reply_text(chunk)
