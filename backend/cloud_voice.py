"""Giọng đọc của trợ lý tạo ở máy chủ, cho trình duyệt không có giọng tiếng Việt.

Chrome trên Windows chỉ thấy giọng SAPI (thường chỉ có David, Zira tiếng
Anh), nên không đọc được câu trả lời tiếng Việt. App web khi đó tải câu trả lời
đã đọc thành tiếng từ `/api/tts` và phát lại.

Hai bộ đọc, thử lần lượt (đổi bằng biến môi trường TTS_ENGINE=auto|edge|piper):
1. edge: giọng nữ HoaiMy của dịch vụ đọc online Microsoft Edge (thư viện
   `edge-tts`). Hay nhất nhưng cần mạng, và là dịch vụ không chính thức nên
   lúc được lúc lỗi, có thể ngừng bất cứ lúc nào.
2. piper: Piper TTS chạy ngay trên máy chủ, miễn phí, không cần mạng, đọc
   trong chưa tới 1 giây. Giọng `vi_VN-vais1000-medium` (tải bằng
   `python backend/download_voice.py`). Chỉ đọc tiếng Việt.
Cả hai đều lỗi thì trả 503 và app chỉ hiện chữ.
"""

import asyncio
import base64
import io
import json
import os
import threading
import time
import wave
from collections import OrderedDict, defaultdict, deque
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import Blueprint, Response, current_app, jsonify, request

bp = Blueprint("cloud_voice", __name__)

# Giọng nữ, giống giọng trợ lý trên máy có sẵn giọng (HoaiMy trên Edge).
VOICES = {"vi": "vi-VN-HoaiMyNeural", "en": "en-US-AriaNeural"}
# Cao giọng hơn một chút, nói nhanh vừa phải (giống DeviceVoiceIO.pitch).
RATE = "+5%"
PITCH = "+10Hz"
MAX_CHARS = 300
_CACHE_SIZE = 64

# Giọng Piper chạy trên máy chủ. Hai giọng tiếng Việt khác của Piper
# (25hours_single, vivos) mất dấu thanh với Piper bản mới nên không dùng.
PIPER_VOICE_DIR = Path(__file__).resolve().parent / "voices"
PIPER_VOICES = {"vi": "vi_VN-vais1000-medium"}
PIPER_DOWNLOAD = ("https://huggingface.co/rhasspy/piper-voices/resolve/main/"
                  "vi/vi_VN/vais1000/medium/vi_VN-vais1000-medium.onnx")
# Nhỏ hơn 1 là nói nhanh hơn: 0.95 cho giống trợ lý, không chậm rãi quá.
PIPER_LENGTH_SCALE = 0.95

# Khi còn Piper dự phòng, không bắt người dùng chờ HoaiMy quá 6 giây; HoaiMy
# lỗi thì nghỉ dùng 5 phút cho câu nào cũng trả lời ngay bằng Piper.
# Chờ giọng online tối đa 2,5 giây; chậm hơn thì đọc bằng Piper trên máy (<1 giây).
_EDGE_TIMEOUT_WITH_FALLBACK = 2.5
# Không có dự phòng: lần kết nối đầu tới dịch vụ có thể mất tới ~20 giây.
_EDGE_TIMEOUT_ALONE = 30
_EDGE_PAUSE_SECONDS = 300

_cache = OrderedDict()
_lock = threading.Lock()
_edge_paused_until = 0.0
_piper = {}
_piper_lock = threading.Lock()


class VoiceUnavailable(Exception):
    """Không tạo được giọng đọc (chưa cài thư viện, mất mạng, dịch vụ lỗi)."""


def _engine_setting():
    engine = os.getenv("TTS_ENGINE", "auto").strip().lower()
    return engine if engine in ("auto", "edge", "piper") else "auto"


# ---------------------------------------------------------------- edge-tts --

async def _synthesize_async(text, voice):
    try:
        import edge_tts
    except ImportError as exc:
        raise VoiceUnavailable("Máy chủ chưa cài edge-tts.") from exc
    audio = bytearray()
    communicate = edge_tts.Communicate(text, voice, rate=RATE, pitch=PITCH)
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio":
            audio.extend(chunk["data"])
    return bytes(audio)


def _edge(text, language, timeout, attempts):
    """MP3 giọng HoaiMy/Aria từ dịch vụ online."""
    error = None
    for _ in range(attempts):  # dịch vụ thỉnh thoảng ngắt kết nối: thử lại
        try:
            audio = asyncio.run(asyncio.wait_for(_synthesize_async(text, VOICES[language]), timeout))
        except VoiceUnavailable:
            raise
        except Exception as exc:  # mất mạng, hết giờ, dịch vụ đổi giao thức
            error = exc
            continue
        if audio:
            return audio
        error = ValueError("không có âm thanh")
    raise VoiceUnavailable(f"HoaiMy online lỗi: {error.__class__.__name__}")


# ------------------------------------------------------------------- piper --

def piper_available(language="vi"):
    name = PIPER_VOICES.get(language)
    return bool(name) and (PIPER_VOICE_DIR / f"{name}.onnx").exists()


def _load_piper(language):
    if language in _piper:
        return _piper[language]
    name = PIPER_VOICES.get(language)
    if not name:
        raise VoiceUnavailable("Piper chỉ có giọng tiếng Việt.")
    path = PIPER_VOICE_DIR / f"{name}.onnx"
    if not path.exists():
        raise VoiceUnavailable("Chưa tải giọng Piper: chạy python backend/download_voice.py")
    try:
        try:
            from piper_tts import PiperVoice, SynthesisConfig
        except ImportError:
            from piper import PiperVoice, SynthesisConfig
    except ImportError as exc:
        raise VoiceUnavailable("Máy chủ chưa cài piper-tts.") from exc
    voice = PiperVoice.load(str(path))
    _piper[language] = (voice, SynthesisConfig(length_scale=PIPER_LENGTH_SCALE))
    return _piper[language]


def _piper_synthesize(text, language):
    """WAV đọc bằng Piper ngay trên máy chủ (không cần mạng)."""
    with _piper_lock:  # một mô hình dùng chung: đọc lần lượt từng câu
        try:
            voice, config = _load_piper(language)
            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as wav:
                voice.synthesize_wav(text, wav, syn_config=config)
        except VoiceUnavailable:
            raise
        except Exception as exc:
            raise VoiceUnavailable(f"Piper lỗi: {exc.__class__.__name__}") from exc
    audio = buffer.getvalue()
    if len(audio) <= 44:  # chỉ có phần đầu file WAV
        raise VoiceUnavailable("Piper không đọc ra âm thanh.")
    return audio


# --------------------------------------------------------------- chọn giọng --

def synthesize(text, language, *, edge_timeout=None):
    """(âm thanh, kiểu file) của câu [text] đọc bằng giọng nữ tiếng [language]
    ('vi'/'en'). Câu hay lặp lại (lời chào, câu hỏi lại) được giữ sẵn."""
    global _edge_paused_until
    if language not in VOICES:
        raise VoiceUnavailable("Chỉ đọc được tiếng Việt hoặc tiếng Anh.")
    key = (language, text)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    engine = _engine_setting()
    fallback = engine == "auto" and piper_available(language)
    errors = []
    result = None
    if engine in ("auto", "edge") and (not fallback or time.monotonic() >= _edge_paused_until):
        timeout = edge_timeout or (_EDGE_TIMEOUT_WITH_FALLBACK if fallback else _EDGE_TIMEOUT_ALONE)
        try:
            result = (_edge(text, language, timeout, attempts=1 if fallback else 2), "audio/mpeg")
        except VoiceUnavailable as exc:
            errors.append(str(exc))
            if fallback:
                _edge_paused_until = time.monotonic() + _EDGE_PAUSE_SECONDS
    if result is None and engine in ("auto", "piper"):
        try:
            result = (_piper_synthesize(text, language), "audio/wav")
        except VoiceUnavailable as exc:
            errors.append(str(exc))
    if result is None:
        raise VoiceUnavailable("; ".join(errors) or "Không có bộ đọc nào.")
    with _lock:
        _cache[key] = result
        while len(_cache) > _CACHE_SIZE:
            _cache.popitem(last=False)
    return result


# Câu app đọc nhiều nhất (lời chào trong app_strings.dart): tạo sẵn khi máy chủ
# khởi động, để lần mở trợ lý đầu tiên không phải chờ.
WARM_UP = [
    f"{part}! Mình là trợ lý AI HeatWatch. Bạn cần mình giúp gì nào? Bạn cứ nói hoặc gõ chữ nhé."
    for part in ("Chào buổi sáng", "Chào buổi trưa", "Chào buổi chiều", "Chào buổi tối")
] + [
    "Xin chào bạn!",
    "Mình đây. Bạn cần mình giúp gì thêm không?",
]


def start_warm_up(logger, sentences=WARM_UP):
    """Tạo sẵn giọng đọc các câu chào ở luồng nền (lỗi thì bỏ qua). Được chờ
    lâu hơn: lần kết nối đầu tới dịch vụ online thường chậm."""
    def run():
        for text in sentences:
            try:
                synthesize(text, "vi", edge_timeout=_EDGE_TIMEOUT_ALONE)
            except VoiceUnavailable as exc:
                logger.warning("Giọng đọc máy chủ chưa sẵn sàng: %s", exc)
                return
        logger.info("Giọng đọc máy chủ: đã tạo sẵn %d câu chào.", len(sentences))
    thread = threading.Thread(target=run, name="voice-warm-up", daemon=True)
    thread.start()
    return thread


@bp.get("/api/tts")
def tts():
    text = " ".join(str(request.args.get("text", "")).split())
    language = request.args.get("lang", "vi")
    if not text:
        return jsonify(error="Thiếu câu cần đọc."), 400
    if len(text) > MAX_CHARS:
        return jsonify(error=f"Câu cần đọc dài quá {MAX_CHARS} ký tự."), 400
    if language not in VOICES:
        return jsonify(error="Chỉ đọc được tiếng Việt (vi) hoặc tiếng Anh (en)."), 400
    try:
        audio, mimetype = synthesize(text, language)
    except VoiceUnavailable as exc:
        current_app.logger.warning("Giọng đọc máy chủ: %s", exc)
        return jsonify(error="Giọng đọc đang không dùng được."), 503
    response = Response(audio, mimetype=mimetype)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


MAX_STT_BYTES = 3 * 1024 * 1024
DEFAULT_STT_RATE_LIMIT = 30
_stt_hits = defaultdict(deque)
_stt_hits_lock = threading.Lock()


def _stt_rate_limit():
    try:
        value = int(os.getenv("STT_RATE_LIMIT", "").strip() or DEFAULT_STT_RATE_LIMIT)
    except ValueError:
        value = DEFAULT_STT_RATE_LIMIT
    return max(1, value)


def _stt_rate_limited(key, window=60.0):
    limit = _stt_rate_limit()
    now = time.monotonic()
    with _stt_hits_lock:
        hits = _stt_hits[key]
        while hits and now - hits[0] > window:
            hits.popleft()
        if len(hits) >= limit:
            return True
        hits.append(now)
        return False
_STT_ALLOWED_MIMES = {
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/aac",
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/webm",
    "audio/ogg",
}
_STT_PROMPT = (
    "Chép lại chính xác lời nói tiếng Việt (hoặc tiếng Anh nếu người nói nói tiếng Anh) "
    "trong đoạn âm thanh này thành một dòng văn bản thuần có dấu đầy đủ, không giải thích, "
    "không thêm dấu ngoặc kép. Nếu đoạn âm thanh chỉ có tiếng ồn, im lặng, nhạc, tiếng TV "
    "hoặc không nghe rõ người nói thì trả về chuỗi rỗng. Không đoán, không tự thêm chữ."
)


def _transcribe_with_gemini(audio_bytes, mime_type):
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise VoiceUnavailable("Máy chủ chưa cấu hình GEMINI_API_KEY để nhận dạng giọng nói.")
    configured = os.getenv("GEMINI_STT_MODEL", "").strip() or os.getenv("GEMINI_MODEL", "").strip()
    candidates = []
    for m in (configured, "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-2.5-flash"):
        if m and m not in candidates:
            candidates.append(m)
    b64 = base64.b64encode(audio_bytes).decode("ascii")
    payload = json.dumps(
        {
            "contents": [
                {
                    "parts": [
                        {"text": _STT_PROMPT},
                        {"inlineData": {"mimeType": mime_type, "data": b64}},
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.0, "maxOutputTokens": 120},
        }
    ).encode("utf-8")
    last_err = ""
    for model in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        req = Request(
            url,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": key,
            },
        )
        try:
            with urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            parts = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [])
            )
            text = " ".join(str(p.get("text", "")).strip() for p in parts if p.get("text")).strip()
            text = text.strip('"\'“” \n\r\t')
            return text[:300]
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:200]
            last_err = f"{model} HTTP {exc.code}: {body}"
            if exc.code in (400, 404):
                continue
            break
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            last_err = f"{model}: {exc}"
            break
    raise VoiceUnavailable(f"Không nhận dạng được âm thanh ({last_err}).")


@bp.post("/api/stt")
def stt():
    if _stt_rate_limited(request.remote_addr or "?"):
        return jsonify(error="Bạn gửi giọng nói nhanh quá, đợi một chút rồi thử lại."), 429
    if "audio" in request.files:
        f = request.files["audio"]
        audio_bytes = f.read(MAX_STT_BYTES + 1)
        mime_type = (f.mimetype or "audio/mp4").split(";")[0].strip().lower()
    else:
        audio_bytes = request.get_data(cache=False, as_text=False)
        mime_type = (request.content_type or "audio/mp4").split(";")[0].strip().lower()
    if not audio_bytes:
        return jsonify(error="Thiếu dữ liệu âm thanh."), 400
    if len(audio_bytes) > MAX_STT_BYTES:
        return jsonify(error="Đoạn âm thanh quá dài."), 413
    if mime_type == "audio/x-m4a" or mime_type == "audio/m4a":
        mime_type = "audio/mp4"
    elif mime_type == "audio/x-wav":
        mime_type = "audio/wav"
    if mime_type not in _STT_ALLOWED_MIMES:
        mime_type = "audio/mp4"
    try:
        text = _transcribe_with_gemini(audio_bytes, mime_type)
    except VoiceUnavailable as exc:
        current_app.logger.warning("STT máy chủ: %s", exc)
        return jsonify(error=str(exc)), 503
    current_app.logger.info("STT máy chủ nghe được: %r", text)
    return jsonify(text=text)
