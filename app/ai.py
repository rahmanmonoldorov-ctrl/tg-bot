from __future__ import annotations
import os, time, base64
from typing import TypedDict, Literal, Optional
from io import BytesIO
from PIL import Image
import httpx

from transformers import (
    BlipProcessor,
    BlipForConditionalGeneration,
    BlipForQuestionAnswering,
)

from app.config import SETTINGS

class AIResponse(TypedDict):
    text: str
    summary: str
    meta: dict

def _apply_style_lang(text: str, *, lang: str, style: str) -> str:
    lang_p = "ответь на русском" if lang == "ru" else "answer in English"
    style_p = "будь краток" if style == "concise" else "дай развёрнутый, структурированный ответ"
    return f"{lang_p}; {style_p}. Вопрос/контекст:\n{text}".strip()

def _headers_yc():
    return {
        "Authorization": f"Bearer {SETTINGS.yc_iam_token}",
        "x-folder-id": SETTINGS.yc_folder_id,
        "Content-Type": "application/json",
    }

# ---------- Yandex GPT (text) ----------
YC_GPT_URL = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"

def _yandex_gpt_complete(prompt: str, *, temperature: float = 0.3, max_tokens: int = 1200) -> str:
    if not SETTINGS.yc_iam_token or not SETTINGS.yc_folder_id:
        raise RuntimeError("Не заданы YC_IAM_TOKEN / YC_FOLDER_ID")
    payload = {
        "modelUri": f"gpt://{SETTINGS.yc_folder_id}/{SETTINGS.yc_gpt_model}",
        "completionOptions": {"stream": False, "temperature": temperature, "maxTokens": max_tokens},
        "messages": [
            {"role": "system", "text": "Ты полезный AI-ассистент."},
            {"role": "user", "text": prompt}
        ]
    }
    with httpx.Client(timeout=120) as client:
        r = client.post(YC_GPT_URL, headers=_headers_yc(), json=payload)
        r.raise_for_status()
        data = r.json()
        return (data["result"]["alternatives"][0]["message"]["text"] or "").strip()

def generate_text(
    prompt: str,
    *,
    lang: Literal["ru","en"]="ru",
    style: Literal["concise","detailed"]="concise",
) -> AIResponse:
    full = _apply_style_lang(prompt, lang=lang, style=style)
    t0 = time.perf_counter()
    model_used = SETTINGS.yc_gpt_model
    try:
        text = _yandex_gpt_complete(full)
        provider_used = "yandex-gpt"
    except Exception as e:
        text = f"Не удалось получить ответ от Яндекс GPT: {e}"
        provider_used = "yandex-gpt(error)"
    ms = int((time.perf_counter()-t0)*1000)
    return {"text": text, "summary": (text.splitlines()[0] if text else "")[:180],
            "meta": {"provider": provider_used, "model": model_used, "inference_ms": ms}}

# ---------- Yandex Vision OCR ----------
YC_VISION_URL = "https://vision.api.cloud.yandex.net/vision/v1/batchAnalyze"

def _yandex_ocr(image_bytes: bytes) -> str:
    if not SETTINGS.yc_iam_token or not SETTINGS.yc_folder_id:
        return ""
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    payload = {
        "folderId": SETTINGS.yc_folder_id,
        "analyze_specs": [{
            "content": b64,
            "features": [{"type": "TEXT_DETECTION", "text_detection_config": {"language_codes": ["*"]}}]
        }]
    }
    with httpx.Client(timeout=180) as client:
        r = client.post(YC_VISION_URL, headers=_headers_yc(), json=payload)
        r.raise_for_status()
        data = r.json()
    try:
        blocks = data["results"][0]["results"][0]["textDetection"]["pages"][0]["blocks"]
        parts = []
        for b in blocks:
            for l in b.get("lines", []):
                parts.append("".join(w["text"] for w in l.get("words", [])))
        return "\n".join(parts).strip()
    except Exception:
        return ""

# ---------- BLIP (caption + VQA, локально) ----------
_blip_cap_proc = _blip_cap_model = None
_blip_vqa_proc = _blip_vqa_model = None

def _get_blip_captioning():
    global _blip_cap_proc, _blip_cap_model
    if _blip_cap_proc is None:
        _blip_cap_proc = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
        _blip_cap_model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
        _blip_cap_model.eval()
    return _blip_cap_proc, _blip_cap_model

def _get_blip_vqa():
    global _blip_vqa_proc, _blip_vqa_model
    if _blip_vqa_proc is None:
        _blip_vqa_proc = BlipProcessor.from_pretrained("Salesforce/blip-vqa-base")
        _blip_vqa_model = BlipForQuestionAnswering.from_pretrained("Salesforce/blip-vqa-base")
        _blip_vqa_model.eval()
    return _blip_vqa_proc, _blip_vqa_model

def _blip_caption(image: Image.Image) -> str:
    proc, model = _get_blip_captioning()
    inputs = proc(images=image, return_tensors="pt")
    out = model.generate(**inputs, max_new_tokens=64)
    return proc.decode(out[0], skip_special_tokens=True).strip()

def _blip_vqa(image: Image.Image, question: str) -> str:
    proc, model = _get_blip_vqa()
    inputs = proc(images=image, text=question, return_tensors="pt")
    out = model.generate(**inputs, max_new_tokens=64)
    return proc.decode(out[0], skip_special_tokens=True).strip()

def answer_about_image(
    image_bytes: bytes,
    question: Optional[str],
    *,
    lang: Literal["ru","en"]="ru",
    style: Literal["concise","detailed"]="concise",
) -> AIResponse:
    """
    1) OCR текст (Yandex Vision)
    2) BLIP caption/VQA (понимание картинки)
    3) Сборка итогового ответа через Яндекс GPT (приводим к нужному языку/стилю)
    """
    t0 = time.perf_counter()
    model_used = f"{SETTINGS.yc_gpt_model}+BLIP+Vision"
    provider_used = "yandex+blip"
    try:
        ocr_text = _yandex_ocr(image_bytes)
        img = Image.open(BytesIO(image_bytes)).convert("RGB")
        if question and question.strip():
            blip_text = _blip_vqa(img, question.strip())
        else:
            blip_text = _blip_caption(img)

        parts = []
        if ocr_text:
            parts.append(f"Распознанный текст с изображения:\n{ocr_text}")
        if blip_text:
            parts.append(f"Описание/ответ по визуальному содержимому:\n{blip_text}")
        if question:
            parts.append(f"Вопрос пользователя: {question}")
        combined = "\n\n".join(parts) if parts else "Изображение не удалось проанализировать."

        prompt = _apply_style_lang(combined, lang=lang, style=style)
        try:
            final = _yandex_gpt_complete(prompt, temperature=0.2, max_tokens=800)
        except Exception:
            final = combined

        text = final
    except Exception as e:
        text = f"Не удалось обработать изображение: {e}"
        provider_used = "yandex+blip(error)"

    ms = int((time.perf_counter()-t0)*1000)
    return {"text": text, "summary": (text.splitlines()[0] if text else "")[:180],
            "meta": {"provider": provider_used, "model": model_used, "inference_ms": ms}}
