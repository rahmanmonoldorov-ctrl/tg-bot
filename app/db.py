# app/db.py
from __future__ import annotations

import aiosqlite
from typing import Any, Dict, List, Optional


class DB:
    def __init__(self, path: str):
        """
        path — путь к sqlite файлу (например, './data/bot.db').
        """
        self.path = path

    # --------------------------- bootstrap ---------------------------
    async def init_db(self) -> None:
        """
        Создаёт таблицу messages, если её нет.
        Вызывается один раз при старте.
        """
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    tg_id       INTEGER,
                    username    TEXT,
                    chat_id     INTEGER,
                    msg_type    TEXT,                 -- 'text' | 'photo' | 'multimodal' и т.п.
                    content     TEXT,                 -- исходный текст/подпись, распознанный OCR и т.д.
                    ai_response TEXT                  -- ответ ИИ (если сохраняете)
                );
                """
            )
            await db.commit()

    # --------------------------- writes ---------------------------
    async def save_message(
        self,
        *,
        user_id: int,
        username: Optional[str],
        chat_id: int,
        msg_type: str,
        content: str,
        ai_response: Optional[str] = None,
    ) -> int:
        """
        Сохраняет сообщение пользователя (и при желании ответ ИИ).
        Возвращает id вставленной записи.
        """
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO messages (tg_id, username, chat_id, msg_type, content, ai_response)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, username, chat_id, msg_type, content, ai_response),
            )
            await db.commit()

            cur = await db.execute("SELECT last_insert_rowid()")
            (new_id,) = await cur.fetchone()
            return int(new_id)

    # --------------------------- reads ---------------------------
    async def fetch_last_messages(
        self,
        limit: int = 5,
        tg_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Для /last и /last[N].
        Если передан tg_id — возвращает последние записи только этого пользователя.
        """
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            if tg_id is not None:
                cur = await db.execute(
                    """
                    SELECT id, created_at, tg_id, username, msg_type, content
                    FROM messages
                    WHERE tg_id=?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (tg_id, int(limit)),
                )
            else:
                cur = await db.execute(
                    """
                    SELECT id, created_at, tg_id, username, msg_type, content
                    FROM messages
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (int(limit),),
                )
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    async def stats(self, tg_id: int) -> Dict[str, Any]:
        """
        Для /stats — минимум общие и личные количества.
        """
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row

            cur_total = await db.execute("SELECT COUNT(*) FROM messages")
            (total,) = await cur_total.fetchone()

            cur_mine = await db.execute("SELECT COUNT(*) FROM messages WHERE tg_id=?", (tg_id,))
            (mine,) = await cur_mine.fetchone()

            return {"total": int(total), "mine": int(mine)}

    # --------------------------- deletes ---------------------------
  #  async def delete_message_owned(self, tg_id: int, message_id: int) -> bool:
        """
        Удаление записи по id, но только если она принадлежит пользователю.
        Для /delid <id>.
        """
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                "DELETE FROM messages WHERE id=? AND tg_id=?", (int(message_id), int(tg_id))
            )
            await db.commit()
            return cur.rowcount > 0
