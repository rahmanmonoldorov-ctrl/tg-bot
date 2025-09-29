# app/utils.py
import time
from typing import Iterator, Tuple
import re

def escape_markdown(text: str) -> str:
    """
    Экранируем все спецсимволы для MarkdownV2
    """
    if not text:
        return ""
    escape_chars = r'_*[]()~`>#+-=|{}.!'
    return re.sub(f"([{re.escape(escape_chars)}])", r"\\\1", text)

# --- Простые утилиты ---

# Разбить длинный текст на куски < 4096 (берём 3900 на всякий)
def split_into_chunks(text: str, limit: int = 3900) -> Iterator[str]:
    text = text or ""
    if len(text) <= limit:
        yield text
        return
    start = 0
    while start < len(text):
        end = start + limit
        # старайся резать по переводу строки / пробелу
        cut = text.rfind("\n", start, end)
        if cut == -1:
            cut = text.rfind(" ", start, end)
        if cut == -1 or cut <= start:
            cut = end
        yield text[start:cut]
        start = cut

# Отправить длинный текст несколькими сообщениями
async def reply_long_text(message, text: str) -> None:
    for chunk in split_into_chunks(text):
        if chunk:
            await message.reply_text(chunk)

# --- Простейший per-user rate-limit ---

# в памяти храним "последний запрос" на пользователя
_last_hit: dict[int, float] = {}

def check_rate_limit(user_id: int, window_seconds: int) -> Tuple[bool, int]:
    """
    Возвращает (ok, wait_left).
    ok == True  -> можно обрабатывать запрос
    ok == False -> нужно подождать wait_left секунд
    """
    now = time.monotonic()
    last = _last_hit.get(user_id, 0.0)
    remain = window_seconds - (now - last)
    if remain > 0:
        return False, int(remain + 0.999)  # округлим вверх
    _last_hit[user_id] = now
    return True, 0
