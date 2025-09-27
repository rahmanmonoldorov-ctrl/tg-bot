# app/handlers/common.py
from __future__ import annotations
from telegram import Update
from telegram.ext import ContextTypes
from app.db import DB
from app.config import SETTINGS
from app.ai import generate_text


def _db(context: ContextTypes.DEFAULT_TYPE) -> DB:
    return context.application.bot_data["db"]


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (update.message.text or "").strip()

    # 1) вызываем ИИ
    ai = generate_text(text, lang=SETTINGS.default_lang, style=SETTINGS.default_style)
    answer = ai["text"]

    # 2) отвечаем пользователю
    await update.message.reply_text(answer or "Пустой ответ 🤷")

    # 3) сохраняем вход и выход в messages (для отладки на этом этапе)
    try:
        await _db(context).save_message(
            user_id=user.id,
            username=user.username,
            msg_type="text",
            content=text,
            ai_response=answer,
        )
    except Exception:
        # в раннем этапе молча игнорируем сбой записи
        pass


async def cmd_last(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        n = int(context.args[0]) if context.args else 10
        n = max(1, min(n, 50))
    except Exception:
        n = 10

    rows = await _db(context).last_messages(update.effective_user.id, n)
    if not rows:
        await update.message.reply_text("Пока нет сохранённых сообщений.")
        return

    lines = []
    for mid, mtype, content, ai_resp, created in rows:
        snippet = (content or ai_resp or "").strip()
        if snippet and len(snippet) > 80:
            snippet = snippet[:80] + "…"
        lines.append(f"#{mid} • {created} • {mtype}: {snippet or '—'}")

    await update.message.reply_text("🗂 Последние сообщения:\n" + "\n".join(lines))
