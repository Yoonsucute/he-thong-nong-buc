import os
import unittest
from unittest.mock import patch

from . import cloud_voice as cv
from .app import app


class CloudVoiceTests(unittest.TestCase):
    """Giọng đọc máy chủ cho Chrome không có giọng tiếng Việt. Không gọi mạng,
    không nạp mô hình: HoaiMy online và Piper được thay bằng hàm giả."""

    def setUp(self):
        cv._cache.clear()
        cv._edge_paused_until = 0.0
        cv._stt_hits.clear()
        self.client = app.test_client()
        self.edge_calls = []
        self.piper_calls = []
        env = patch.dict(os.environ, {"TTS_ENGINE": "auto"})
        env.start()
        self.addCleanup(env.stop)
        self.use(piper=True)

    def use(self, edge_errors=0, edge_audio=b"ID3edge-mp3", piper=True, piper_error=False):
        async def edge(text, voice):
            self.edge_calls.append((text, voice))
            if len(self.edge_calls) <= edge_errors:
                raise ConnectionError("service closed")
            return edge_audio

        def piper_synth(text, language):
            self.piper_calls.append((text, language))
            if piper_error:
                raise cv.VoiceUnavailable("Piper lỗi")
            return b"RIFFpiper-wav"

        for name, value in (("_synthesize_async", edge), ("_piper_synthesize", piper_synth),
                            ("piper_available", lambda language="vi": piper and language == "vi")):
            patcher = patch.object(cv, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def get(self, **query):
        return self.client.get("/api/tts", query_string=query)

    def test_vietnamese_reply_is_read_by_female_hoaimy(self):
        response = self.get(text="Chào buổi tối! Mình là trợ lý AI HeatWatch.", lang="vi")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "audio/mpeg")
        self.assertEqual(response.data, b"ID3edge-mp3")
        self.assertEqual(self.edge_calls, [("Chào buổi tối! Mình là trợ lý AI HeatWatch.", "vi-VN-HoaiMyNeural")])
        self.assertEqual(self.piper_calls, [])

    def test_english_reply_uses_english_female_voice(self):
        self.assertEqual(self.get(text="Hi there.", lang="en").status_code, 200)
        self.assertEqual(self.edge_calls[0][1], "en-US-AriaNeural")

    def test_language_defaults_to_vietnamese_and_spaces_are_tidied(self):
        self.get(text="  Mình   đây!\n")
        self.assertEqual(self.edge_calls, [("Mình đây!", "vi-VN-HoaiMyNeural")])

    def test_hoaimy_down_piper_reads_offline_at_once(self):
        self.use(edge_errors=99)
        with self.assertNoLogs(app.logger, "WARNING"):
            response = self.get(text="Đang xem thời tiết ở Huế.")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "audio/wav")
        self.assertEqual(response.data, b"RIFFpiper-wav")
        # Còn Piper dự phòng: không thử lại HoaiMy, không bắt người dùng chờ.
        self.assertEqual(len(self.edge_calls), 1)
        self.assertEqual(self.piper_calls, [("Đang xem thời tiết ở Huế.", "vi")])

    def test_after_a_failure_hoaimy_rests_for_five_minutes(self):
        self.use(edge_errors=1)
        self.get(text="Câu một")
        self.get(text="Câu hai")
        self.assertEqual(len(self.edge_calls), 1)
        self.assertEqual(len(self.piper_calls), 2)
        cv._edge_paused_until = 0.0
        self.assertEqual(self.get(text="Câu ba").mimetype, "audio/mpeg")

    def test_hoaimy_wait_is_short_when_piper_can_take_over(self):
        seen = []
        with patch.object(cv, "_edge", lambda text, lang, timeout, attempts: seen.append((timeout, attempts)) or b"mp3"):
            cv.synthesize("Có Piper", "vi")
            cv.synthesize("Tiếng Anh", "en")
        self.assertEqual(seen, [(cv._EDGE_TIMEOUT_WITH_FALLBACK, 1), (cv._EDGE_TIMEOUT_ALONE, 2)])

    def test_piper_engine_never_goes_online(self):
        with patch.dict(os.environ, {"TTS_ENGINE": "piper"}):
            self.assertEqual(self.get(text="Xin chào").mimetype, "audio/wav")
        self.assertEqual(self.edge_calls, [])

    def test_edge_engine_never_uses_piper(self):
        self.use(edge_errors=99)
        with patch.dict(os.environ, {"TTS_ENGINE": "edge"}), self.assertLogs(app.logger, "WARNING"):
            self.assertEqual(self.get(text="Xin chào").status_code, 503)
        self.assertEqual(len(self.edge_calls), 2)
        self.assertEqual(self.piper_calls, [])

    def test_english_has_no_piper_voice_so_it_retries_online(self):
        self.use(edge_errors=1)
        response = self.get(text="Hello", lang="en")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(self.edge_calls), 2)
        self.assertEqual(self.piper_calls, [])

    def test_without_the_piper_voice_file_hoaimy_gets_two_tries(self):
        self.use(edge_errors=1, piper=False)
        self.assertEqual(self.get(text="Xin chào").status_code, 200)
        self.assertEqual(len(self.edge_calls), 2)

    def test_everything_down_gives_503_so_the_app_shows_text_only(self):
        self.use(edge_errors=99, piper_error=True)
        with self.assertLogs(app.logger, "WARNING"):
            response = self.get(text="Xin chào")
        self.assertEqual(response.status_code, 503)
        self.assertIn("error", response.get_json())
        self.assertFalse(cv._cache)

    def test_empty_online_audio_falls_back_to_piper(self):
        self.use(edge_audio=b"")
        self.assertEqual(self.get(text="Xin chào").mimetype, "audio/wav")

    def test_repeated_sentences_come_from_the_cache(self):
        for _ in range(3):
            self.assertEqual(self.get(text="Xin chào bạn!").status_code, 200)
        self.get(text="Xin chào bạn!", lang="en")
        self.assertEqual(len(self.edge_calls), 2)

    def test_cache_stays_small(self):
        for i in range(cv._CACHE_SIZE + 10):
            cv.synthesize(f"câu {i}", "vi")
        self.assertEqual(len(cv._cache), cv._CACHE_SIZE)

    def test_greetings_are_prepared_when_the_server_starts(self):
        with self.assertLogs(app.logger, "INFO"):
            cv.start_warm_up(app.logger).join(5)
        self.assertEqual(len(self.edge_calls), len(cv.WARM_UP))
        self.assertIn("Chào buổi tối! Mình là trợ lý AI HeatWatch. Bạn cần mình giúp gì nào? "
                      "Bạn cứ nói hoặc gõ chữ nhé.", [text for text, _ in self.edge_calls])
        self.assertEqual(self.get(text="Xin chào bạn!").status_code, 200)
        self.assertEqual(len(self.edge_calls), len(cv.WARM_UP))

    def test_warm_up_stops_quietly_when_nothing_works(self):
        self.use(edge_errors=99, piper_error=True)
        with self.assertLogs(app.logger, "WARNING"):
            cv.start_warm_up(app.logger).join(5)
        self.assertEqual(len(self.piper_calls), 1)

    def test_bad_requests_are_refused_without_reading(self):
        for query in ({}, {"text": "   "}, {"text": "a" * 301}, {"text": "Bonjour", "lang": "fr"},
                      {"text": "x", "lang": "vi-VN"}):
            response = self.get(**query)
            self.assertEqual(response.status_code, 400, query)
            self.assertIn("error", response.get_json())
        self.assertEqual(self.get(text="a" * 300).status_code, 200)
        self.assertEqual(len(self.edge_calls), 1)

    def test_stt_rate_limited_per_ip(self):
        with patch.dict(os.environ, {"STT_RATE_LIMIT": "2"}), \
                patch.object(cv, "_transcribe_with_gemini", return_value="xin chào"):
            r1 = self.client.post("/api/stt", data=b"audio-1", content_type="audio/mp4")
            r2 = self.client.post("/api/stt", data=b"audio-2", content_type="audio/mp4")
            r3 = self.client.post("/api/stt", data=b"audio-3", content_type="audio/mp4")
        self.assertEqual((r1.status_code, r2.status_code, r3.status_code), (200, 200, 429))


@unittest.skipUnless(cv.piper_available("vi"), "chưa tải giọng Piper (python backend/download_voice.py)")
class RealPiperTests(unittest.TestCase):
    """Piper thật trên máy này: đọc offline, đủ dấu thanh, nhanh."""

    def test_reads_vietnamese_with_tones_quickly(self):
        import time
        import wave
        import io
        start = time.monotonic()
        audio = cv._piper_synthesize("Trạm Thủ Dầu Một đang ba mươi chín độ, trời rất nóng.", "vi")
        with wave.open(io.BytesIO(audio)) as wav:
            seconds = wav.getnframes() / wav.getframerate()
        self.assertGreater(seconds, 1.5)
        self.assertLess(time.monotonic() - start, 15)
        voice, _ = cv._load_piper("vi")
        phonemes = [p for sentence in voice.phonemize("Thủ Dầu Một nóng") for p in sentence]
        ids = voice.config.phoneme_id_map
        self.assertTrue(all(p in ids for p in phonemes), "giọng mất dấu thanh")
        self.assertTrue(any(p.isdigit() for p in phonemes), "không có dấu thanh")


if __name__ == "__main__":
    unittest.main()
