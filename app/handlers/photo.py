# app/handlers/photo.py
from __future__ import annotations
from telegram import Update
from telegram.ext import ContextTypes
from app.db import DB
from app.config import SETTINGS
from app.ai import answer_about_image
from app.utils import split_into_chunks

def _db(context: ContextTypes.DEFAULT_TYPE) -> DB:
    return context.application.bot_data["db"]

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    caption = (message.caption or "").strip()

    tg_photo = message.photo[-1]
    file = await context.bot.get_file(tg_photo.file_id)
    image_bytes = await file.download_as_bytearray()

    try:
        ai = answer_about_image(
            bytes(image_bytes),
            caption or None,
            lang=SETTINGS.default_lang,
            style=SETTINGS.default_style,
        )
        answer = ai["text"] or "Пустой ответ 🤷"
        for chunk in split_into_chunks(answer):
            await message.reply_text(chunk)

    except Exception:
        await message.reply_text(
            "⚠️ Обработка фото временно недоступна из-за региональных ограничений Gemini.\n"
            "Текст работает (Groq). Фото включим после деплоя на VPS в поддерживаемом регионе."
        )
        return

    # Сохраняем запись
    try:
        await _db(context).save_message(
            user_id=user.id,
            username=user.username,
            msg_type="multimodal" if caption else "photo",
            content=caption or "",
            ai_response=answer,
            file_id=tg_photo.file_id,
        )
    except Exception:
        pass
