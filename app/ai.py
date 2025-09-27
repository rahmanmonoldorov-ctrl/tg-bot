# app/ai.py
from __future__ import annotations
import time
from typing import Literal, TypedDict, Optional
from app.config import SETTINGS

# Gemini
import google.generativeai as genai

# Groq (опционально)
try:
    from groq import Groq  # type: ignore
except Exception:  # библиотека может быть не установлена
    Groq = None  # noqa: N816


class AIResponse(TypedDict):
    text: str
    summary: str
    meta: dict


def _apply_style_lang(prompt: str, *, lang: str, style: str) -> str:
    lang_prompt = "ответь на русском" if lang == "ru" else "answer in English"
    style_prompt = "будь краток" if style == "concise" else "дай развёрнутый, структурированный ответ"
    return f"{lang_prompt}; {style_prompt}. Вопрос: {prompt}".strip()


def _gemini_generate(prompt: str) -> str:
    genai.configure(api_key=SETTINGS.google_api_key)
    model = genai.GenerativeModel(SETTINGS.text_model_gemini)
    resp = model.generate_content(prompt)
    return (resp.text or "").strip()


def _groq_generate(prompt: str) -> str:
    if not Groq:
        raise RuntimeError("Groq client not available")
    client = Groq(api_key=SETTINGS.groq_api_key)
    model = SETTINGS.text_model_groq
    chat = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a helpful AI assistant."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1200,
        stream=False,
    )
    return (chat.choices[0].message.content or "").strip()


def generate_text(
    prompt: str,
    *,
    lang: Literal["ru", "en"] = "ru",
    style: Literal["concise", "detailed"] = "concise",
) -> AIResponse:
    """
    Унифицированный вызов текста. По умолчанию Gemini, опционально Groq.
    """
    full_prompt = _apply_style_lang(prompt, lang=lang, style=style)
    t0 = time.perf_counter()

    provider = SETTINGS.provider  # "gemini" | "groq"
    text = ""
    model_used = ""

    try:
        if provider == "groq":
            # Текст — Groq, но если что-то пошло не так — фоллбек на Gemini
            try:
                text = _groq_generate(full_prompt)
                model_used = SETTINGS.text_model_groq
            except Exception:
                text = _gemini_generate(full_prompt)
                provider = "gemini(fallback)"
                model_used = SETTINGS.text_model_gemini
        else:
            text = _gemini_generate(full_prompt)
            model_used = SETTINGS.text_model_gemini

    except Exception as e:
        text = f"Не удалось получить ответ от провайдера ИИ: {e}"

    dt_ms = int((time.perf_counter() - t0) * 1000)

    # Простая «summary»: первые 1–2 строки
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    summary = (lines[0] if lines else "")[:180]

    return {
        "text": text,
        "summary": summary,
        "meta": {
            "provider": provider,
            "model": model_used,
            "inference_ms": dt_ms,
        },
    }
# ==== IMAGE ANSWER VIA GEMINI ====

from typing import Optional, Tuple, List

def answer_about_image(
    image_bytes: bytes,
    question: Optional[str],
    *,
    lang: Literal["ru", "en"] = "ru",
    style: Literal["concise", "detailed"] = "concise",
) -> AIResponse:
    """
    Отвечает по фото (и опциональному вопросу) через Gemini 1.5 Flash.
    Даже если PROVIDER=groq, для vision всё равно используем Gemini.
    """
    prompt_base = "Опиши содержимое изображения"
    if question:
        prompt_base += f"; затем ответь на вопрос: {question}"

    full_prompt = _apply_style_lang(prompt_base, lang=lang, style=style)

    genai.configure(api_key=SETTINGS.google_api_key)
    model_name = SETTINGS.vision_model_gemini
    model = genai.GenerativeModel(model_name)

    t0 = time.perf_counter()
    try:
        # Gemini принимает parts: [text, image]
        resp = model.generate_content(
            [
                full_prompt,
                {"mime_type": "image/jpeg", "data": image_bytes},  # JPEG подойдёт для большинства
            ]
        )
        text = (resp.text or "").strip()
        except Exception as e:
        msg = str(e)
        if "User location is not supported" in msg:
            text = ("⚠️ Gemini Vision недоступен для текущего региона исходящего IP. "
                    "Запустим бота на VPS в поддерживаемом регионе и включим фото.")
        else:
            text = f"Не удалось обработать изображение: {e}"


dt_ms = int((time.perf_counter() - t0) * 1000)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    summary = (lines[0] if lines else "")[:180]

    return {
        "text": text,
        "summary": summary,
        "meta": {"provider": "gemini", "model": model_name, "inference_ms": dt_ms},
    }
