# app/handlers/start.py
from __future__ import annotations

import re
from typing import Optional, List, Dict

from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, Application

# ---- хелпер доступа к БД (не меняй, если уже есть точно такой же) ----
def _db(context: ContextTypes.DEFAULT_TYPE):
    # В main/build_app при запуске ты кладёшь объект DB в bot_data["db"]
    # Например: application.bot_data["db"] = db
    return context.application.bot_data["db"]


# ---------------- Команды ----------------

HELP_TEXT = (
    "/start — приветствие\n"
    "/help — список команд\n"
    "/last [N] — последние сохранённые сообщения (по умолчанию 5)\n"
    "/stats — статистика\n"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(
        "Привет! Я твой AI-бот 🤖\n\n" + HELP_TEXT
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(HELP_TEXT)


def _parse_last_n(text: str) -> int:
    """
    Поддерживаем /last, /last N, /lastN, /last[N].
    Возвращаем 5 по умолчанию, ограничиваем [1..50].
    """
    text = text.strip()
    n = None

    # /last[N]
    m = re.fullmatch(r"/last\[(\d+)\]", text)
    if m:
        n = int(m.group(1))

    # /lastN
    if n is None:
        m = re.fullmatch(r"/last(\d+)", text)
        if m:
            n = int(m.group(1))

    # /last N (через аргумент)
    if n is None:
        # если команда пришла как /last 7, то PTB кладёт "7" в context.args
        # но на всякий случай парсим ещё раз из текста
        m = re.fullmatch(r"/last(?:\s+(\d+))?", text)
        if m and m.group(1):
            n = int(m.group(1))

    if n is None:
        n = 5

    if n < 1:
        n = 1
    if n > 50:
        n = 50
    return n


async def cmd_last(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    n = _parse_last_n(msg.text or "")

    rows: List[Dict] = await _db(context).fetch_last_messages(limit=n)
    if not rows:
        await msg.reply_text("Пока ещё нет сохранённых сообщений.")
        return

    lines: List[str] = []
    for r in rows:
        dt = r["created_at"]
        user = r.get("username") or str(r.get("user_id"))
        msg_type = r.get("msg_type") or "?"
        content = (r.get("content") or "").strip()
        preview = content[:70] + ("…" if len(content) > 70 else "")
        # если у тебя есть id записи, добавим его, чтобы юзер видел что удалять
        rid = r.get("id")
        if rid:
            lines.append(f"{dt}  #{rid}  @{user} [{msg_type}]: {preview}")
        else:
            lines.append(f"{dt}  @{user} [{msg_type}]: {preview}")

    await msg.reply_text("\n".join(lines))


async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    tg_id = update.effective_user.id

    data = await _db(context).stats(tg_id=tg_id)
    total = data.get("total", 0)
    mine = data.get("mine", 0)

    text = [f"Всего записей: {total}", f"Ваших записей: {mine}"]
    await msg.reply_text("\n".join(text))


# ---------- регистрация хендлеров в Application ----------
def register_start_handlers(app: Application):
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("last", cmd_last))
    app.add_handler(CommandHandler("stats", cmd_stats))
