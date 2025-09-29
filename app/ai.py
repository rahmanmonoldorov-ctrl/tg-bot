# app/ai.py
import os
import base64
import json
from typing import Optional, Dict, Any, Callable, Awaitable
import asyncio
import aiohttp

from app.config import SETTINGS


# -------------------- утилиты --------------------

# app/ai.py

def _style_system_text(style: str, lang: str) -> str:
    # style теперь игнорируется — всегда детальный ответ
    return (
        f"Всегда отвечай развёрнуто и структурированно на языке: {lang}. "
        f"Дай пошаговое объяснение, выделяй ключевые пункты, используй списки, "
        f"при необходимости приводи примеры и краткие рекомендации в конце."
    )


async def _with_retries(
    call: Callable[[], Awaitable[Any]],
    *,
    attempts: int = 3,
    base_delay: float = 0.7,
) -> Any:
    """Экспоненциальные ретраи с небольшим джиттером."""
    last_exc: Optional[Exception] = None
    for i in range(attempts):
        try:
            return await call()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            last_exc = e
            # 0.7s, 1.4s, 2.8s ...
            await asyncio.sleep(base_delay * (2 ** i) * (1 + 0.15 * (i % 2)))
    assert last_exc
    raise last_exc


def _headers_json() -> Dict[str, str]:
    # Яндекс принимает и Bearer IAM-токен, и Api-Key. У тебя уже используется Bearer + x-folder-id.
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {SETTINGS.yc_iam_token}",
        "x-folder-id": SETTINGS.yc_folder_id,
    }


# -------------------- YandexGPT --------------------

async def generate_text(*, text: str, lang: str = "ru", style: str = "detailed") -> str:
    """
    Стабильный вызов YandexGPT с нормальным modelUri и ретраями.
    """
    prompt = (text or "").strip()
    if not prompt:
        return "Пустой запрос."

    # если креды не заданы — аккуратная заглушка
    if not (SETTINGS.yc_folder_id and SETTINGS.yc_iam_token):
        return ("[DETAILED] " if style.lower() == "detailed" else "[CONCISE] ") + prompt

    url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
    # ВАЖНО: указываем /latest — без этого часто прилетал invalid model uri.
    model_uri = f"gpt://{SETTINGS.yc_folder_id}/{SETTINGS.yc_gpt_model}/latest"

    payload = {
        "modelUri": model_uri,
        "completionOptions": {
            "stream": False,
            "temperature": 0.3,
            "maxTokens": 1000,
        },
        "messages": [
            {"role": "system", "text": _style_system_text(style, lang)},
            {"role": "user", "text": prompt},
        ],
    }

    async def _call():
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as s:
            async with s.post(url, headers=_headers_json(), json=payload) as r:
                body_text = await r.text()
                if r.status == 401:
                    return "⚠️ YandexGPT: 401 Unauthorized — проверь IAM-токен (YC_IAM_TOKEN) и его срок."
                if r.status == 404:
                    return "⚠️ YandexGPT: 404 Not Found — проверь YC_GPT_MODEL и YC_FOLDER_ID."
                if r.status >= 400:
                    return f"⚠️ YandexGPT HTTP {r.status}: {body_text[:400]}"

                try:
                    data = json.loads(body_text)
                    alts = data.get("result", {}).get("alternatives", [])
                    if not alts:
                        return "Пустой ответ."
                    return (alts[0].get("message", {}).get("text") or "").strip() or "Пустой ответ."
                except Exception:
                    return f"⚠️ Неожиданный ответ YandexGPT: {body_text[:400]}"

    try:
        return await _with_retries(_call, attempts=3, base_delay=0.7)
    except Exception as e:
        return f"⚠️ Ошибка запроса к YandexGPT: {e}"


# -------------------- Yandex Vision OCR --------------------

async def yandex_vision_ocr(image_bytes: bytes) -> str:
    """
    OCR через Vision API. Возвращает распознанный текст (может быть пустым).
    """
    if not (SETTINGS.yc_folder_id and SETTINGS.yc_iam_token):
        return ""

    url = "https://vision.api.cloud.yandex.net/vision/v1/batchAnalyze"
    headers = _headers_json()
    # Vision ожидает base64
    content_b64 = base64.b64encode(image_bytes).decode("utf-8")
    payload = {
        "analyze_specs": [
            {
                "content": content_b64,
                "features": [
                    {
                        "type": "TEXT_DETECTION",
                        "text_detection_config": {"language_codes": ["ru", "en", "*"]},
                    }
                ],
            }
        ]
    }

    async def _call():
        timeout = aiohttp.ClientTimeout(total=30)
        async with aiohttp.ClientSession(timeout=timeout) as s:
            async with s.post(url, headers=headers, json=payload) as r:
                if r.status == 401:
                    return ""
                if r.status >= 400:
                    return ""
                data = await r.json()

                # без паники парсим все строки
                lines: list[str] = []
                try:
                    pages = data["results"][0]["results"][0]["textDetection"]["pages"]
                    for page in pages:
                        for block in page.get("blocks", []):
                            for line in block.get("lines", []):
                                # два варианта разметки встречаются — поддержим оба
                                if "alternatives" in line:
                                    # новый формат
                                    alts = line.get("alternatives", [])
                                    if alts:
                                        t = (alts[0].get("text") or "").strip()
                                        if t:
                                            lines.append(t)
                                else:
                                    # классический формат words
                                    words = line.get("words", [])
                                    parts = [w.get("text", "") for w in words if w.get("text")]
                                    if parts:
                                        lines.append(" ".join(parts))
                except Exception:
                    pass

                return "\n".join(lines).strip()

    try:
        return await _with_retries(_call, attempts=3, base_delay=0.7)
    except Exception:
        return ""


# -------------------- BLIP (опционально) --------------------

_USE_BLIP = os.getenv("USE_BLIP", "0") == "1"
_blip_pipe = None

async def _blip_caption(image_bytes: bytes) -> str:
    if not _USE_BLIP:
        return ""
    try:
        from transformers import pipeline
        from PIL import Image
        import io

        global _blip_pipe
        if _blip_pipe is None:
            _blip_pipe = pipeline("image-to-text", model="Salesforce/blip-image-captioning-base")

        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        # выносим в тред, чтобы не блокировать event loop
        res = await asyncio.to_thread(_blip_pipe, img)
        if isinstance(res, list) and res and "generated_text" in res[0]:
            return (res[0]["generated_text"] or "").strip()
        return ""
    except Exception:
        return ""


# -------------------- Мультимодальный ответ --------------------

async def answer_about_image(*, image_bytes: bytes, hint: Optional[str], lang: str, style: str) -> str:
    if not image_bytes:
        return "Не удалось получить картинку."

    ocr = await yandex_vision_ocr(image_bytes)
    cap = await _blip_caption(image_bytes)  # пустая строка, если BLIP выключен

    parts = []
    if hint:
        parts.append(f"Подпись пользователя: {hint}")
    if cap:
        parts.append(f"Автоподпись: {cap}")
    if ocr:
        parts.append("Распознанный текст на изображении:\n" + ocr)
    if not parts:
        parts.append("Изображение без распознанного текста.")
    parts.append("Опиши изображение и сделай полезные выводы.")

    return await generate_text(text="\n\n".join(parts), lang=lang, style=style)
