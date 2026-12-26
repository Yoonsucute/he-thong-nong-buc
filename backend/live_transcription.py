"""Relay one microphone turn to Gemini Transcribe Live after detecting speech."""
import base64
from collections import defaultdict, deque
import json
import os
import re
import threading
import time
import unicodedata
from urllib.parse import urlencode

from flask import current_app, request
from flask_sock import Sock
from simple_websocket import ConnectionClosed as ClientClosed
from websockets.exceptions import ConnectionClosed as GeminiClosed
from websockets.sync.client import connect
import webrtcvad

SAMPLE_RATE = 16000
FRAME_BYTES = 640  # 20 ms, mono PCM16
MAX_MESSAGE_BYTES = 32768
MAX_AUDIO_BYTES = SAMPLE_RATE * 2 * 16
IDLE_SECONDS = 5.5
TURN_SECONDS = 20
DEFAULT_WAKE_SESSION_SECONDS = 1800  # tối đa 30 phút/phiên nghe nền liên tục
DEFAULT_LIVE_TURNS_PER_MIN = 25      # tối đa 25 lượt gửi lên Gemini Live/phút/IP
# Nghe nền giữa tiếng ồn liên tục (đường phố, TV): đã nghe ra câu gọi mà chừng này giây vẫn chưa im lặng
# thì báo luôn, không đợi hết lượt (trước đây có khi tới 20 giây).
WAKE_EARLY_SECONDS = 2.0
# Câu gọi ở bất kỳ đâu trong lời nghe được: "xin chào trợ lý", "chào trợ lí", "Ừ, xin chào trợ lý"...
_WAKE_IN_TEXT = re.compile(r"(?:\b(?:xin|sin)\s+)?\bch[aàả]o[\s,.!]+(?:tr|ch)[ợơờo]\s+l[ýíyi]\b", re.I)
_slots = threading.BoundedSemaphore(8)
_wake_slots = threading.BoundedSemaphore(6)
_live_hits = defaultdict(deque)
_live_hits_lock = threading.Lock()


def _wake_session_seconds():
    try:
        value = float(os.getenv("LIVE_WAKE_MAX_SECONDS", "").strip() or DEFAULT_WAKE_SESSION_SECONDS)
    except ValueError:
        value = DEFAULT_WAKE_SESSION_SECONDS
    return max(30.0, value)


def _live_turns_per_min():
    try:
        value = int(os.getenv("LIVE_TURNS_PER_MIN", "").strip() or DEFAULT_LIVE_TURNS_PER_MIN)
    except ValueError:
        value = DEFAULT_LIVE_TURNS_PER_MIN
    return max(1, value)


def _live_rate_limited(key, window=60.0):
    limit = _live_turns_per_min()
    now = time.monotonic()
    with _live_hits_lock:
        hits = _live_hits[key]
        while hits and now - hits[0] > window:
            hits.popleft()
        if len(hits) >= limit:
            return True
        hits.append(now)
        return False
_ENDPOINT = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)


class SpeechGate:
    """Require several speech frames, keep the leading syllable, and end on silence."""

    def __init__(self):
        self.vad = webrtcvad.Vad(3)
        self.preroll = deque(maxlen=16)
        self.recent = deque(maxlen=13)
        self.started = False
        self.quiet_frames = 0

    def feed(self, frame):
        # WebRTC retains speech briefly after a signal. Require energy in this
        # frame too, so a single tap cannot make its silent tail count as speech.
        samples = memoryview(frame).cast("h")
        quiet = sum(value * value for value in samples) < len(samples) * 90**2
        voiced = self.vad.is_speech(frame, SAMPLE_RATE) and not quiet
        if self.started:
            self.quiet_frames = 0 if voiced else self.quiet_frames + 1
            return frame
        self.preroll.append(frame)
        self.recent.append(voiced)
        if sum(self.recent) < 9:
            return b""
        self.started = True
        return b"".join(self.preroll)

    @property
    def ended(self):
        return self.started and self.quiet_frames >= 37


class LiveTranscript:
    def __init__(self, socket):
        self.socket = socket
        self.final_segments = []
        self.completed = False

    def setup(self, *, wake=False):
        vocabulary = ["HeatWatch", "Thủ Dầu Một", "Phú Hòa", "chợ Bến Thành"]
        if wake:
            vocabulary.append("Xin chào trợ lý")
        self.socket.send(json.dumps({"setup": {
            "model": os.getenv("GEMINI_LIVE_STT_MODEL", "").strip() or "models/gemini-transcribe-live-1",
            "generationConfig": {"responseModalities": ["TEXT"]},
            "inputAudioTranscription": {
                "mode": "VERBATIM",
                "languageCodes": ["vi-VN", "en-US"],
                "customVocabulary": vocabulary,
            },
        }}))
        if "setupComplete" not in json.loads(self.socket.recv(timeout=5)):
            raise ValueError("Unexpected Gemini setup event")

    def audio(self, pcm):
        self.socket.send(json.dumps({"realtimeInput": {"audio": {
            "mimeType": "audio/pcm;rate=16000",
            "data": base64.b64encode(pcm).decode("ascii"),
        }}}))

    def end_audio(self):
        self.socket.send('{"realtimeInput":{"audioStreamEnd":true}}')

    @property
    def final_text(self):
        return " ".join(self.final_segments)[:1000]

    def read(self, timeout):
        event = json.loads(self.socket.recv(timeout=timeout))
        content = event.get("serverContent") or {}
        segment = (content.get("inputTranscription") or {}).get("text", "").strip()
        interim = (content.get("interimInputTranscription") or {}).get("text", "").strip()
        activity = (event.get("voiceActivity") or {}).get("type")
        if activity == "ACTIVITY_START" or interim:
            self.completed = False
        if segment:
            self.final_segments.append(segment)
        if content.get("generationComplete") or content.get("turnComplete"):
            self.completed = True
        if interim:
            return " ".join(filter(None, [self.final_text, interim]))[:1000]
        return self.final_text if segment else ""


def wake_text(text):
    """Lời nghe được bắt đầu từ câu gọi, viết lại thành "Xin chào trợ lý …"; không có câu gọi thì None.

    App chỉ mở trợ lý khi câu bắt đầu bằng "xin chào trợ lý": có tiếng khác lọt vào trước ("Hôm nay nóng quá,
    xin chào trợ lý") hay máy nghe thành "Chào trợ lý" thì trước đây app bỏ qua.
    """
    text = unicodedata.normalize("NFC", text or "")
    match = _WAKE_IN_TEXT.search(text)
    if match is None:
        return None
    rest = text[match.end():].lstrip(" ,.!?…")
    return f"Xin chào trợ lý {rest}".strip()


def _emit(client, kind, text=""):
    client.send(json.dumps({"type": kind, "text": text}, ensure_ascii=False))


def _read_available(transcript, client, timeout=0, *, emit_partial=True):
    """Đọc các sự kiện đang có; trả về lời nghe được mới nhất (rỗng nếu chưa có)."""
    latest = ""
    for _ in range(32):
        try:
            caption = transcript.read(timeout)
        except TimeoutError:
            return latest
        if caption:
            latest = caption
            if emit_partial:
                _emit(client, "partial", caption)
        timeout = 0
    return latest


def _turn(client, connect_upstream, *, wake=False, session_deadline=None, rate_key=None):
    gate = SpeechGate()
    data = bytearray()
    outbound = bytearray()
    received = 0
    last_input = time.monotonic()
    deadline = None if wake else last_input + TURN_SECONDS
    idle_deadline = last_input + IDLE_SECONDS
    transcript = None
    heard = ""
    wake_seen = None
    try:
        while deadline is None or time.monotonic() < deadline:
            now = time.monotonic()
            if wake and session_deadline is not None and now >= session_deadline:
                return False
            if wake and now - last_input >= 8:
                return False
            if not wake and not gate.started and now >= idle_deadline:
                break
            message = client.receive(timeout=.04)
            if message == "end":
                if wake:
                    return False
                break
            if message is not None:
                if not isinstance(message, bytes):
                    raise ValueError("Unexpected live STT message")
                last_input = time.monotonic()
                if not wake or gate.started:
                    received += len(message)
                    if received > MAX_AUDIO_BYTES:
                        break
                data.extend(message)
                length = len(data) // FRAME_BYTES * FRAME_BYTES
                for offset in range(0, length, FRAME_BYTES):
                    outbound.extend(gate.feed(bytes(data[offset:offset + FRAME_BYTES])))
                    if gate.ended:
                        break
                del data[:length]
            if gate.started and transcript is None:
                if rate_key is not None and _live_rate_limited(rate_key):
                    if not wake:
                        _emit(client, "error")
                    return False
                transcript = LiveTranscript(connect_upstream())
                transcript.setup(wake=wake)
                if wake:
                    deadline = time.monotonic() + TURN_SECONDS
                else:
                    _emit(client, "speech")
            if transcript is not None:
                if len(outbound) >= 5 * FRAME_BYTES or gate.ended:
                    transcript.audio(outbound)
                    outbound.clear()
                heard = _read_available(transcript, client, emit_partial=not wake) or heard
                if wake and wake_seen is None and wake_text(heard):
                    wake_seen = time.monotonic()
            if gate.ended:
                break
            if wake_seen is not None and time.monotonic() - wake_seen >= WAKE_EARLY_SECONDS:
                break  # ồn liên tục: đã có câu gọi, báo luôn
        if transcript is None:
            if not wake:
                _emit(client, "final")
            return False
        if not wake:
            _emit(client, "ending")
        elif wake_seen is not None and not gate.ended:
            _emit(client, "final", wake_text(heard))  # báo sớm giữa tiếng ồn: không đợi Gemini chốt lời
            return True
        if outbound:
            transcript.audio(outbound)
        transcript.end_audio()
        final_deadline = time.monotonic() + 4
        while not transcript.completed and time.monotonic() < final_deadline:
            heard = _read_available(transcript, client, timeout=.18, emit_partial=not wake) or heard
        text = transcript.final_text if transcript.completed else ""
        if wake:
            woken = wake_text(text) or wake_text(heard)
            if woken or text:
                _emit(client, "final", woken or text)
            return True
        _emit(client, "final", text)
        return False
    finally:
        if transcript is not None:
            transcript.socket.close()


def init_live_transcription(app):
    app.config.setdefault("SOCK_SERVER_OPTIONS", {"max_message_size": MAX_MESSAGE_BYTES})
    sock = Sock(app)

    @sock.route("/api/stt/live")
    def live_transcription(client):
        wake = request.args.get("mode") == "wake"
        slots = _wake_slots if wake else _slots
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not key or not slots.acquire(blocking=False):
            _emit(client, "error")
            return
        def connect_upstream():
            return connect(
                _ENDPOINT + "?" + urlencode({"key": key}),
                open_timeout=5,
                close_timeout=.5,
            )

        client_ip = request.remote_addr or "?"
        session_deadline = (time.monotonic() + _wake_session_seconds()) if wake else None
        try:
            while _turn(
                client,
                connect_upstream,
                wake=wake,
                session_deadline=session_deadline,
                rate_key=client_ip,
            ):
                pass
        except ClientClosed:
            return
        except (GeminiClosed, OSError, TimeoutError, ValueError) as error:
            current_app.logger.warning("Live STT ended: %s", type(error).__name__)
            try:
                _emit(client, "error")
            except ClientClosed:
                pass
        finally:
            slots.release()

