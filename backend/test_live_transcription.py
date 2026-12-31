import json
import os
import struct
import time
import unittest
from unittest.mock import Mock, patch

from backend import live_transcription as lt
from backend.live_transcription import FRAME_BYTES, LiveTranscript, _turn


class FakeClient:
    def __init__(self, audio):
        self.messages = iter([*audio, "end"])
        self.events = []

    def receive(self, timeout):
        return next(self.messages)

    def send(self, message):
        self.events.append(json.loads(message))


class LiveTranscriptionTests(unittest.TestCase):
    def test_silence_does_not_open_gemini_or_submit_a_question(self):
        client = FakeClient([bytes(FRAME_BYTES * 5)] * 56)
        upstream = Mock()
        _turn(client, upstream)
        upstream.assert_not_called()
        self.assertEqual(client.events, [{"type": "final", "text": ""}])

    def test_short_taps_do_not_start_a_voice_turn(self):
        frames = []
        for index in range(60):
            frame = bytearray(FRAME_BYTES)
            if index in (5, 10, 15):
                for offset in range(0, 44, 2):
                    struct.pack_into("<h", frame, offset, 16000 if offset % 4 == 0 else -16000)
            frames.append(bytes(frame))
        client = FakeClient(frames)
        upstream = Mock()
        _turn(client, upstream)
        upstream.assert_not_called()
        self.assertEqual(client.events, [{"type": "final", "text": ""}])

    def test_a_partial_is_display_only(self):
        socket = Mock()
        socket.recv.side_effect = [
            '{"serverContent":{"interimInputTranscription":{"text":"Thời tiết"}}}',
            '{"serverContent":{"inputTranscription":{"text":"Thời tiết hôm nay?"},"generationComplete":true}}',
        ]
        result = LiveTranscript(socket)
        self.assertEqual(result.read(0), "Thời tiết")
        self.assertEqual(result.final_text, "")
        self.assertFalse(result.completed)
        self.assertEqual(result.read(0), "Thời tiết hôm nay?")
        self.assertEqual(result.final_text, "Thời tiết hôm nay?")
        self.assertTrue(result.completed)

    def test_wake_session_stops_when_deadline_reached(self):
        client = FakeClient([bytes(FRAME_BYTES * 5)] * 10)
        upstream = Mock()
        cont = _turn(client, upstream, wake=True, session_deadline=time.monotonic() - 1)
        self.assertFalse(cont)
        upstream.assert_not_called()

    def test_wake_phrase_is_found_anywhere_and_rewritten_for_the_app(self):
        # Người dùng báo 17/12: nói "Xin chào trợ lý" mà trợ lý không mở. App chỉ nhận câu BẮT ĐẦU bằng câu gọi.
        self.assertEqual(lt.wake_text("Hôm nay trời nóng quá. Xin chào trợ lý."), "Xin chào trợ lý")
        self.assertEqual(lt.wake_text("Chào trợ lí."), "Xin chào trợ lý")
        self.assertEqual(lt.wake_text("Ừ, xin chào trợ lý, thời tiết ở Huế"), "Xin chào trợ lý thời tiết ở Huế")
        self.assertIsNone(lt.wake_text("Chào bạn."))
        self.assertIsNone(lt.wake_text("Chợ Lý Thái Tổ"))

    def _wake_turn(self, frames, transcripts, *, end_after):
        class Gate:
            def __init__(self):
                self.count = 0
                self.started = False

            def feed(self, frame):
                self.count += 1
                self.started = True
                return frame

            @property
            def ended(self):
                return self.count >= end_after

        socket = Mock()
        socket.recv.side_effect = lambda timeout=None: (
            transcripts.pop(0) if transcripts else (_ for _ in ()).throw(TimeoutError()))
        upstream = Mock(return_value=socket)
        client = FakeClient([bytes(FRAME_BYTES)] * frames)
        with patch.object(lt, "SpeechGate", Gate), patch.object(lt.LiveTranscript, "setup"):
            cont = _turn(client, upstream, wake=True)
        return cont, client.events

    def test_wake_turn_sends_the_rewritten_phrase(self):
        cont, events = self._wake_turn(5, [
            '{"serverContent":{"inputTranscription":{"text":"Hôm nay nóng quá. Xin chào trợ lý."},'
            '"turnComplete":true}}'], end_after=5)
        self.assertTrue(cont)
        self.assertEqual(events, [{"type": "final", "text": "Xin chào trợ lý"}])

    def test_wake_turn_reports_early_in_constant_noise(self):
        # Ồn liên tục (không bao giờ im lặng): có câu gọi thì báo sau WAKE_EARLY_SECONDS, không đợi hết 20 giây.
        transcripts = ['{"serverContent":{"interimInputTranscription":{"text":"xin chào trợ lý"}}}']
        start = time.monotonic()
        with patch.object(lt, "WAKE_EARLY_SECONDS", 0.05):
            class Slow(FakeClient):
                def receive(self, timeout):
                    time.sleep(0.01)
                    return super().receive(timeout)
            with patch.object(lt, "SpeechGate") as gate_cls, patch.object(lt.LiveTranscript, "setup"):
                gate = gate_cls.return_value
                gate.feed.side_effect = lambda frame: frame
                gate.started = True
                gate.ended = False
                socket = Mock()
                socket.recv.side_effect = lambda timeout=None: (
                    transcripts.pop(0) if transcripts else (_ for _ in ()).throw(TimeoutError()))
                client = Slow([bytes(FRAME_BYTES)] * 400)
                cont = _turn(client, Mock(return_value=socket), wake=True)
        self.assertTrue(cont)
        self.assertLess(time.monotonic() - start, 3)
        self.assertEqual(client.events, [{"type": "final", "text": "Xin chào trợ lý"}])

    def test_live_rate_limit_blocks_excess_turns_per_ip(self):
        lt._live_hits.clear()
        with patch.dict(os.environ, {"LIVE_TURNS_PER_MIN": "2"}):
            self.assertFalse(lt._live_rate_limited("10.0.0.1"))
            self.assertFalse(lt._live_rate_limited("10.0.0.1"))
            self.assertTrue(lt._live_rate_limited("10.0.0.1"))
            self.assertFalse(lt._live_rate_limited("10.0.0.2"))


if __name__ == "__main__":
    unittest.main()

