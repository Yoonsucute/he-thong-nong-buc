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

    def test_live_rate_limit_blocks_excess_turns_per_ip(self):
        lt._live_hits.clear()
        with patch.dict(os.environ, {"LIVE_TURNS_PER_MIN": "2"}):
            self.assertFalse(lt._live_rate_limited("10.0.0.1"))
            self.assertFalse(lt._live_rate_limited("10.0.0.1"))
            self.assertTrue(lt._live_rate_limited("10.0.0.1"))
            self.assertFalse(lt._live_rate_limited("10.0.0.2"))


if __name__ == "__main__":
    unittest.main()

