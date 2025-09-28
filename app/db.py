# app/db.py
from __future__ import annotations

import aiosqlite
from typing import Optional, Any


class DB:
    """
    Простая обёртка над aiosqlite для хранения сообщений.
    Таблица messages:
      id INTEGER PK AUTOINCREMENT
      user_id INTEGER
      username TEXT
      msg_type TEXT        -- 'text' | 'photo' | 'multimodal' и т.п.
      content TEXT         -- текст пользователя
      ai_response TEXT     -- ответ бота
      file_id TEXT         -- если было фото/док и т.д.
      created_at TEXT      -- ISO-строка времени
    """

    def __init__(self, path: str):
        self._path = path
        self._conn: Optional[aiosqlite.Connection] = None

    async def init_db(self):
        """Создаём соединение и таблицу при первом запуске."""
        self._conn = await aiosqlite.connect(self._path)
        self._conn.row_factory = aiosqlite.Row

        await self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id INTEGER,
              username TEXT,
              msg_type TEXT,
              content TEXT,
              ai_response TEXT,
              file_id TEXT,
              created_at TEXT
            )
            """
        )
        await self._conn.commit()

    async def close(self):
        if self._conn:
            await self._conn.close()
            self._conn = None

    # --- helpers -------------------------------------------------------------

    def _c(self) -> aiosqlite.Connection:
        if not self._conn:
            raise RuntimeError("DB is not initialized. Call init_db() first.")
        return self._conn

    # --- API -----------------------------------------------------------------

    async def save_message(
        self,
        *,
        user_id: int,
        username: Optional[str],
        msg_type: str,
        content: str,
        ai_response: str,
        file_id: Optional[str] = None,
        created_at: Optional[str] = None,
    ) -> int:
        """
        Сохраняем запись. Возвращаем id вставленной строки.
        created_at — передаётся как уже готовая строка (например, ISO).
        """
        query = """
            INSERT INTO messages (user_id, username, msg_type, content, ai_response, file_id, created_at)
            VALUES (:user_id, :username, :msg_type, :content, :ai_response, :file_id, :created_at)
        """
        async with self._c().execute(
            query,
            {
                "user_id": user_id,
                "username": username,
                "msg_type": msg_type,
                "content": content,
                "ai_response": ai_response,
                "file_id": file_id,
                "created_at": created_at,
            },
        ) as cur:
            await self._c().commit()
            return cur.lastrowid

    async def fetch_last_messages(self, limit: int = 10) -> list[dict]:
        """
        Вернёт список последних N сообщений (пользователь+бот).
        Возвращаем список dict'ов, отсортированный по возрастанию времени.
        """
        if limit <= 0:
            return []

        async with self._c().execute(
            """
            SELECT id, user_id, username, msg_type, content, ai_response, file_id, created_at
            FROM messages
            ORDER BY id DESC
            LIMIT :limit
            """,
            {"limit": int(limit)},
        ) as cur:
            rows = await cur.fetchall()

        # Сейчас «свежие» сверху — развернём, чтобы вывод был в хронологии.
        rows = list(reversed(rows))
        return [dict(r) for r in rows]
