# app/handlers/common.py
from __future__ import annotations
from telegram import Update
from telegram.ext import ContextTypes, MessageHandler, CommandHandler, filters

from app.config import SETTINGS
from app.db import DB
from app.ai import generate_text
from app.utils import reply_long_text, check_rate_limit

def _db(context: ContextTypes.DEFAULT_TYPE) -> DB:
    return context.application.bot_data["db"]

def register_common_handlers(app):
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(CommandHandler("last", cmd_last))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("delid", cmd_delid))

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat
    msg  = update.effective_message
    text = (msg.text or "").strip()
    if not text:
        return
    reply = await generate_text(text=text, lang=SETTINGS.default_lang, style=SETTINGS.default_style)
    await msg.reply_text(reply)

    try:
        await _db(context).save_message(
            user_id=user.id,
            username=user.username,
            chat_id=chat.id,
            msg_type="text",
            content=text,
            ai_response=reply
        )
    except Exception:
        pass

def _parse_last_arg(update: Update) -> int:
    """Поддержка /last, /last 7, /last7, /last[7]"""
    text = (update.message.text or "").strip().lower()
    import re
    m = re.search(r"/last(?:\s*(\d+)|\[(\d+)\])?$", text)
    if m:
        a, b = m.group(1), m.group(2)
        if a: return max(1, int(a))
        if b: return max(1, int(b))
    return 5

async def cmd_last(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    n = _parse_last_arg(update)
    rows = await _db(context).fetch_last_messages(limit=n, tg_id=user.id)
    if not rows:
        await update.message.reply_text("Пока ещё нет сохранённых сообщений.")
        return
    lines = []
    for r in rows[::-1]:
        dt  = r["created_at"]
        usr = r.get("username") or str(r["tg_id"])
        mt  = r.get("msg_type") or "?"
        content = (r.get("content") or "").strip()
        preview = content if len(content) <= 120 else content[:117] + "…"
        lines.append(f"{dt} @{usr} [{mt}]: {preview}")
    await update.message.reply_text("\n".join(lines))

async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    s = await _db(context).stats(user.id)
    await update.message.reply_text(
        f"Всего записей: {s['total']}\nВаших записей: {s['mine']}"
    )

async def cmd_delid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    parts = (msg.text or "").strip().split()
    if len(parts) != 2 or not parts[1].isdigit():
        await msg.reply_text("Использование: /delid <id>")
        return
    ok = await _db(context).delete_message_owned(update.effective_user.id, int(parts[1]))
    await msg.reply_text("Удалено." if ok else "Не найдено или не ваша запись.")
