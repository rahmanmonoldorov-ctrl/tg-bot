# app/utils.py
from __future__ import annotations

TG_LIMIT = 4096

def split_into_chunks(text: str, limit: int = TG_LIMIT) -> list[str]:
    if not text:
        return []
    # стараемся резать по абзацам/строкам
    parts, cur = [], []
    total = 0
    for line in text.splitlines(keepends=True):
        if total + len(line) > limit:
            parts.append("".join(cur))
            cur, total = [line], len(line)
        else:
            cur.append(line)
            total += len(line)
    if cur:
        parts.append("".join(cur))
    # если не было переносов и текст огромный
    out: list[str] = []
    for p in parts:
        if len(p) <= limit:
            out.append(p)
        else:
            for i in range(0, len(p), limit):
                out.append(p[i:i+limit])
    return out
