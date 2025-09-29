# app/db.py
from __future__ import annotations
import aiosqlite
from typing import Optional, Dict, Any, List
import os

class DB:

    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    async def init_db(self):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                tg_id INTEGER,
                chat_id INTEGER,
                username TEXT,
                msg_type TEXT,
                content TEXT,
                ai_response TEXT
            );
            """)
            await db.commit()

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
        async with aiosqlite.connect(self.path) as db:
            await db.execute("""
                INSERT INTO messages (tg_id, chat_id, username, msg_type, content, ai_response)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (user_id, chat_id, username, msg_type, content, ai_response))
            await db.commit()
            cur = await db.execute("SELECT last_insert_rowid()")
            (mid,) = await cur.fetchone()
            return int(mid)

    async def fetch_last_messages(self, limit: int = 5, tg_id: Optional[int] = None) -> List[Dict[str, Any]]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            if tg_id:
                cur = await db.execute("""
                    SELECT id, created_at, tg_id, username, msg_type, content
                    FROM messages
                    WHERE tg_id=?
                    ORDER BY id DESC
                    LIMIT ?
                """, (tg_id, int(limit)))
            else:
                cur = await db.execute("""
                    SELECT id, created_at, tg_id, username, msg_type, content
                    FROM messages
                    ORDER BY id DESC
                    LIMIT ?
                """, (int(limit),))
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    async def delete_message_owned(self, tg_id: int, message_id: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("DELETE FROM messages WHERE id=? AND tg_id=?", (int(message_id), tg_id))
            await db.commit()
            return cur.rowcount > 0

    async def stats(self, tg_id: int) -> Dict[str, Any]:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            (total,) = await (await db.execute("SELECT COUNT(*) FROM messages")).fetchone()
            (mine,)  = await (await db.execute("SELECT COUNT(*) FROM messages WHERE tg_id=?", (tg_id,))).fetchone()
            return {"total": total, "mine": mine}
