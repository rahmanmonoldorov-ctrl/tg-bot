# app/handlers/photo.py
from __future__ import annotations

import logging
from io import BytesIO
from typing import Optional

from telegram import Update
from telegram.ext import ContextTypes

from app.db import DB
from app.config import SETTINGS
from app.ai import answer_about_image
from app.utils import split_into_chunks

logger = logging.getLogger(__name__)


def _db(context: ContextTypes.DEFAULT_TYPE) -> DB:
    return context.application.bot_data["db"]


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработка входящего фото:
    - скачиваем bytes
    - (опционально) уменьшаем изображение для экономии памяти/времени
    - вызываем answer_about_image (BLIP + OCR + Yandex GPT)
    - показываем пользователю результат по частям
    - сохраняем запись в БД
    """
    user = update.effective_user
    message = update.effective_message

    caption: Optional[str] = (message.caption or "").strip() or None

    # Берем максимальный размер фото (последний элемент)
    tg_photo = message.photo[-1]
    file = await context.bot.get_file(tg_photo.file_id)
    image_bytes = await file.download_as_bytearray()
    raw_bytes = bytes(image_bytes)

    # UX: быстрый фидбек
    status_msg = await message.reply_text("📷 Принял фото. Обработка…")

    # (необязательно) даунскейл изображения для BLIP — уменьшает память/время
    # Если хочешь оставить оригинал — закомментируй блок ниже.
    try:
        from PIL import Image  # локальный импорт, чтобы не поднимать зависимость, если не нужно
        with Image.open(BytesIO(raw_bytes)).convert("RGB") as img:
            max_side = max(img.size)
            if max_side > 1600:
                ratio = 1600.0 / max_side
                new_size = (int(img.width * ratio), int(img.height * ratio))
                img = img.resize(new_size, Image.LANCZOS)
                buf = BytesIO()
                img.save(buf, format="JPEG", quality=92, optimize=True)
                raw_bytes = buf.getvalue()
    except Exception as e:
        # Если не смогли уменьшить — это не критично, идем дальше.
        logger.warning("Downscale failed: %s", e)

    try:
        ai = answer_about_image(
            raw_bytes,
            caption,  # None если подписи не было
            lang=SETTINGS.default_lang,
            style=SETTINGS.default_style,
        )
        answer = ai.get("text") or "Пустой ответ 🤷"

        # Покажем итог
        await status_msg.delete()
        for chunk in split_into_chunks(answer):
            await message.reply_text(chunk)

        # Сохраняем запись в БД (не прерываем UX, ошибку просто логируем)
        try:
            await _db(context).save_message(
                user_id=user.id,
                username=user.username,
                msg_type="multimodal" if caption else "photo",
                content=caption or "",
                ai_response=answer,
                file_id=tg_photo.file_id,
            )
        except Exception as db_err:
            logger.warning("DB save_message failed: %s", db_err)

    except Exception as e:
        logger.exception("handle_photo failed: %s", e)
        try:
            await status_msg.delete()
        except Exception:
            pass
        await message.reply_text(
            "⚠️ Не удалось обработать фото. Попробуйте ещё раз позже "
            "или отправьте текстовый вопрос."
        )
