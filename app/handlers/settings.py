# app/handlers/settings.py
from __future__ import annotations
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CallbackQueryHandler, CommandHandler
from app.db import DB
from app.config import SETTINGS

SETTINGS_CB_PREFIX = "settings"

def _db(context: ContextTypes.DEFAULT_TYPE) -> DB:
    return context.application.bot_data["db"]

def _get_user_settings(db: DB, user_id: int, username: str):
    # Используем существующие функции, если они у тебя уже есть:
    # get_or_create_conversation(user_id, username) -> возвращает dict с полями lang/style/save_history
    conv = db.get_or_create_conversation(user_id=user_id, username=username)
    return {
        "lang": conv.get("lang", SETTINGS.default_lang),
        "style": conv.get("style", SETTINGS.default_style),
        "save_history": bool(conv.get("save_history", 1)),
    }

def _update_user_settings(db: DB, user_id: int, updates: dict):
    db.update_conversation_settings(user_id=user_id, **updates)

def _keyboard(state: dict) -> InlineKeyboardMarkup:
    lang = state["lang"]
    style = state["style"]
    save = state["save_history"]

    lang_btn = InlineKeyboardButton(
        text=f"Язык: {'RU' if lang=='ru' else 'EN'}",
        callback_data=f"{SETTINGS_CB_PREFIX}:toggle_lang",
    )
    style_btn = InlineKeyboardButton(
        text=f"Стиль: {'detailed' if style=='detailed' else 'concise'}",
        callback_data=f"{SETTINGS_CB_PREFIX}:toggle_style",
    )
    hist_btn = InlineKeyboardButton(
        text=f"История: {'ON' if save else 'OFF'}",
        callback_data=f"{SETTINGS_CB_PREFIX}:toggle_history",
    )
    return InlineKeyboardMarkup([
        [lang_btn, style_btn],
        [hist_btn],
    ])

async def cmd_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    state = _get_user_settings(_db(context), user.id, user.username or "")
    txt = (
        "⚙️ *Настройки*\n\n"
        f"Язык: `{state['lang']}`\n"
        f"Стиль: `{state['style']}`\n"
        f"Сохранение истории: `{'on' if state['save_history'] else 'off'}`\n\n"
        "_Нажми на кнопки, чтобы переключать._"
    )
    await update.effective_message.reply_text(
        txt, reply_markup=_keyboard(state), parse_mode="Markdown"
    )

async def on_settings_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user
    db = _db(context)
    state = _get_user_settings(db, user.id, user.username or "")

    action = query.data.split(":", 1)[1]
    if action == "toggle_lang":
        state["lang"] = "en" if state["lang"] == "ru" else "ru"
        _update_user_settings(db, user.id, {"lang": state["lang"]})
    elif action == "toggle_style":
        state["style"] = "detailed" if state["style"] == "concise" else "concise"
        _update_user_settings(db, user.id, {"style": state["style"]})
    elif action == "toggle_history":
        state["save_history"] = not state["save_history"]
        _update_user_settings(db, user.id, {"save_history": int(state["save_history"])})

    txt = (
        "⚙️ *Настройки*\n\n"
        f"Язык: `{state['lang']}`\n"
        f"Стиль: `{state['style']}`\n"
        f"Сохранение истории: `{'on' if state['save_history'] else 'off'}`\n"
    )
    await query.edit_message_text(
        txt, reply_markup=_keyboard(state), parse_mode="Markdown"
    )

def register_settings_handlers(app):
    app.add_handler(CommandHandler("settings", cmd_settings))
    app.add_handler(CallbackQueryHandler(on_settings_click, pattern=rf"^{SETTINGS_CB_PREFIX}:"))
