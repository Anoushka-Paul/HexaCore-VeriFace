"""Local AI-generated image check backed by the pinned LocalLens model export."""

from __future__ import annotations

import hashlib
import os
import tempfile
import threading
import urllib.request
from pathlib import Path

import cv2
import numpy as np
from fastapi import HTTPException

BASE_DIR = Path(__file__).resolve().parent
MODEL_URL = (
    "https://huggingface.co/Skarn55/ai_detection/resolve/"
    "6be09e76c75bc31b82fca83c0ad6ad7153e78c97/siglip_model.onnx"
)
MODEL_SHA256 = "833aca871660f97422cab0fbd365c36fd2b1226e97c30ca31c95a08391e64124"
MODEL_BYTES = 343_469_739
MODEL_NAME = "SigLIP AI vs Human (LocalLens pinned ONNX export)"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
AI_THRESHOLD = 0.65
REAL_THRESHOLD = 0.35

_session = None
_session_lock = threading.Lock()


def decode_image(contents: bytes, content_type: str | None) -> np.ndarray:
    """Validate upload metadata, size, decodability, and dimensions."""
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ValueError("Upload a JPEG, PNG, or WEBP image.")
    if not contents:
        raise ValueError("The uploaded image is empty.")
    if len(contents) > MAX_UPLOAD_BYTES:
        raise ValueError("Image must be 10 MB or smaller.")

    image = cv2.imdecode(np.frombuffer(contents, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("The uploaded file is not a valid image.")
    height, width = image.shape[:2]
    if width * height > MAX_IMAGE_PIXELS:
        raise ValueError("Image dimensions are too large to analyze.")
    return image


def _model_path() -> Path:
    configured = os.environ.get("VERIFACE_AI_MODEL_PATH")
    if configured:
        return Path(configured)
    return BASE_DIR / ".model-cache" / "siglip_model.onnx"


def _download_model(path: Path) -> None:
    """Fetch the pinned model once and verify its size and digest before use."""
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    received = 0
    temp_name = None
    try:
        with urllib.request.urlopen(MODEL_URL, timeout=60) as response:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp_file:
                temp_name = temp_file.name
                while chunk := response.read(1024 * 1024):
                    received += len(chunk)
                    if received > MODEL_BYTES:
                        raise RuntimeError("AI detector download was larger than expected.")
                    digest.update(chunk)
                    temp_file.write(chunk)
        if received != MODEL_BYTES or digest.hexdigest() != MODEL_SHA256:
            raise RuntimeError("AI detector download failed its integrity check.")
        os.replace(temp_name, path)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)


def _has_valid_model(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size != MODEL_BYTES:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as model_file:
        while chunk := model_file.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest() == MODEL_SHA256


def _get_session():
    global _session
    if _session is not None:
        return _session
    with _session_lock:
        if _session is not None:
            return _session
        model_path = _model_path()
        if not _has_valid_model(model_path):
            _download_model(model_path)
        try:
            import onnxruntime as ort
        except ImportError as exc:
            raise RuntimeError("Install onnxruntime to use the AI image check.") from exc
        _session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        return _session


def predict_image(image: np.ndarray, session=None) -> dict:
    """Return the detector's AI probability and a conservative three-way label."""
    session = session or _get_session()
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    resized = cv2.resize(rgb, (224, 224), interpolation=cv2.INTER_LINEAR)
    chw = np.transpose(resized.astype(np.float32) / 255.0, (2, 0, 1))
    tensor = ((chw - 0.5) / 0.5)[np.newaxis, ...].astype(np.float32)

    outputs = session.run(None, {session.get_inputs()[0].name: tensor})
    logits = np.asarray(outputs[0], dtype=np.float64).reshape(-1)
    if logits.size < 2 or not np.isfinite(logits[:2]).all():
        raise RuntimeError("AI detector returned an invalid result.")
    logits = logits[:2] - np.max(logits[:2])
    probabilities = np.exp(logits) / np.exp(logits).sum()
    ai_probability = float(probabilities[0])
    real_probability = float(probabilities[1])

    if ai_probability >= AI_THRESHOLD:
        label = "AI-generated"
        confidence = ai_probability
    elif ai_probability <= REAL_THRESHOLD:
        label = "Likely real"
        confidence = real_probability
    else:
        label = "Uncertain"
        confidence = max(ai_probability, real_probability)

    return {
        "label": label,
        "ai_probability": ai_probability,
        "confidence": confidence,
        "model": MODEL_NAME,
        "caveat": "This model score is a probabilistic signal, not proof of an image's origin.",
    }


def check_upload(contents: bytes, content_type: str | None) -> dict:
    image = decode_image(contents, content_type)
    return predict_image(image)


def as_http_error(error: Exception) -> HTTPException:
    if isinstance(error, ValueError):
        return HTTPException(status_code=422, detail=str(error))
    if isinstance(error, RuntimeError):
        return HTTPException(status_code=503, detail=str(error))
    return HTTPException(status_code=503, detail="AI detector is unavailable.")
