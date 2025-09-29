# app/utils.py
from __future__ import annotations

def split_into_chunks(s: str, size: int = 3500) -> list[str]:
    s = s or ""
    return [s[i:i+size] for i in range(0, len(s), size)]
