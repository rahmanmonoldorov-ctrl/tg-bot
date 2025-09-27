# app/db.py
from __future__ import annotations
import aiosqlite
from typing import List, Tuple, Optional


class DB:
    def __init__(self, path: str):
        self.path = path

    async def init_db(self) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.executescript(
                """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER,
  username TEXT,
  msg_type TEXT CHECK (msg_type IN ('text','photo','multimodal')),
  content TEXT,
  ai_response TEXT,
  file_id TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""
            )
            await db.commit()

    async def save_message(
        self,
        *,
        user_id: int,
        username: str | None,
        msg_type: str,
        content: str | None,
        ai_response: str | None = None,
        file_id: str | None = None,
    ) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
INSERT INTO messages (user_id, username, msg_type, content, ai_response, file_id)
VALUES (?, ?, ?, ?, ?, ?)
""",
                (user_id, username or "", msg_type, content, ai_response, file_id),
            )
            await db.commit()

    async def last_messages(
        self, user_id: int, limit: int = 10
    ) -> List[Tuple[int, str, Optional[str], Optional[str], str]]:
        """
        Возвращает список: (id, msg_type, content, ai_response, created_at)
        """
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute(
                """
SELECT id, msg_type, content, ai_response, created_at
FROM messages
WHERE user_id=?
ORDER BY id DESC
LIMIT ?
""",
                (user_id, limit),
            )
            return await cur.fetchall()
