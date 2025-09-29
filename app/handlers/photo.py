# app/handlers/photo.py
from telegram import Update
from telegram.ext import ContextTypes, MessageHandler, filters
from app.db import DB
from app.config import SETTINGS
from app.ai import answer_about_image
from app.utils import reply_long_text, check_rate_limit

def _db(context: ContextTypes.DEFAULT_TYPE) -> DB:
    return context.application.bot_data["db"]

def register_photo_handler(app):
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat
    msg  = update.effective_message

    caption = (msg.caption or "").strip()
    tg_photo = msg.photo[-1]
    file = await context.bot.get_file(tg_photo.file_id)
    image_bytes = await file.download_as_bytearray()

    answer = await answer_about_image(
        image_bytes=bytes(image_bytes),
        hint=caption or None,
        lang=SETTINGS.default_lang,
        style=SETTINGS.default_style,
    )
    await msg.reply_text(answer)

    try:
        await _db(context).save_message(
            user_id=user.id,
            username=user.username,
            chat_id=chat.id,
            msg_type="multimodal" if caption else "photo",
            content=caption or "",
            ai_response=answer,
        )
    except Exception:
        pass
