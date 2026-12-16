"""Thử Gemini Live nhận câu gọi "Xin chào trợ lý" (không in khóa bí mật).

Chạy trong thư mục he_thong_nong_buc:  python tool/test_live_wake.py
Kết quả ghi ra tool/test_live_wake.log
"""
import base64, io, json, os, re, sys, time, unicodedata, wave
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "backend"))
from backend.env_file import load_env_file  # noqa: E402
load_env_file()
from websockets.sync.client import connect  # noqa: E402
from backend import cloud_voice  # noqa: E402

LOG = ROOT / "tool" / "test_live_wake.log"
out = open(LOG, "w", encoding="utf-8")
def log(*a):
    line = " ".join(str(x) for x in a); print(line); out.write(line + "\n"); out.flush()

ENDPOINT = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
KEY = os.getenv("GEMINI_API_KEY", "").strip()
log("Có GEMINI_API_KEY:", bool(KEY))

def plain(t):
    t = unicodedata.normalize("NFD", t.lower()).replace("đ", "d")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", t)).strip()
def is_wake(t): return re.match(r"^xin chao tro (ly|li)\b", plain(t)) is not None

def pcm16k(text):
    audio = cloud_voice._piper_synthesize(text, "vi")
    w = wave.open(io.BytesIO(audio)); rate = w.getframerate(); raw = w.readframes(w.getnframes())
    import array
    src = array.array("h"); src.frombytes(raw)
    n = int(len(src) * 16000 / rate); dst = array.array("h", [0]) * n
    for i in range(n):
        x = i * rate / 16000; j = int(x); f = x - j
        a = src[j]; b = src[j + 1] if j + 1 < len(src) else a
        dst[i] = int(a + (b - a) * f)
    return dst.tobytes()

def transcribe(model, pcm):
    ws = connect(ENDPOINT + "?" + urlencode({"key": KEY}), open_timeout=8, close_timeout=1)
    try:
        ws.send(json.dumps({"setup": {"model": model, "generationConfig": {"responseModalities": ["TEXT"]},
            "inputAudioTranscription": {"mode": "VERBATIM", "languageCodes": ["vi-VN", "en-US"],
                                        "customVocabulary": ["HeatWatch", "Xin chào trợ lý"]}}}))
        first = json.loads(ws.recv(timeout=8))
        if "setupComplete" not in first:
            return None, "setup lỗi: " + json.dumps(first, ensure_ascii=False)[:300]
        pcm = pcm + b"\x00" * 16000 * 2  # 1 giây im lặng
        for off in range(0, len(pcm), 3200):
            ws.send(json.dumps({"realtimeInput": {"audio": {"mimeType": "audio/pcm;rate=16000",
                "data": base64.b64encode(pcm[off:off + 3200]).decode()}}}))
            time.sleep(0.1)
        ws.send('{"realtimeInput":{"audioStreamEnd":true}}')
        final = []; t0 = time.time()
        while time.time() - t0 < 8:
            try:
                ev = json.loads(ws.recv(timeout=2))
            except TimeoutError:
                break
            sc = ev.get("serverContent") or {}
            seg = (sc.get("inputTranscription") or {}).get("text", "").strip()
            if seg: final.append(seg)
            if sc.get("turnComplete") or sc.get("generationComplete"):
                break
        return " ".join(final), "ok"
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {str(e)[:300]}"
    finally:
        ws.close()

if __name__ == "__main__":
    phrases = ["Xin chào trợ lý", "Xin chào trợ lý, hôm nay trời có nóng không", "Hôm nay trời nóng quá", "Chào trợ lý"]
    audios = {}
    for p in phrases:
        try:
            audios[p] = pcm16k(p)
        except Exception as e:  # noqa: BLE001
            log("Không tạo được giọng đọc:", p, type(e).__name__, e)
    models = [os.getenv("GEMINI_LIVE_STT_MODEL", "").strip(), "models/gemini-transcribe-live-1", "models/gemini-3.5-transcribe-live"]
    for model in [m for m in dict.fromkeys(models) if m]:
        log("\n=== Mô hình:", model)
        for p, pcm in audios.items():
            text, status = transcribe(model, pcm)
            if text is None:
                log("  LỖI:", status); break
            log(f"  Nói: {p!r} -> nghe: {text!r} -> mở trợ lý: {is_wake(text)}")
    log("\nXONG")
