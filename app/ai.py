# app/ai.py
from __future__ import annotations

import base64
import os
import time
import logging
from dataclasses import dataclass
from typing import Dict, Any, Optional

import requests

logger = logging.getLogger(__name__)

# --- Настройки из .env ---
YC_FOLDER_ID = os.getenv("YC_FOLDER_ID", "")
YC_IAM_TOKEN = os.getenv("YC_IAM_TOKEN", "")
YC_GPT_MODEL = os.getenv("YC_GPT_MODEL", "yandexgpt-lite")  # yandexgpt | yandexgpt-pro | yandexgpt-lite

# Хранилище ленивых пайплайнов BLIP (чтобы не грузить модели каждый раз)
_HF_CACHE = os.path.abspath(os.getenv("HF_HOME", "./hf-cache"))
os.makedirs(_HF_CACHE, exist_ok=True)
os.environ.setdefault("HF_HOME", _HF_CACHE)
os.environ.setdefault("TRANSFORMERS_CACHE", _HF_CACHE)


@dataclass
class AIResult:
    text: str
    summary: Optional[str]
    sources: list
    meta: Dict[str, Any]


def _apply_style_lang(prompt: str, lang: str, style: str) -> str:
    # Минималистичный системный промпт для стиля/языка
    style_hint = "Кратко и по делу." if style == "concise" else "Объясняй подробно."
    lang_hint = "Отвечай на русском." if lang == "ru" else "Answer in English."
    return f"{lang_hint} {style_hint}\n\nВопрос:\n{prompt.strip()}"


# ---------------------------
# YandexGPT (текст)
# ---------------------------
def _yandex_chat(prompt: str, lang: str, style: str) -> str:
    """
    Вызов YandexGPT через Foundation Models API.
    Если вдруг вернётся структура, отличная от ожидаемой — логируем ответ.
    """
    if not (YC_FOLDER_ID and YC_IAM_TOKEN):
        raise RuntimeError("Yandex Cloud creds are not set (YC_FOLDER_ID / YC_IAM_TOKEN).")

    url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
    sys_prompt = _apply_style_lang("", lang, style)
    payload = {
        "modelUri": f"gpt://{YC_FOLDER_ID}/{YC_GPT_MODEL}",
        "completionOptions": {"stream": False, "temperature": 0.2, "maxTokens": 1200},
        "messages": [
            {"role": "system", "text": sys_prompt},
            {"role": "user", "text": prompt},
        ],
    }
    headers = {
        "Authorization": f"Bearer {YC_IAM_TOKEN}",
        "Content-Type": "application/json",
        "x-folder-id": YC_FOLDER_ID,
    }

    t0 = time.time()
    r = requests.post(url, json=payload, headers=headers, timeout=60)
    dt = int((time.time() - t0) * 1000)

    if r.status_code != 200:
        logger.error("YandexGPT error %s: %s", r.status_code, r.text)
        raise RuntimeError(f"YandexGPT HTTP {r.status_code}")

    data = r.json()
    try:
        text = data["result"]["alternatives"][0]["message"]["text"]
    except Exception:
        logger.error("Unexpected YandexGPT response: %s", data)
        raise RuntimeError("Unexpected YandexGPT response")

    return text.strip()


# ---------------------------
# Yandex Vision OCR (текст с картинки)
# ---------------------------
def _yandex_ocr_jpeg(image_bytes: bytes) -> str:
    """
    OCR через Vision API. Достаём текст, если он есть на изображении.
    """
    if not (YC_FOLDER_ID and YC_IAM_TOKEN):
        return ""

    url = "https://vision.api.cloud.yandex.net/vision/v1/batchAnalyze"
    b64 = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "folderId": YC_FOLDER_ID,
        "analyze_specs": [
            {
                "features": [{"type": "TEXT_DETECTION", "text_detection_config": {"language_codes": ["*"]}}],
                "content": b64,
            }
        ],
    }
    headers = {
        "Authorization": f"Bearer {YC_IAM_TOKEN}",
        "Content-Type": "application/json",
    }

    try:
        r = requests.post(url, json=payload, headers=headers, timeout=60)
        if r.status_code != 200:
            logger.warning("Vision OCR HTTP %s: %s", r.status_code, r.text)
            return ""
        data = r.json()
        # грубый парс результатов
        pages = data.get("results", [{}])[0].get("results", [{}])[0].get("textDetection", {}).get("pages", [])
        pieces = []
        for p in pages:
            for b in p.get("blocks", []):
                for l in b.get("lines", []):
                    pieces.append("".join([w.get("text", "") for w in l.get("words", [])]))
        text = "\n".join(filter(None, pieces)).strip()
        return text
    except Exception as e:
        logger.warning("Vision OCR failed: %s", e)
        return ""


# ---------------------------
# BLIP (описание/QA по фото)
# ---------------------------
_blip_caption_pipe = None
_blip_vqa_pipe = None

def _ensure_blip():
    global _blip_caption_pipe, _blip_vqa_pipe
    if _blip_caption_pipe is None or _blip_vqa_pipe is None:
        from transformers import pipeline
        # лёгкие base-версии
        _blip_caption_pipe = pipeline(
            "image-to-text",
            model="Salesforce/blip-image-captioning-base",
            device_map="auto",
        )
        _blip_vqa_pipe = pipeline(
            "document-question-answering",
            model="Salesforce/blip-vqa-base",
            device_map="auto",
        )


# ---------------------------
# Публичный интерфейс
# ---------------------------
def generate_text(prompt: str, lang: str, style: str) -> Dict[str, Any]:
    """
    Единый интерфейс для текста → YandexGPT
    """
    t0 = time.time()
    text = _yandex_chat(prompt, lang, style)
    dt = int((time.time() - t0) * 1000)
    return {
        "text": text,
        "summary": None,
        "sources": [],
        "meta": {"provider": "yandex", "model": YC_GPT_MODEL, "inference_ms": dt},
    }


def answer_about_image(image_bytes: bytes, question: Optional[str], lang: str, style: str) -> Dict[str, Any]:
    """
    Мультимодальный ответ:
    - OCR (Vision) → в контекст
    - BLIP caption или BLIP VQA
    - Итоговое резюме/перевод/уточнение через YandexGPT (по желанию)
    """
    _ensure_blip()

    # 1) OCR
    ocr_text = _yandex_ocr_jpeg(image_bytes)

    # 2) BLIP caption / vqa
    from PIL import Image
    from io import BytesIO
    img = Image.open(BytesIO(image_bytes)).convert("RGB")

    if question:
        vqa_input = {
            "image": img,
            "question": question,
        }
        blip_out = _blip_vqa_pipe(vqa_input)[0]["answer"]
        blip_text = f"Ответ по вопросу: {blip_out}"
    else:
        # caption
        blip_out = _blip_caption_pipe(img)[0]["generated_text"]
        blip_text = f"Что на фото: {blip_out}"

    # 3) Склеим контекст и прогон через YandexGPT для финального формата
    ctx_parts = []
    if ocr_text:
        ctx_parts.append(f"Текст, распознанный на изображении (OCR):\n{ocr_text}")
    ctx_parts.append(blip_text)
    ctx = "\n\n".join(ctx_parts)

    final_prompt = f"{ctx}\n\nСформируй понятный ответ для пользователя. Если вопрос был, ответь на него. " \
                   f"Если вопроса не было — кратко опиши изображение. Учитывай язык/стиль."

    result = generate_text(final_prompt, lang=lang, style=style)
    # добавим немного меты
    result["meta"].update({"ocr": bool(ocr_text), "blip": True})
    return result
