# app/ai.py
import os
import base64
from typing import Optional
import aiohttp
from app.config import SETTINGS

def _style_system_text(style: str, lang: str) -> str:
    return (
        f"Дай развёрнутый, структурированный ответ. Язык: {lang}."
        if (style or "").lower() == "detailed"
        else f"Отвечай кратко и по делу. Язык: {lang}."
    )

async def generate_text(*, text: str, lang: str = "ru", style: str = "detailed") -> str:
    prompt = (text or "").strip()
    if not prompt:
        return "Пустой запрос."

    if not (SETTINGS.yc_folder_id and SETTINGS.yc_iam_token):
        # заглушка
        return ("[DETAILED] " if style.lower()=="detailed" else "[CONCISE] ") + prompt

    url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {SETTINGS.yc_iam_token}",
        "x-folder-id": SETTINGS.yc_folder_id,
    }
    payload = {
        "modelUri": f"gpt://{SETTINGS.yc_folder_id}/{SETTINGS.yc_gpt_model}",
        "completionOptions": {"stream": False, "temperature": 0.3, "maxTokens": 900},
        "messages": [
            {"role": "system", "text": _style_system_text(style, lang)},
            {"role": "user", "text": prompt},
        ],
    }
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45)) as s:
            async with s.post(url, headers=headers, json=payload) as r:
                if r.status != 200:
                    return f"⚠️ YandexGPT HTTP {r.status}: {await r.text()}"
                data = await r.json()
                alts = data.get("result", {}).get("alternatives", [])
                if not alts:
                    return "Пустой ответ."
                return (alts[0].get("message", {}).get("text") or "").strip() or "Пустой ответ."
    except Exception as e:
        return f"⚠️ Ошибка YandexGPT: {e}"

async def yandex_vision_ocr(image_bytes: bytes) -> str:
    if not (SETTINGS.yc_folder_id and SETTINGS.yc_iam_token):
        return ""
    url = "https://vision.api.cloud.yandex.net/vision/v1/batchAnalyze"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {SETTINGS.yc_iam_token}",
        "x-folder-id": SETTINGS.yc_folder_id,
    }
    content_b64 = base64.b64encode(image_bytes).decode("utf-8")
    payload = {
        "analyze_specs": [{
            "content": content_b64,
            "features": [{
                "type": "TEXT_DETECTION",
                "text_detection_config": {"language_codes": ["ru", "en", "*"]}
            }]
        }]
    }
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45)) as s:
            async with s.post(url, headers=headers, json=payload) as r:
                if r.status != 200:
                    return ""
                data = await r.json()
                # Унифицировано извлекаем строки:
                txt = []
                try:
                    pages = data["results"][0]["results"][0]["textDetection"]["pages"]
                    for page in pages:
                        for block in page.get("blocks", []):
                            for line in block.get("lines", []):
                                alts = line.get("alternatives", [])
                                if alts:
                                    t = (alts[0].get("text") or "").strip()
                                    if t:
                                        txt.append(t)
                except Exception:
                    pass
                return "\n".join(txt).strip()
    except Exception:
        return ""

_USE_BLIP = os.getenv("USE_BLIP", "0") == "1"
_blip_pipe = None

async def _blip_caption(image_bytes: bytes) -> str:
    if not _USE_BLIP:
        return ""
    try:
        from transformers import pipeline
        from PIL import Image
        import io, asyncio
        global _blip_pipe
        if _blip_pipe is None:
            _blip_pipe = pipeline("image-to-text", model="Salesforce/blip-image-captioning-base")
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        res = await asyncio.to_thread(_blip_pipe, img)
        if isinstance(res, list) and res and "generated_text" in res[0]:
            return (res[0]["generated_text"] or "").strip()
        return ""
    except Exception:
        return ""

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
