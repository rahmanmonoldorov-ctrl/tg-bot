# app/ai.py
from __future__ import annotations
import time
from typing import Literal, TypedDict, Optional

from app.config import SETTINGS

# --- Providers
import google.generativeai as genai
try:
    from groq import Groq  # pip install groq
except Exception:
    Groq = None  # type: ignore


class AIResponse(TypedDict):
    text: str
    summary: str
    meta: dict


def _apply_style_lang(prompt: str, *, lang: str, style: str) -> str:
    lang_prompt = "ответь на русском" if lang == "ru" else "answer in English"
    style_prompt = "будь краток" if style == "concise" else "дай развёрнутый, структурированный ответ"
    return f"{lang_prompt}; {style_prompt}. Вопрос: {prompt}".strip()


# ---------------- TEXT: Groq by default ---------------- #

def _groq_client() -> Groq:
    if not Groq:
        raise RuntimeError("Groq SDK not installed")
    if not SETTINGS.groq_api_key:
        raise RuntimeError("GROQ_API_KEY не задан")
    return Groq(api_key=SETTINGS.groq_api_key)

def _groq_text(prompt: str) -> str:
    client = _groq_client()
    model = SETTINGS.text_model_groq or "llama-3.1-70b-versatile"
    chat = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=1200,
    )
    return (chat.choices[0].message.content or "").strip()


# ---------------- TEXT/IMAGE: Gemini (for vision, optional for text) ---------------- #

def _gemini_model(name: str):
    if not SETTINGS.google_api_key:
        raise RuntimeError("GOOGLE_API_KEY не задан")
    genai.configure(api_key=SETTINGS.google_api_key)
    return genai.GenerativeModel(name)


def generate_text(
    prompt: str,
    *,
    lang: Literal["ru", "en"] = "ru",
    style: Literal["concise", "detailed"] = "concise",
) -> AIResponse:
    """
    Текст по умолчанию идёт в Groq (быстро, без геоблоков).
    Если PROVIDER=gemini — используем Gemini для текста.
    """
    full = _apply_style_lang(prompt, lang=lang, style=style)
    t0 = time.perf_counter()
    provider = SETTINGS.provider
    text = ""
    model_used = ""

    try:
        if provider == "gemini":
            model_used = SETTINGS.text_model_gemini or "gemini-1.5-flash"
            m = _gemini_model(model_used)
            resp = m.generate_content(full)
            text = (resp.text or "").strip()
            provider_used = "gemini"
        else:
            model_used = SETTINGS.text_model_groq or "llama-3.1-70b-versatile"
            text = _groq_text(full)
            provider_used = "groq"
    except Exception as e:
        text = f"Не удалось получить текстовый ответ: {e}"
        provider_used = provider

    dt_ms = int((time.perf_counter() - t0) * 1000)
    summary = (text.splitlines()[0] if text else "")[:180]
    return {"text": text, "summary": summary, "meta": {
        "provider": provider_used, "model": model_used, "inference_ms": dt_ms
    }}


def answer_about_image(
    image_bytes: bytes,
    question: Optional[str],
    *,
    lang: Literal["ru", "en"] = "ru",
    style: Literal["concise", "detailed"] = "concise",
) -> AIResponse:
    """
    Фото/мультимодал ВСЕГДА через Gemini 1.5 Flash — он качественнее.
    На Fly.io регион ЕС/US, поэтому геоблоков не будет.
    """
    prompt_base = "Опиши содержимое изображения"
    if question:
        prompt_base += f"; затем ответь на вопрос: {question}"
    full = _apply_style_lang(prompt_base, lang=lang, style=style)

    t0 = time.perf_counter()
    model_used = SETTINGS.vision_model_gemini or "gemini-1.5-flash"
    try:
        m = _gemini_model(model_used)
        resp = m.generate_content([full, {"mime_type": "image/jpeg", "data": image_bytes}])
        text = (resp.text or "").strip()
        provider_used = "gemini"
    except Exception as e:
        msg = str(e)
        if "User location is not supported" in msg:
            text = ("⚠️ Gemini Vision недоступен из текущего региона исходящего IP. "
                    "Запусти бота на Fly.io/в ЕС/US и повтори.")
        else:
            text = f"Не удалось обработать изображение: {e}"
        provider_used = "gemini(error)"

    dt_ms = int((time.perf_counter() - t0) * 1000)
    summary = (text.splitlines()[0] if text else "")[:180]
    return {"text": text, "summary": summary, "meta": {
        "provider": provider_used, "model": model_used, "inference_ms": dt_ms
    }}
