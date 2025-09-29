# app/db.py
from __future__ import annotations
import aiosqlite
from typing import Optional, List, Dict, Any
from pathlib import Path
import os

class DB:
    def __init__(self, path: str):
        # гарантируем существование родительской папки
        p = Path(path)
        if p.parent and not p.parent.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
        self.path = str(p)
        self._conn: Optional[aiosqlite.Connection] = None

    async def connect(self):
        if not self._conn:
            # check write permission (поднимет исключение сразу, если нельзя)
            parent = Path(self.path).parent
            if not os.access(parent, os.W_OK):
                raise PermissionError(f"Нет прав на запись в папку: {parent}")
            self._conn = await aiosqlite.connect(self.path)
            self._conn.row_factory = aiosqlite.Row

    async def init_db(self):
        await self.connect()
        await self._conn.execute("""
        CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            user_id INTEGER,
            username TEXT,
            chat_id INTEGER,
            message_id INTEGER,
            msg_type TEXT,
            content TEXT,
            ai_response TEXT,
            file_id TEXT
        );
        """)
        # мягкая миграция
        cols = [r["name"] for r in await (await self._conn.execute("PRAGMA table_info(messages)")).fetchall()]
        if "chat_id" not in cols:
            await self._conn.execute("ALTER TABLE messages ADD COLUMN chat_id INTEGER;")
        if "message_id" not in cols:
            await self._conn.execute("ALTER TABLE messages ADD COLUMN message_id INTEGER;")
        await self._conn.commit()

    async def save_message(
        self, *,
        user_id: int,
        username: Optional[str],
        chat_id: int,
        message_id: int,
        msg_type: str,
        content: str,
        ai_response: str,
        file_id: Optional[str] = None,
    ):
        await self.connect()
        await self._conn.execute(
            """INSERT INTO messages
               (user_id, username, chat_id, message_id, msg_type, content, ai_response, file_id)
               VALUES(?,?,?,?,?,?,?,?)""",
            (user_id, username, chat_id, message_id, msg_type, content, ai_response, file_id),
        )
        await self._conn.commit()

    async def fetch_last_messages(self, limit: int = 5) -> List[Dict[str, Any]]:
        await self.connect()
        cur = await self._conn.execute(
            """SELECT id, created_at, user_id, username, chat_id, message_id, msg_type, content
               FROM messages
               ORDER BY id DESC
               LIMIT ?""",
            (int(limit),),
        )
        return [dict(r) for r in await cur.fetchall()]
