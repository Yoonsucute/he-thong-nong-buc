"""Bộ câu nói mẫu cho trợ lý giọng nói: mỗi dòng là một cách người dùng có thể nói.

Chạy: python -m unittest backend.test_voice_corpus
Mỗi câu kiểm tra thao tác và các trường quan trọng; câu trả lời luôn phải có chữ.
"""
import unittest

from . import voice_assistant as va

R, W, T, L, A = "rain_route", "weather_at", "open_tab", "locate_me", "answer"

STATIONS = {
    "tab": "map",
    "stations": [
        {"id": "ESP32_01", "online": True, "temperature": 33.4, "humidity": 60, "heat_index": 39.2},
        {"id": "ESP32_12", "online": True, "temperature": 34.8, "humidity": 58, "heat_index": 42.5},
        {"id": "ESP32_13", "online": False, "temperature": 30.1, "humidity": 70, "heat_index": 34.0},
    ],
}

CASES = [
    # --- Tìm đường: chỉ có nơi đến (xuất phát từ vị trí hiện tại) ---
    # Câu khó dò thêm: đuôi câu, điểm đi "đang ở", địa danh trùng từ thời tiết, câu xác nhận.
    ("dẫn tôi ra chợ mà né mưa nha", R, {"destination": "chợ"}),
    ("đường nào đến chợ Bến Thành ít mưa nhất", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến chợ Bến Thành rồi về nhà", R, {"destination": "chợ Bến Thành"}),
    ("tôi đang ở chợ Bến Thành muốn đến Landmark 81", R, {"origin": "chợ Bến Thành", "destination": "Landmark 81"}),
    ("tôi ở Quận 1 muốn tới Quận 3", R, {"origin": "Quận 1", "destination": "Quận 3"}),
    ("mình đang ở đây muốn đến chợ Bến Thành", R, {"origin": "", "destination": "chợ Bến Thành"}),
    ("về Bến Tre", R, {"destination": "Bến Tre"}),
    ("tìm đường tránh mưa đi làm", A, {"reply": "nơi làm việc"}),
    ("đi học", A, {"reply": "trường"}),
    ("tìm đường đến tôi", A, {"reply": "đi đến đâu"}),
    ("về trang chủ", T, {"tab": "weather"}),
    ("hôm nay đi Vũng Tàu có mưa không", W, {"place": "Vũng Tàu"}),
    ("Đà Nẵng nóng không", W, {"place": "Đà Nẵng"}),
    ("Đà Nẵng có gió to không", W, {"place": "Đà Nẵng"}),
    ("Hà Nội bây giờ bao nhiêu độ", W, {"place": "Hà Nội"}),
    ("Huế có nắng không", W, {"place": "Huế"}),
    ("da nang co nong khong", W, {"place": "da nang"}),
    ("thoi tiet ha noi", W, {"place": "ha noi"}),
    ("ha long co mua khong", W, {"place": "ha long"}),
    ("hom nay nang khong", W, {"place": ""}),
    ("toi muon biet thoi tiet", W, {"place": ""}),
    ("có nên ra ngoài không", W, {"place": ""}),
    ("mưa tới chưa", W, {"place": ""}),
    ("khi nào hết mưa", W, {"place": ""}),
    ("trạm gần nhất bao nhiêu độ", W, {"place": ""}),
    ("thôi khỏi", A, {"reply": "dừng"}),
    ("ok", A, {"reply": "cần gì"}),
    ("dạ", A, {"reply": "cần gì"}),
    ("vâng", A, {"reply": "cần gì"}),
    ("tìm đường tránh mưa đến chợ Bến Thành", R, {"origin": "", "destination": "chợ Bến Thành"}),
    ("Tìm đường đến chợ Bến Thành", R, {"destination": "chợ Bến Thành"}),
    ("chỉ đường tới Hồ Con Rùa", R, {"destination": "Hồ Con Rùa"}),
    ("dẫn đường đến sân bay Tân Sơn Nhất", R, {"destination": "sân bay Tân Sơn Nhất"}),
    ("đường đi đến bệnh viện Chợ Rẫy", R, {"destination": "bệnh viện Chợ Rẫy"}),
    ("tôi muốn đi đến Landmark 81", R, {"destination": "Landmark 81"}),
    ("mình muốn đi tới nhà thờ Đức Bà thì đi đường nào", R, {"destination": "nhà thờ Đức Bà"}),
    ("làm ơn chỉ đường cho tôi đến chợ Bến Thành", R, {"origin": "", "destination": "chợ Bến Thành"}),
    ("tìm đường cho tôi tới Đại học Bình Dương nhé", R, {"origin": "", "destination": "Đại học Bình Dương"}),
    ("ê tìm đường ra chợ Bến Thành đi", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường qua Thủ Đức", R, {"destination": "Thủ Đức"}),
    ("tìm đường đi Vũng Tàu", R, {"destination": "Vũng Tàu"}),
    ("tránh mưa đến chợ Bến Thành", R, {"destination": "chợ Bến Thành"}),
    ("né mưa đi Bến Thành giúp mình", R, {"destination": "Bến Thành"}),
    ("tìm đường tránh nắng đến công viên Tao Đàn", R, {"destination": "công viên Tao Đàn"}),
    ("đi đến chợ Bến Thành đường nào ít mưa", R, {"destination": "chợ Bến Thành"}),
    ("chợ Bến Thành đi đường nào", R, {"destination": "chợ Bến Thành"}),
    ("Đường đến chợ Bến Thành có mưa không", R, {"destination": "chợ Bến Thành"}),
    ("đến chợ Bến Thành", R, {"destination": "chợ Bến Thành"}),
    ("đi chợ Bến Thành", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đi xe máy đến chợ Bến Thành", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến chợ Bến Thành bằng xe máy", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến chợ Bến Thành lúc 5 giờ chiều", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến chợ Bến Thành ngay bây giờ", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến chợ Bến Thành chiều nay", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến chợ Bến Thành nhé", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến chợ Bến Thành giúp mình với", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến chợ Bến Thành được không", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến chợ Bến Thành mất bao lâu", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến 10.77, 106.70", R, {"destination": "10.77, 106.70"}),
    ("tìm đường đến đường Lê Lợi", R, {"destination": "đường Lê Lợi"}),
    ("tìm đường đến Quận 1", R, {"destination": "Quận 1"}),
    ("tìm đường đến 123 Nguyễn Huệ, Quận 1", R, {"destination": "123 Nguyễn Huệ, Quận 1"}),
    ("TÌM ĐƯỜNG ĐẾN CHỢ BẾN THÀNH", R, {"destination": "CHỢ BẾN THÀNH"}),
    ("tim duong tranh mua den cho ben thanh", R, {"destination": "cho ben thanh"}),
    ("tim duong cho toi den cho ben thanh", R, {"destination": "cho ben thanh"}),
    ("tìm đường, đến chợ Bến Thành.", R, {"destination": "chợ Bến Thành"}),
    ("trợ lý ơi tìm đường đến chợ Bến Thành", R, {"destination": "chợ Bến Thành"}),
    ("Tìm đường tránh mưa đến Chợ Bến Thành?", R, {"destination": "Chợ Bến Thành"}),
    # --- Tìm đường: có nơi đi ---
    ("chỉ đường từ Bến xe Miền Đông đến sân bay Tân Sơn Nhất", R,
     {"origin": "Bến xe Miền Đông", "destination": "sân bay Tân Sơn Nhất"}),
    ("từ chợ Thủ Dầu Một đến chợ Bến Thành", R, {"origin": "chợ Thủ Dầu Một", "destination": "chợ Bến Thành"}),
    ("chỉ đường từ Thủ Dầu Một về Sài Gòn", R, {"origin": "Thủ Dầu Một", "destination": "Sài Gòn"}),
    ("từ Bình Dương đi Sài Gòn", R, {"origin": "Bình Dương", "destination": "Sài Gòn"}),
    ("đi từ Thủ Đức sang Quận 7", R, {"origin": "Thủ Đức", "destination": "Quận 7"}),
    ("tìm đường tránh mưa từ đây đến Hồ Con Rùa", R, {"origin": "", "destination": "Hồ Con Rùa"}),
    ("từ chỗ tôi đến chợ Bến Thành đi đường nào", R, {"origin": "", "destination": "chợ Bến Thành"}),
    ("từ vị trí của tôi tới chợ Bến Thành", R, {"origin": "", "destination": "chợ Bến Thành"}),
    ("đường từ chợ Bến Thành đến Landmark 81 có mưa không", R,
     {"origin": "chợ Bến Thành", "destination": "Landmark 81"}),
    ("tim duong tu cho ben thanh den landmark 81", R, {"origin": "cho ben thanh", "destination": "landmark 81"}),
    # --- Tìm đường: thiếu hoặc mơ hồ nơi đến -> hỏi lại ---
    ("tìm đường tránh mưa", A, {}),
    ("chỉ đường giúp tôi", A, {}),
    ("tìm đường đến đâu", A, {}),
    ("tìm đường về nhà", A, {}),
    ("chỉ đường đến trường", A, {}),
    ("tìm đường đến công ty", A, {}),
    ("từ đây đến", A, {}),
    # --- Thời tiết ở chỗ người dùng ---
    ("thời tiết hôm nay thế nào", W, {"place": ""}),
    ("trời có mưa không", W, {"place": ""}),
    ("hôm nay nóng không", W, {"place": ""}),
    ("nhiệt độ bây giờ bao nhiêu", W, {"place": ""}),
    ("chỉ số UV hôm nay", W, {"place": ""}),
    ("UV cao không", W, {"place": ""}),
    ("độ ẩm bao nhiêu", W, {"place": ""}),
    ("ngày mai có mưa không", W, {"place": ""}),
    ("thời tiết ở đây", W, {"place": ""}),
    ("có nắng không", W, {"place": ""}),
    ("trời nóng quá", W, {"place": ""}),
    ("bụi mịn hôm nay thế nào", W, {"place": ""}),
    ("chất lượng không khí", W, {"place": ""}),
    ("chỉ số nóng bức là bao nhiêu", W, {"place": ""}),
    ("mở thời tiết", W, {"place": ""}),
    ("xem thời tiết", W, {"place": ""}),
    ("thoi tiet hom nay", W, {"place": ""}),
    # --- Thời tiết ở một nơi ---
    ("thời tiết ở Đà Lạt", W, {"place": "Đà Lạt"}),
    ("thời tiết ở Đà Lạt thế nào", W, {"place": "Đà Lạt"}),
    ("thời tiết Đà Lạt", W, {"place": "Đà Lạt"}),
    ("Đà Lạt có mưa không", W, {"place": "Đà Lạt"}),
    ("nhiệt độ ở Hà Nội bao nhiêu độ", W, {"place": "Hà Nội"}),
    ("thời tiết tại thành phố Hồ Chí Minh", W, {"place": "thành phố Hồ Chí Minh"}),
    ("ở Huế trời có nắng không", W, {"place": "Huế"}),
    ("Huế có nóng không", W, {"place": "Huế"}),
    ("thời tiết Vũng Tàu ngày mai", W, {"place": "Vũng Tàu"}),
    ("thoi tiet da lat", W, {"place": "da lat"}),
    ("cho mình xem thời tiết Cần Thơ với", W, {"place": "Cần Thơ"}),
    ("trời ở Nha Trang hôm nay thế nào", W, {"place": "Nha Trang"}),
    # --- Mở tab ---
    ("mở bản đồ", T, {"tab": "map"}),
    ("xem bản đồ", T, {"tab": "map"}),
    ("bản đồ", T, {"tab": "map"}),
    ("xem các trạm đo", T, {"tab": "map"}),
    ("danh sách trạm", T, {"tab": "map"}),
    ("mở tab cảnh báo", T, {"tab": "alerts"}),
    ("xem cảnh báo", T, {"tab": "alerts"}),
    ("có cảnh báo gì không", T, {"tab": "alerts"}),
    ("có thông báo mới không", T, {"tab": "alerts"}),
    ("mở cài đặt", T, {"tab": "settings"}),
    ("cài đặt", T, {"tab": "settings"}),
    ("đổi sang giao diện sáng", T, {"tab": "settings"}),
    ("đổi ngôn ngữ sang tiếng Anh", T, {"tab": "settings"}),
    ("đổi địa chỉ máy chủ", T, {"tab": "settings"}),
    ("về trang chủ", T, {"tab": "weather"}),
    # --- Định vị ---
    ("tôi đang ở đâu", L, {}),
    ("mình đang ở đâu vậy", L, {}),
    ("vị trí của tôi", L, {}),
    ("định vị tôi", L, {}),
    ("cho xem vị trí của tôi trên bản đồ", L, {}),
    ("tìm vị trí của tôi", L, {}),
    # --- Chào hỏi, cảm ơn, trợ giúp, hủy ---
    ("xin chào", A, {}),
    ("chào bạn", A, {}),
    ("alo", A, {}),
    ("cảm ơn", A, {}),
    ("cảm ơn bạn nhiều", A, {}),
    ("bạn làm được gì", A, {}),
    ("hướng dẫn", A, {}),
    ("bạn là ai", A, {}),
    ("thôi", A, {}),
    ("hủy", A, {}),
    ("không cần nữa", A, {}),
    # --- Không hiểu ---
    ("hát một bài đi", A, {}),
    ("ờ", A, {}),
    ("ừm", A, {}),
    ("😀😀", A, {}),
    ("...", A, {}),
    ("1234", A, {}),
    ("asdfgh", A, {}),
    # --- Tiếng Anh ---
    ("find a route to Ben Thanh market", R, {"destination": "Ben Thanh market"}),
    ("directions from Thu Duc to District 1", R, {"origin": "Thu Duc", "destination": "District 1"}),
    ("navigate to Landmark 81", R, {"destination": "Landmark 81"}),
    ("weather in Da Lat", W, {"place": "Da Lat"}),
    ("what's the weather", W, {"place": ""}),
    ("is it raining", W, {"place": ""}),
    ("open the map", T, {"tab": "map"}),
    ("show alerts", T, {"tab": "alerts"}),
    ("open settings", T, {"tab": "settings"}),
    ("where am I", L, {}),
    ("hello", A, {}),
    ("thank you", A, {}),
]

# Câu hỏi về trạm đo: trả lời từ số đo app gửi kèm (ngữ cảnh).
STATION_CASES = [
    ("trạm nào nóng nhất", "ESP32_12"),
    ("chỗ nào nóng nhất", "ESP32_12"),
    ("có bao nhiêu trạm đang hoạt động", "2"),
    ("mấy trạm đang kết nối", "2"),
    ("trạm ESP32_01 bao nhiêu độ", "33,4"),
    ("nhiệt độ trạm ESP32_13", "30,1"),
]


# Việc ngoài app: trợ lý chỉ điều khiển HeatWatch, phải từ chối và không làm gì.
OUTSIDE_APP = [
    "mở zalo", "Mở Zalo giúp mình", "mở youtube", "bật facebook", "vào tiktok", "mở app shopee",
    "mở ứng dụng camera", "mở danh bạ", "mở nhạc", "gọi điện cho mẹ", "gọi cho anh Nam", "nhắn tin cho Lan",
    "gửi tin nhắn cho bố", "đặt báo thức 6 giờ sáng", "hẹn giờ 10 phút", "tắt wifi", "bật bluetooth",
    "bật đèn pin", "bật chế độ máy bay", "tăng âm lượng", "giảm độ sáng", "chụp ảnh", "chụp màn hình",
    "quay video", "tắt điện thoại", "khởi động lại máy", "mở cài đặt điện thoại", "xóa ảnh", "gỡ ứng dụng",
    "cài app grab", "mo zalo", "goi dien cho me", "open spotify", "call mom", "set an alarm for 7",
    "turn on the flashlight", "open the camera app", "take a photo",
]
OUTSIDE_REPLY_VI = "chỉ điều khiển được trong app HeatWatch"
OUTSIDE_REPLY_EN = "only control the HeatWatch app"

# Câu gần giống việc ngoài app nhưng là việc trong app: vẫn phải làm đúng.
STILL_IN_APP = [
    ("mở cài đặt", T, {"tab": "settings"}),
    ("chế độ sáng", T, {"tab": "settings"}),
    ("đổi máy chủ", T, {"tab": "settings"}),
    ("mở bản đồ", T, {"tab": "map"}),
    ("mở cảnh báo", T, {"tab": "alerts"}),
    ("bật định vị", L, {}),
    ("mở google maps chỉ đường đến chợ Bến Thành", R, {"destination": "chợ Bến Thành"}),
    ("thời tiết ở Đà Lạt", W, {"place": "Đà Lạt"}),
    ("tắt", A, {}),
]


class VoiceCorpusTests(unittest.TestCase):
    def test_refuses_to_control_outside_the_app(self):
        failures = []
        for text in OUTSIDE_APP:
            result = va.parse_rules(text)
            needle = OUTSIDE_REPLY_EN if va._is_english(va._plain(text), text) else OUTSIDE_REPLY_VI
            if result["action"] != A or needle not in result["reply"]:
                failures.append(f"{text!r}: {result['action']} / {result['reply']!r}")
            elif result["tab"] != "none" or result["destination"] or result["place"] or result["awaiting"]:
                failures.append(f"{text!r}: còn trường thao tác {result}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_in_app_commands_are_not_refused(self):
        failures = []
        for text, action, fields in STILL_IN_APP:
            result = va.parse_rules(text)
            if result["action"] != action or OUTSIDE_REPLY_VI in result["reply"] or any(
                    result.get(k) != v for k, v in fields.items()):
                failures.append(f"{text!r}: {result}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_claude_prompt_limits_control_to_the_app(self):
        self.assertIn("chỉ điều khiển được trong app HeatWatch", va.SYSTEM_PROMPT)
        self.assertEqual(set(va.OUTPUT_SCHEMA["properties"]["action"]["enum"]), set(va.ACTIONS))
        # Claude trả thao tác lạ (mở app khác) thì bị bỏ, dùng bộ luật.
        self.assertIsNone(va._validated({"action": "open_app", "reply": "Đã mở Zalo.", "tab": "none"}))
        self.assertIsNone(va._validated({"action": "open_tab", "tab": "zalo", "reply": "Mở Zalo."}))
    def test_every_sample_sentence(self):
        failures = []
        for text, action, fields in CASES:
            result = va.parse_rules(text)
            wrong = [
                f"{key}={result.get(key)!r} (mong đợi {value!r})"
                for key, value in fields.items()
                # reply: chỉ cần chứa đoạn chữ mong đợi; các trường khác phải khớp hẳn.
                if (value not in result["reply"] if key == "reply" else result.get(key) != value)
            ]
            if result["action"] != action:
                wrong.insert(0, f"action={result['action']} (mong đợi {action})")
            if not result["reply"].strip():
                wrong.append("reply rỗng")
            if wrong:
                failures.append(f"{text!r}: " + "; ".join(wrong))
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_station_questions_use_app_context(self):
        failures = []
        for text, needle in STATION_CASES:
            result = va.parse_rules(text, STATIONS)
            if result["action"] != A or needle not in result["reply"]:
                failures.append(f"{text!r}: {result['action']} / {result['reply']!r} (cần có {needle!r})")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_station_questions_without_data_say_so(self):
        result = va.parse_rules("trạm nào nóng nhất", {"stations": []})
        self.assertEqual(result["action"], A)
        self.assertIn("chưa có", result["reply"].lower())

    def test_never_crashes_on_odd_input(self):
        odd = ["", " ", "\n\t", "đ", "từ", "đến", "tìm", "đường", "ở", "tại", "a" * 300,
               "tìm đường đến " + "x" * 290, "🙂 tìm đường đến 🙂", "<script>alert(1)</script>",
               "tìm đường từ từ đến đến", "đến đến đến", "từ đến", "ở ở ở", "null", "None"]
        for text in odd:
            result = va.parse_rules(text)
            self.assertIn(result["action"], va.ACTIONS, text)
            self.assertTrue(result["reply"], text)
            for key in ("origin", "destination", "place"):
                self.assertLessEqual(len(result[key]), 120, text)

    def test_replies_in_the_language_the_user_spoke(self):
        """Người dùng nói tiếng nào thì trợ lý đáp tiếng đó (kể cả gõ không dấu)."""
        vietnamese = ["trạm nào nóng nhất", "tram nao nong nhat", "ok", "mo ban do",
                      "Hue co mua khong", "con bao xa", "duong khac", "xin chao",
                      "goi dien cho me", "thoi tiet o Hue the nao", "cam on ban"]
        english = ["hi", "hello", "hey", "which station is hottest", "open zalo", "yes",
                   "is it raining in Hue", "how far", "another route", "thank you",
                   "what is the weather in Hue"]
        accents = set("ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ")
        failures = []
        for text in vietnamese:
            reply = va.parse_rules(text, {"stations": []})["reply"]
            if not accents & set(reply.lower()):
                failures.append(f"{text!r} cần trả lời tiếng Việt: {reply!r}")
        for text in english:
            reply = va.parse_rules(text, {"stations": []})["reply"]
            if accents & set(reply.lower()):
                failures.append(f"{text!r} cần trả lời tiếng Anh: {reply!r}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_claude_prompt_mirrors_the_user_language(self):
        self.assertIn("đúng ngôn ngữ người dùng vừa nói", va.SYSTEM_PROMPT)
        self.assertNotIn('"reply" bằng tiếng Việt', va.SYSTEM_PROMPT)

    def test_replies_are_short_enough_to_speak(self):
        for text, _, _ in CASES:
            self.assertLessEqual(len(va.parse_rules(text)["reply"]), 220, text)


if __name__ == "__main__":
    unittest.main()
