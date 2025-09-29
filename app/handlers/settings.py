from __future__ import annotations
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from app.db import DB
from app.config import SETTINGS
import  os
AI_TIMEOUT = float(os.getenv("AI_TIMEOUT", "22"))          # сек
AI_RETRIES = int(os.getenv("AI_RETRIES", "3"))             # попытки
AI_RETRY_BASE_DELAY = float(os.getenv("AI_RETRY_BASE", "0.7"))  # сек

def _db(context: ContextTypes.DEFAULT_TYPE) -> DB:
    return context.application.bot_data["db"]

# /me — показать текущие настройки и краткую статистику
async def cmd_me(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await _db(context).touch_user(user.id, user.username)
    u = await _db(context).get_user(user.id)
    st = await _db(context).stats(user.id)
    text = (
        f"👤 Профиль\n"
        f"username: @{user.username}\n"
        f"lang: {u['lang']}\n"
        f"style: {u['style']}\n\n"
        f"📊 Статистика: мои сообщения — {st['mine']}, всего — {st['total']}"
    )
    await update.effective_message.reply_text(text)

# /setlang ru|en
async def cmd_setlang(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not context.args:
        return await update.effective_message.reply_text("Использование: /setlang ru | en")
    lang = context.args[0].lower()
    if lang not in ("ru", "en"):
        return await update.effective_message.reply_text("Допустимо только ru или en.")
    await _db(context).set_lang(user.id, lang)
    await update.effective_message.reply_text(f"✅ Язык сохранён: {lang}")

# /setstyle concise|detailed|creative
async def cmd_setstyle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not context.args:
        return await update.effective_message.reply_text("Использование: /setstyle concise | detailed | creative")
    style = context.args[0].lower()
    if style not in ("concise", "detailed", "creative"):
        return await update.effective_message.reply_text("Допустимо: concise | detailed | creative")
    await _db(context).set_style(user.id, style)
    await update.effective_message.reply_text(f"✅ Стиль сохранён: {style}")

# /stats — краткая статистика
async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    st = await _db(context).stats(user.id)
    top = "\n".join(st["top"]) if st["top"] else "—"
    await update.effective_message.reply_text(
        f"📊 Статистика\nМои сообщения: {st['mine']}\nВсего в базе: {st['total']}\nТоп активных:\n{top}"
    )

# /clear — удалить все мои сообщения
async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    deleted = await _db(context).clear_user_messages(user.id)
    await update.effective_message.reply_text(f"🧹 Удалено записей: {deleted}")

# /delid <id> — удалить конкретную запись, если она моя
async def cmd_delid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not context.args:
        return await update.effective_message.reply_text("Использование: /delid 123")
    try:
        mid = int(context.args[0])
    except ValueError:
        return await update.effective_message.reply_text("id должен быть числом.")
    ok = await _db(context).delete_message_owned(user.id, mid)
    await update.effective_message.reply_text("✅ Удалено" if ok else "Не нашёл запись или она не ваша.")

# /favlast — добавить последний мой запрос в избранное
async def cmd_favlast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    mid = await _db(context).fav_last(user.id)
    if mid is None:
        return await update.effective_message.reply_text("Пока нет сообщений для добавления в избранное.")
    await update.effective_message.reply_text(f"⭐ Добавлено в избранное сообщение id={mid}")

# /favs — показать избранное
async def cmd_favs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    rows = await _db(context).list_favs(user.id, limit=10)
    if not rows:
        return await update.effective_message.reply_text("Избранного пока нет.")
    lines = []
    for r in rows:
        preview = (r["content"] or "")[:70]
        lines.append(f"{r['message_id']} | {r['created_at']} @{r['username']} [{r['msg_type']}]: {preview}")
    await update.effective_message.reply_text("⭐ Избранное:\n" + "\n".join(lines))

def register_settings_handlers(app: Application):
    app.add_handler(CommandHandler("me", cmd_me))
    app.add_handler(CommandHandler("setlang", cmd_setlang))
    app.add_handler(CommandHandler("setstyle", cmd_setstyle))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("clear", cmd_clear))
    app.add_handler(CommandHandler("delid", cmd_delid))
    app.add_handler(CommandHandler("favlast", cmd_favlast))
    app.add_handler(CommandHandler("favs", cmd_favs))
