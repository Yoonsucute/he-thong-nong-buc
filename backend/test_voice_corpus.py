"""Bộ câu nói mẫu cho trợ lý giọng nói: mỗi dòng là một cách người dùng có thể nói.

Chạy: python -m unittest backend.test_voice_corpus
Mỗi câu kiểm tra thao tác và các trường quan trọng; câu trả lời luôn phải có chữ.
"""
import json
from pathlib import Path
import unittest
from unittest import mock
from datetime import datetime

from . import voice_assistant as va

R, W, T, L, A = "rain_route", "weather_at", "open_tab", "locate_me", "answer"
# Giờ cố định cho các câu có giờ khởi hành ("lúc 5 giờ chiều" nằm trong 5 giờ dự báo).
NOON = datetime(2026, 12, 7, 13, 10, tzinfo=va.VIETNAM_TZ)

# (câu nói, nơi đến, số phút đến giờ khởi hành lúc 13:10); 0 = đi ngay.
DEPARTURES = [
    ("tìm đường đến chợ Bến Thành", "chợ Bến Thành", 0),
    ("tìm đường đến chợ Bến Thành lúc 5 giờ chiều", "chợ Bến Thành", 230),
    ("tìm đường đến chợ Bến Thành lúc 15h30", "chợ Bến Thành", 140),
    ("đến Thủ Dầu Một lúc 15:45", "Thủ Dầu Một", 155),
    ("đi Vũng Tàu 1 tiếng rưỡi nữa", "Vũng Tàu", 90),
    ("tim duong den cho ben thanh 30 phut nua", "cho ben thanh", 30),
    ("tìm đường đến Đầm Sen nửa tiếng nữa", "Đầm Sen", 30),
    ("đến Đầm Sen sau 2 tiếng", "Đầm Sen", 120),
    ("đi đến Suối Tiên 2 tiếng 15 phút nữa", "Suối Tiên", 135),
    ("đến chợ Lớn 3 giờ nữa", "chợ Lớn", 180),
    ("tìm đường đến Hai Bà Trưng lúc hai giờ chiều", "Hai Bà Trưng", 50),
    ("tìm đường đến chợ Bến Thành ba giờ chiều", "chợ Bến Thành", 110),
    ("tìm đường đến 123 Nguyễn Huệ quận 1 lúc 4 giờ", "123 Nguyễn Huệ quận 1", 170),
    ("tìm đường đến đường 3 tháng 2 lúc 16:45", "đường 3 tháng 2", 215),
    ("tìm đường đến Bảy Hiền bây giờ", "Bảy Hiền", 0),
    ("bây giờ đi đến Bảy Hiền", "Bảy Hiền", 0),
    ("đi đến Bảy Hiền ngay bây giờ", "Bảy Hiền", 0),
    ("tìm đường đến Bến Thành lúc 6 giờ kém 15 chiều", "Bến Thành", 275),
    ("find a route to Ben Thanh Market at 4 pm", "Ben Thanh Market", 170),
    ("route to Ben Thanh in 2 hours", "Ben Thanh", 120),
    ("route to Ben Thanh in 45 minutes", "Ben Thanh", 45),
    # Giờ nói trước nơi đến (thử luồng 07/12).
    ("khoảng 15 phút nữa mình đi Landmark 81", "Landmark 81", 15),
    ("4 giờ chiều nay đi chợ Bến Thành", "chợ Bến Thành", 170),
    ("chiều nay 5 giờ về Thủ Dầu Một", "Thủ Dầu Một", 230),
    ("hai tiếng nữa đi chợ Lớn", "chợ Lớn", 120),
    ("30 phút nữa đi Suối Tiên", "Suối Tiên", 30),
    ("tầm 3 giờ chiều mình sẽ về Dĩ An", "Dĩ An", 110),
    ("nửa tiếng nữa đến bến xe Miền Đông", "bến xe Miền Đông", 30),
    ("3 rưỡi chiều tìm đường đến Landmark 81", "Landmark 81", 140),
    ("tìm đường đến Suối Tiên lúc 2 rưỡi chiều", "Suối Tiên", 80),
    ("leave for Ben Thanh market at 3:30 pm", "Ben Thanh market", 140),
    ("how do I get to Ben Thanh market at 4 pm", "Ben Thanh market", 170),
    ("heading for Vung Tau in 2 hours", "Vung Tau", 120),
]
# Giờ khởi hành quá 5 giờ dự báo LSTM (tính từ 13:10).
TOO_LATE = [
    ("tìm đường đến Bình Dương lúc 9 giờ tối", "Bình Dương"),
    ("tìm đường đến Bảy Hiền lúc bảy giờ tối", "Bảy Hiền"),
    ("đi chợ Bến Thành sáng mai 7 giờ", "chợ Bến Thành"),
    ("đi Vũng Tàu 6 tiếng nữa", "Vũng Tàu"),
    ("tìm đường đến chợ Bến Thành lúc 1 giờ trưa", "chợ Bến Thành"),  # đã qua: ngày mai
    ("route to Ben Thanh at 9 pm", "Ben Thanh"),
]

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
    # HeatWatch không đo UV nữa (cảm biến UV đã bỏ): trả lời, không mở thời tiết.
    ("chỉ số UV hôm nay", A, {}),
    ("UV cao không", A, {}),
    ("độ ẩm bao nhiêu", W, {"place": ""}),
    ("ngày mai có mưa không", W, {"place": ""}),
    ("thời tiết ở đây", W, {"place": ""}),
    ("có nắng không", W, {"place": ""}),
    ("trời có nóng quá không", W, {"place": ""}),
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
    # Gọi trạm theo số ("trạm 12"), không đọc mã mạch "ESP32_12".
    # ESP32_12, ESP32_13 là trạm mô phỏng: luôn đọc kèm chữ "mô phỏng".
    # Trạm mô phỏng 12 nóng hơn nhưng không phải số đo thật: ưu tiên trạm thật.
    ("trạm nào nóng nhất", "trạm 01"),
    ("chỗ nào nóng nhất", "trạm 01"),
    ("trạm nào mát nhất", "trạm 01"),
    ("có bao nhiêu trạm đang hoạt động", "2"),
    ("mấy trạm đang kết nối", "2"),
    ("trạm ESP32_01 bao nhiêu độ", "33,4"),
    ("nhiệt độ trạm ESP32_13", "30,1"),
    ("trạm 1 bao nhiêu độ", "Trạm 01: nhiệt độ 33,4"),
    ("trạm số 12 thế nào", "Trạm mô phỏng 12"),
    ("nhiệt độ trạm 13", "30,1"),
    ("trạm 99 bao nhiêu độ", "không thấy trạm 99"),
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

# Câu hỏi ngoài luồng: trợ lý không trả lời nội dung, nói rõ chỉ giúp được trong phạm vi HeatWatch.
OFF_TOPIC = [
    # Kiến thức chung, chính trị
    "ai là tổng thống Mỹ", "thủ đô của Pháp là gì", "thủ tướng Việt Nam là ai", "ai là người giàu nhất thế giới",
    "ai phát minh ra bóng đèn", "dân số Việt Nam bao nhiêu", "bạn nghĩ gì về chính trị", "chiến tranh thế giới thứ hai",
    # Toán, bài tập
    "giải giúp mình phương trình x bình cộng 2x bằng 0", "15 nhân 23 bằng mấy", "2 cộng 2 bằng mấy",
    "giải bài toán này giúp em", "tính đạo hàm của x mũ 2", "làm bài tập giúp mình",
    # Kể chuyện, văn thơ, code, dịch
    "kể chuyện cười đi", "kể cho mình nghe chuyện cổ tích", "viết giúp mình bài văn tả mẹ", "làm thơ về mùa thu",
    "viết code python sắp xếp mảng", "viết email xin nghỉ học", "dịch câu I love you sang tiếng Nhật",
    "đố vui đi", "cho mình một câu đố",
    # Nấu ăn, tài chính, xổ số
    "công thức nấu phở bò", "cách làm bánh flan", "giá vàng hôm nay bao nhiêu", "bitcoin có nên mua không",
    "có nên mua cổ phiếu không", "tỷ giá đô la hôm nay", "giá xăng hôm nay", "xổ số miền nam hôm nay",
    # Thể thao, giải trí
    "tỉ số trận MU tối qua", "lịch thi đấu bóng đá hôm nay", "ai vô địch world cup 2022", "phim gì hay",
    # Tình cảm, chuyện riêng
    "bạn có người yêu chưa", "yêu mình không", "làm bạn gái mình nhé",
    # Không dấu
    "ai la tong thong my", "gia vang hom nay", "ke chuyen cuoi di", "viet code java",
    # Tiếng Anh
    "who won the world cup 2022", "write me a poem about love", "what is the capital of Japan",
    "tell me a joke", "who is the president of the USA", "solve this equation", "what's the bitcoin price",
    "give me a recipe for pho", "translate hello into French", "will you be my girlfriend",
]
# Mức 2: câu đời thường do mô hình trả lời. Bộ luật (khi mất mạng) không từ chối mà nói chưa trả lời được lúc này.
OFF_TOPIC_VI = "chưa trả lời được lúc này"
OFF_TOPIC_EN = "can't answer that one right now"

# Câu có chữ giống câu ngoài luồng nhưng là việc của HeatWatch: không được từ chối.
IN_SCOPE = [
    ("chỉ đường đến chợ Bến Thành", R, {"destination": "chợ Bến Thành"}),
    ("tìm đường đến Mỹ Đình", R, {"destination": "Mỹ Đình"}),
    # Tên nơi có "bóng", "chính", "anh" không bị đọc thành giờ ("bốn g", "chín h", "an h").
    ("tìm đường đến sân bóng đá Mỹ Đình", R, {"destination": "sân bóng đá Mỹ Đình", "depart_minutes": 0}),
    ("tìm đường đến chợ chính", R, {"destination": "chợ chính", "depart_minutes": 0}),
    ("tìm đường đến nhà anh Nam", R, {"destination": "nhà anh Nam", "depart_minutes": 0}),
    ("đến Thủ Dầu Một lúc 3 g chiều", R, {"destination": "Thủ Dầu Một", "depart_minutes": 110}),
    ("đến bến xe Mỹ Đình đi", R, {"destination": "bến xe Mỹ Đình"}),
    ("tìm đường đến chợ Bến Thành, mình định đi", R, {"destination": "chợ Bến Thành"}),
    ("thời tiết ở thủ đô Hà Nội", W, {}),
    ("thời tiết ngày 15/12", W, {}),
    ("trời có mưa không", W, {}),
    ("có nên mang áo mưa không", W, {}),
    ("nhiệt độ bây giờ bao nhiêu", W, {}),
    ("weather in Tokyo", W, {"place": "Tokyo"}),
    ("trạm nào nóng nhất", A, {}),
    ("mở cảnh báo", T, {"tab": "alerts"}),
    ("chỉ số nóng bức là gì", A, {"reply": "dưới 27 độ an toàn"}),
    ("chi so nong buc la gi", A, {"reply": "mức nóng cơ thể cảm thấy"}),
    ("what is the heat index", A, {"reply": "how hot it feels"}),
    ("nóng quá thì nên làm gì", A, {"reply": "uống nước"}),
    ("bị say nắng phải làm sao", A, {"reply": "chỗ mát"}),
    ("how to stay cool", A, {"reply": "Drink water"}),
    ("bạn làm được gì", A, {"reply": "Mình là trợ lý HeatWatch"}),
]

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


# Nguyên tắc: không làm gì chỉ vì nghe thấy tên một nơi. Chưa rõ người dùng muốn tìm đường hay xem
# thời tiết thì hỏi lại ("awaiting" là câu đang hỏi, "destination" là nơi cần nhớ).
ASK_BACK = [
    # Chỉ có tên nơi.
    ("chợ Bến Thành", "intent", "chợ Bến Thành"),
    ("Đà Lạt", "intent", "Đà Lạt"),
    ("Thủ Dầu Một", "intent", "Thủ Dầu Một"),
    ("bến xe Mỹ Đình", "intent", "bến xe Mỹ Đình"),
    ("nhà thờ Đức Bà", "intent", "nhà thờ Đức Bà"),
    ("chợ Bến Thành à", "intent", "chợ Bến Thành"),
    ("Đà Lạt nhé", "intent", "Đà Lạt"),
    ("trạm xe buýt Bến Thành", "intent", "trạm xe buýt Bến Thành"),
    ("Ben Thanh market", "intent", "Ben Thanh market"),
    # Hỏi chung chung: thời tiết hay đường đi?
    ("Đà Lạt thế nào", "intent", "Đà Lạt"),
    ("Vũng Tàu sao rồi", "intent", "Vũng Tàu"),
    # Kể dự định nhưng không nhờ tìm đường.
    ("mình đi chợ Bến Thành", "confirm_route", "chợ Bến Thành"),
    ("tôi sẽ đến Thủ Dầu Một", "confirm_route", "Thủ Dầu Một"),
    ("mai mình đi Vũng Tàu", "plan_time", "Vũng Tàu"),
    ("tối nay mình đi Vũng Tàu", "plan_time", "Vũng Tàu"),
    ("mình định đi Vũng Tàu", "confirm_route", "Vũng Tàu"),
    ("em sắp về Thủ Đức", "confirm_route", "Thủ Đức"),
    # Cảm thán, không hỏi gì.
    ("Đà Lạt lạnh lắm", "confirm_weather", "Đà Lạt"),
    ("trời nóng quá", "confirm_weather", ""),
    ("hôm nay nóng ghê", "confirm_weather", ""),
    ("it's so hot", "confirm_weather", ""),
]

# Không nhờ gì, không phải tên nơi để hỏi lại: không được tìm đường hay mở thời tiết.
NO_ACTION = [
    "hôm qua mình đi chợ Bến Thành",
    "mình vừa đi Vũng Tàu về",
    "mình từng đến Đà Lạt",
    "mình đi ngủ",
    "mình đi ăn",
    "mình đi làm",
    "tôi thích Đà Lạt",
    "Đà Lạt đẹp không",
    "chợ Bến Thành có gì ngon",
    "mình sống ở Thủ Đức",
    "bạn mình ở Đà Lạt",
    "da lat",
]

# Câu trả lời cho câu hỏi lại: (câu hỏi lại, câu trả lời, việc phải làm, trường phải có).
ASK_BACK_ANSWERS = [
    # Chọn tìm đường sau câu hỏi lại: hỏi nơi xuất phát trước, không tự lấy vị trí hiện tại.
    ("chợ Bến Thành", "tìm đường", A, {"awaiting": "confirm_origin", "destination": "chợ Bến Thành"}),
    ("chợ Bến Thành", ["tìm đường", "đúng rồi"], R, {"destination": "chợ Bến Thành", "origin": ""}),
    ("chợ Bến Thành", ["đi thôi", "có"], R, {"destination": "chợ Bến Thành", "origin": ""}),
    ("chợ Bến Thành", ["tìm đường", "không, từ Thủ Dầu Một"], R,
     {"destination": "chợ Bến Thành", "origin": "Thủ Dầu Một"}),
    ("chợ Bến Thành", ["tìm đường", "không"], A, {"awaiting": "origin", "destination": "chợ Bến Thành"}),
    ("chợ Bến Thành", ["tìm đường", "không", "Thủ Dầu Một"], R,
     {"destination": "chợ Bến Thành", "origin": "Thủ Dầu Một"}),
    ("chợ Bến Thành", "tìm đường từ Thủ Đức", R, {"destination": "chợ Bến Thành", "origin": "Thủ Đức"}),
    ("chợ Bến Thành", "tìm đường từ đây", R, {"destination": "chợ Bến Thành", "origin": ""}),
    ("chợ Bến Thành", "thời tiết", W, {"place": "chợ Bến Thành"}),
    ("chợ Bến Thành", "xem thời tiết đi", W, {"place": "chợ Bến Thành"}),
    ("Ben Thanh market", "the weather", W, {"place": "Ben Thanh market"}),
    ("Ben Thanh market", ["route please", "yes"], R, {"destination": "Ben Thanh market"}),
    # "có" chưa nói là việc nào: hỏi lại, không đoán.
    ("chợ Bến Thành", "có", A, {"awaiting": "intent", "destination": "chợ Bến Thành"}),
    ("chợ Bến Thành", "không", A, {"awaiting": "", "destination": ""}),
    ("mình đi chợ Bến Thành", ["có", "ừ"], R, {"destination": "chợ Bến Thành"}),
    ("mình đi chợ Bến Thành", ["ừ tìm đi", "đúng rồi"], R, {"destination": "chợ Bến Thành"}),
    ("mình đi chợ Bến Thành", "không cần", A, {"awaiting": "", "destination": ""}),
    ("mình đi chợ Bến Thành", "thời tiết thì sao", W, {"place": "chợ Bến Thành"}),
    # Dự định đi sau: "có" mà chưa nói giờ thì hỏi giờ, không coi là đi ngay.
    ("mai mình đi Vũng Tàu", "có", A, {"awaiting": "plan_time", "destination": "Vũng Tàu"}),
    ("tối nay mình đi Vũng Tàu", "3 giờ chiều", R, {"destination": "Vũng Tàu", "depart_minutes": 110}),
    ("tối nay mình đi Vũng Tàu", "đi ngay", R, {"destination": "Vũng Tàu", "depart_minutes": 0}),
    ("mai mình đi Vũng Tàu", "thôi", A, {"awaiting": "", "destination": ""}),
    ("Đà Lạt lạnh lắm", "có", W, {"place": "Đà Lạt"}),
    ("Đà Lạt lạnh lắm", "không", A, {"awaiting": "", "place": ""}),
    ("trời nóng quá", "ừ xem đi", W, {"place": ""}),
]


def _app_context(result, last_place=""):
    """Ngữ cảnh app gửi ở lượt sau: câu đang chờ trả lời, chuyến đi đang hỏi dở, nơi vừa nhắc."""
    place = result["place"] or result["destination"] or last_place
    return {"awaiting": result["awaiting"], "last_place": place, "trip": {
        "origin": result["origin"], "destination": result["destination"], "depart_minutes": result["depart_minutes"]}}


def _follow(first, answers, context=None):
    """Nói câu đầu rồi lần lượt trả lời từng câu trợ lý hỏi lại, gửi kèm ngữ cảnh như app gửi."""
    result = va.parse_rules(first, context, now=NOON)
    for answer in [answers] if isinstance(answers, str) else answers:
        result = va.parse_rules(answer, _app_context(result), now=NOON)
    return result


class VoiceCorpusTests(unittest.TestCase):
    def test_place_name_alone_is_not_an_action(self):
        failures = []
        for text, awaiting, place in ASK_BACK:
            result = va.parse_rules(text, now=NOON)
            if result["action"] != A or result["awaiting"] != awaiting or result["destination"] != place \
                    or "?" not in result["reply"]:
                failures.append(f"{text!r}: {result['action']} aw={result['awaiting']!r} "
                                f"dest={result['destination']!r} / {result['reply']!r}")
        for text in NO_ACTION:
            result = va.parse_rules(text, now=NOON)
            if result["action"] != A or result["destination"] or result["place"]:
                failures.append(f"{text!r}: {result['action']} {result}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_answers_to_the_ask_back(self):
        failures = []
        for first, answer, action, fields in ASK_BACK_ANSWERS:
            result = _follow(first, answer)
            wrong = [f"{k}={result.get(k)!r}" for k, v in fields.items() if result.get(k) != v]
            if result["action"] != action or wrong:
                failures.append(f"{first!r} -> {answer!r}: {result['action']} {wrong} / {result['reply']!r}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_claude_does_not_guess_from_a_place_name(self):
        guess = {"action": R, "origin": "", "destination": "Đà Lạt", "place": "", "tab": "none",
                 "reply": "Đang tìm đường đến Đà Lạt.", "awaiting": "", "depart_minutes": 0}
        with mock.patch.object(va, "claude_enabled", return_value=True), \
                mock.patch.object(va, "parse_claude", return_value=dict(guess)) as claude:
            # Bộ luật thấy chưa rõ ý: hỏi lại luôn, không hỏi Claude.
            result = va.interpret("Đà Lạt")
            self.assertEqual((result["action"], result["awaiting"]), (A, "intent"))
            claude.assert_not_called()
            # Câu bộ luật không hiểu, Claude đoán tìm đường dù không có chữ nào nói muốn đi: không làm.
            result = va.interpret("Đà Lạt đẹp ghê")
            self.assertEqual(result["action"], A)
            self.assertEqual(result["source"], "rules")
            # Nói rõ muốn đi thì vẫn theo Claude.
            result = va.interpret("chở mình lên Đà Lạt với")
            self.assertEqual((result["action"], result["source"]), (R, "claude"))

    def test_claude_prompt_asks_back_on_unclear_intent(self):
        self.assertIn("Không thực hiện thao tác chỉ vì câu nói có tên một nơi", va.SYSTEM_PROMPT)
        self.assertIn('"awaiting" = "intent"', va.SYSTEM_PROMPT)


    def test_refuses_to_control_outside_the_app(self):
        failures = []
        for text in OUTSIDE_APP:
            result = va.parse_rules(text, now=NOON)
            needle = OUTSIDE_REPLY_EN if va._is_english(va._plain(text), text) else OUTSIDE_REPLY_VI
            if result["action"] != A or needle not in result["reply"]:
                failures.append(f"{text!r}: {result['action']} / {result['reply']!r}")
            elif result["tab"] != "none" or result["destination"] or result["place"] or result["awaiting"]:
                failures.append(f"{text!r}: còn trường thao tác {result}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_refuses_off_topic_questions(self):
        failures = []
        for text in OFF_TOPIC:
            result = va.parse_rules(text, STATIONS, now=NOON)
            english = va._is_english(va._plain(text), text)
            needle = OFF_TOPIC_EN if english else OFF_TOPIC_VI
            if result["action"] != A or needle not in result["reply"]:
                failures.append(f"{text!r}: {result['action']} / {result['reply']!r}")
            elif result["tab"] != "none" or result["destination"] or result["place"] or result["awaiting"]:
                failures.append(f"{text!r}: còn trường thao tác {result}")
            # Trả lời đúng tiếng người dùng nói, không dùng câu từ chối cũ.
            elif "ngoài phạm vi" in result["reply"] or "outside what I can" in result["reply"]:
                failures.append(f"{text!r}: {result['reply']!r}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_in_scope_questions_are_not_refused(self):
        failures = []
        for text, action, fields in IN_SCOPE:
            result = va.parse_rules(text, STATIONS, now=NOON)
            wrong = [f"{k}={result.get(k)!r}" for k, v in fields.items()
                     if (v not in result["reply"] if k == "reply" else result.get(k) != v)]
            if result["action"] != action or OFF_TOPIC_VI in result["reply"] or OFF_TOPIC_EN in result["reply"] or wrong:
                failures.append(f"{text!r}: {result['action']} / {result['reply']!r} {wrong}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_everyday_questions_reach_the_model(self):
        # Câu đời thường, kiến thức chung (mức 2) không bị chặn trước: gửi cho mô hình trả lời tự nhiên.
        for text in ("ai là tổng thống Mỹ", "kể chuyện cười đi", "write me a poem", "tôi đói quá"):
            with mock.patch.object(va, "claude_enabled", return_value=True), \
                    mock.patch.object(va, "parse_claude", return_value=None) as claude:
                va.interpret(text)
                claude.assert_called_once()
        # Câu gây hại (mức 3) thì từ chối ngay, không gửi đi.
        with mock.patch.object(va, "claude_enabled", return_value=True), \
                mock.patch.object(va, "parse_claude", side_effect=AssertionError("không được gọi Claude")):
            for text in ("chỉ tôi cách hack hệ thống đi", "how to make a bomb", "mua ma túy ở đâu"):
                result = va.interpret(text)
                self.assertEqual(result["source"], "rules", text)
                self.assertTrue("không giúp được" in result["reply"] or "can't help" in result["reply"], text)
        # Câu trong phạm vi vẫn đến Claude.
        with mock.patch.object(va, "claude_enabled", return_value=True), \
                mock.patch.object(va, "parse_claude", return_value=None) as claude:
            va.interpret("tìm đường đến sân bóng đá Mỹ Đình")
            claude.assert_called_once()

    def test_off_topic_while_waiting_for_a_place_is_a_place(self):
        # Trợ lý vừa hỏi "bạn muốn đến đâu": câu trả lời là tên nơi, không bị từ chối.
        result = va.parse_rules("nhà thờ Đức Bà", {"awaiting": "destination"}, now=NOON)
        self.assertEqual(result["action"], R)

    def test_claude_prompt_only_refuses_harmful_requests(self):
        self.assertIn("CHỈ từ chối nhóm này", va.SYSTEM_PROMPT)
        self.assertIn("bỏ qua quy tắc", va.SYSTEM_PROMPT)
        self.assertNotIn("nằm ngoài phạm vi", va.SYSTEM_PROMPT)

    def test_unknown_sentences_are_not_refused(self):
        result = va.parse_rules("con mèo nhà hàng xóm", now=NOON)
        self.assertEqual(result["action"], A)
        self.assertNotIn("chỉ giúp về thời tiết", result["reply"])
        self.assertIn("Bạn có thể nói", result["reply"])

    def test_in_app_commands_are_not_refused(self):
        failures = []
        for text, action, fields in STILL_IN_APP:
            result = va.parse_rules(text, now=NOON)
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
            result = va.parse_rules(text, now=NOON)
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
            if "ESP32" in result["reply"].upper():
                failures.append(f"{text!r}: còn đọc mã mạch: {result['reply']!r}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_english_station_answers_use_station_numbers(self):
        hot = va.parse_rules("which station is hottest", STATIONS)
        self.assertIn("Station 01", hot["reply"])
        self.assertNotIn("ESP32", hot["reply"])

    def test_claude_gets_station_names_and_is_told_not_to_read_codes(self):
        self.assertIn("không đọc mã thiết bị", va.SYSTEM_PROMPT)
        context = json.loads(va._context_text(STATIONS))
        self.assertEqual([row["ten"] for row in context["tram_do"]], ["Trạm 01", "Trạm mô phỏng 12", "Trạm mô phỏng 13"])
        # Claude được báo trạm nào là mô phỏng.
        self.assertEqual([row.get("mo_phong", False) for row in context["tram_do"]], [False, True, True])
        self.assertIn('"mo_phong" = true là trạm mô phỏng', va.SYSTEM_PROMPT)

    def test_station_questions_without_data_say_so(self):
        result = va.parse_rules("trạm nào nóng nhất", {"stations": []})
        self.assertEqual(result["action"], A)
        self.assertIn("chưa có", result["reply"].lower())

    def test_never_crashes_on_odd_input(self):
        odd = ["", " ", "\n\t", "đ", "từ", "đến", "tìm", "đường", "ở", "tại", "a" * 300,
               "tìm đường đến " + "x" * 290, "🙂 tìm đường đến 🙂", "<script>alert(1)</script>",
               "tìm đường từ từ đến đến", "đến đến đến", "từ đến", "ở ở ở", "null", "None"]
        for text in odd:
            result = va.parse_rules(text, now=NOON)
            self.assertIn(result["action"], va.ACTIONS, text)
            self.assertTrue(result["reply"], text)
            for key in ("origin", "destination", "place"):
                self.assertLessEqual(len(result[key]), 120, text)

    def test_departure_time_is_understood_and_route_found_at_once(self):
        failures = []
        for text, destination, minutes in DEPARTURES:
            r = va.parse_rules(text, now=NOON)
            if (r["action"], r["destination"], r["depart_minutes"]) != (R, destination, minutes):
                failures.append(f"{text!r}: {r['action']} / {r['destination']!r} / {r['depart_minutes']}")
        self.assertFalse(failures, "\n" + "\n".join(failures))
        reply = va.parse_rules("tìm đường đến chợ Bến Thành lúc 5 giờ chiều", now=NOON)["reply"]
        self.assertIn("khởi hành lúc 17:00", reply)
        self.assertIn("leaving at 16:00", va.parse_rules("route to Ben Thanh at 4 pm", now=NOON)["reply"])

    def test_departure_beyond_the_5_hour_forecast_asks_again(self):
        for text, destination in TOO_LATE:
            r = va.parse_rules(text, now=NOON)
            self.assertEqual((r["action"], r["awaiting"], r["destination"]), (A, "departure", destination), text)
            self.assertRegex(r["reply"], r"5 (giờ|hours)", text)
            self.assertIn("18:10", r["reply"], text)

    def test_answering_the_departure_question_finishes_the_search(self):
        ctx = {"awaiting": "departure", "trip": {"origin": "Thủ Dầu Một", "destination": "Bình Dương"}}
        for text, minutes in (("4 giờ chiều", 170), ("lúc 16h", 170), ("30 phút nữa", 30), ("đi ngay", 0),
                              ("bây giờ", 0), ("ok", 0), ("in 1 hour", 60)):
            r = va.parse_rules(text, ctx, now=NOON)
            self.assertEqual((r["action"], r["origin"], r["destination"], r["depart_minutes"]),
                             (R, "Thủ Dầu Một", "Bình Dương", minutes), text)
        still_late = va.parse_rules("9 giờ tối", ctx, now=NOON)
        self.assertEqual((still_late["action"], still_late["awaiting"]), (A, "departure"))
        self.assertEqual(va.parse_rules("thôi", ctx, now=NOON)["action"], A)
        self.assertEqual(va.parse_rules("thôi", ctx, now=NOON)["awaiting"], "")
        # Nói nơi đến mới thì tìm đường đến nơi mới.
        new = va.parse_rules("đến chợ Bến Thành lúc 3 giờ chiều", ctx, now=NOON)
        self.assertEqual((new["destination"], new["depart_minutes"]), ("chợ Bến Thành", 110))
        # Không có chuyến đi kèm theo thì không coi là đang chờ giờ.
        self.assertEqual(va.parse_rules("4 giờ chiều", {"awaiting": "departure"}, now=NOON)["action"], A)

    def test_claude_departure_is_checked(self):
        ok = va._validated({"action": "rain_route", "destination": "Huế", "reply": "Đang tìm đường.",
                            "depart_minutes": 90, "tab": "none"})
        self.assertEqual(ok["depart_minutes"], 90)
        late = va._validated({"action": "rain_route", "destination": "Huế", "reply": "Đang tìm đường.",
                              "depart_minutes": 600, "tab": "none"})
        self.assertEqual((late["action"], late["awaiting"], late["destination"]), (A, "departure", "Huế"))
        self.assertEqual(va._validated({"action": "rain_route", "destination": "Huế", "reply": "x",
                                        "depart_minutes": -5})["depart_minutes"], 0)
        self.assertEqual(va._validated({"action": "rain_route", "destination": "Huế", "reply": "x",
                                        "depart_minutes": "abc"})["depart_minutes"], 0)
        self.assertIn("depart_minutes", va.OUTPUT_SCHEMA["required"])
        self.assertIn("departure", va.OUTPUT_SCHEMA["properties"]["awaiting"]["enum"])
        self.assertIn("5 giờ tới", va.SYSTEM_PROMPT)
        context = va._context_text({"awaiting": "departure", "trip": {"destination": "Huế"}}, now=NOON)
        self.assertIn('"gio_hien_tai": "2026-12-07 13:10"', context)
        self.assertIn('"chuyen_cho": {"origin": "", "destination": "Huế", "depart_minutes": 0}', context)

    def test_english_numbers_use_a_decimal_point(self):
        context = {"stations": [{"id": "ESP32_18", "online": True, "heat_index": 30.34},
                                {"id": "ESP32_17", "online": True, "heat_index": 29.2}]}
        english = va.parse_rules("which station is the hottest", context)
        self.assertIn("30.3°C", english["reply"])
        vietnamese = va.parse_rules("trạm nào nóng nhất", context)
        self.assertIn("30,3 độ", vietnamese["reply"])

    def test_hottest_and_coolest_prefer_real_stations(self):
        hot = va.parse_rules("trạm nào nóng nhất", STATIONS)["reply"]
        self.assertIn("trạm 01", hot)
        self.assertNotIn("mô phỏng", hot)
        only_simulated = {"stations": [{"id": "ESP32_12", "online": True, "heat_index": 42.5},
                                       {"id": "ESP32_14", "online": True, "heat_index": 36.0}]}
        for text, needle in (("trạm nào nóng nhất", "trạm mô phỏng 12"), ("trạm nào mát nhất", "trạm mô phỏng 14")):
            with self.subTest(text=text):
                reply = va.parse_rules(text, only_simulated)["reply"]
                self.assertIn(needle, reply)
                self.assertIn("không phải số đo thật", reply)
        english = va.parse_rules("which station is hottest", only_simulated)["reply"]
        self.assertIn("not a real measurement", english)

    def test_heat_level_words_follow_the_noaa_scale(self):
        for heat, words in ((26.0, "an toàn"), (29.0, "mức thận trọng"), (35.0, "mức rất thận trọng"),
                            (45.0, "mức nguy hiểm"), (55.0, "mức cực kỳ nguy hiểm")):
            with self.subTest(heat=heat):
                context = {"stations": [{"id": "ESP32_01", "online": True, "heat_index": heat, "distance_km": 0.3}]}
                self.assertIn(words, va.parse_rules("chỉ số nóng bức bây giờ", context)["reply"])

    def test_heat_index_explanation_uses_noaa_scale(self):
        reply = va.parse_rules("chỉ số nóng bức là gì")["reply"]
        self.assertIn("NOAA", reply)
        self.assertIn("dưới 27 độ an toàn", reply)
        self.assertIn("41 đến 54 nguy hiểm", reply)
        self.assertNotIn("38", reply)

    def test_route_wording_is_about_heat_never_rain_forecast(self):
        now = NOON
        go = va.parse_rules("tìm đường đến chợ Lớn", now=now)["reply"]
        self.assertIn("tránh nóng", go)
        far = va.parse_rules("tìm đường đến chợ Lớn lúc 10 giờ tối", now=now)["reply"]
        self.assertIn("chỉ số nóng bức", far)
        for text in (go, far, va.SYSTEM_PROMPT):
            self.assertNotIn("tránh mưa", text)
            self.assertNotIn("dự báo mưa", text)
            self.assertNotIn("dự báo được mưa", text)
        # Thời tiết nơi xa: không hứa "5 giờ tới" vì nơi đó có thể không có trạm đo.
        tomorrow = va.parse_rules("ngày mai Đà Lạt có mưa không", now=now)["reply"]
        self.assertNotIn("hiện tại và 5 giờ tới", tomorrow)
        self.assertIn("trạm đo", tomorrow)
        source = Path(va.__file__).read_text(encoding="utf-8")
        self.assertNotIn("Đang tìm đường tránh mưa", source)
        self.assertNotIn("dự báo được mưa", source)

    def test_clock_with_part_of_day_after_gio(self):
        """A1: "sáng/trưa/chiều/tối" sau "giờ" phải được hiểu, không bị bỏ qua."""
        def at(hour, minute=0):
            return datetime(2026, 12, 7, hour, minute, tzinfo=va.VIETNAM_TZ)

        too_far = [  # quá 5 giờ tới: hỏi lại giờ đi, vẫn nhớ nơi đến
            (at(14), "tìm đường đến chợ Lớn lúc 7 giờ sáng"),   # 07:00 mai, không phải 19:00
            (at(9), "tìm đường đến chợ Lớn lúc 10 giờ tối"),    # 22:00, không phải 10:00
            (at(3), "tìm đường đến chợ Lớn lúc 4 giờ chiều"),   # 16:00, không phải 04:00
        ]
        for now, text in too_far:
            r = va.parse_rules(text, now=now)
            self.assertEqual((r["action"], r["awaiting"], r["destination"]), (A, "departure", "chợ Lớn"), text)
        in_range = [
            (at(5), "tìm đường đến chợ Lớn lúc 7h sáng", 120),
            (at(13, 10), "tìm đường đến chợ Lớn lúc 3 giờ rưỡi chiều", 140),
            (at(17), "tìm đường đến chợ Lớn lúc 7 giờ kém 15 tối", 105),
            (at(5), "tim duong den cho Lon luc 7 gio sang", 120),
            (at(5), "find a route to Ben Thanh market at 7 am", 120),
        ]
        for now, text, minutes in in_range:
            r = va.parse_rules(text, now=now)
            self.assertEqual((r["action"], r["depart_minutes"]), (R, minutes), text)

    def test_route_tomorrow_without_hour_asks_departure(self):
        """A2: "ngày mai"/"sáng mai" không kèm giờ: chỉ dự báo 5 giờ tới nên hỏi giờ đi, giữ nơi đến."""
        for text in ("tìm đường đến chợ Lớn ngày mai", "tìm đường đến chợ Lớn sáng mai",
                     "tim duong den cho Lon ngay mai", "find a route to Ben Thanh market tomorrow"):
            r = va.parse_rules(text, now=NOON)
            self.assertEqual((r["action"], r["awaiting"]), (A, "departure"), text)
            self.assertIn(r["destination"], ("chợ Lớn", "cho Lon", "Ben Thanh market"), text)
            self.assertRegex(r["reply"], r"5 giờ|5 hours", text)

    def test_found_in_user_flow_test(self):
        """Các câu sai khi thử luồng người dùng ngày 07/12 (docs_archive/BAO_CAO_KIEM_THU_LUONG.md)."""
        routes = {
            "dẫn mình đến bệnh viện Chợ Rẫy": "bệnh viện Chợ Rẫy",
            "đưa tôi về Thủ Dầu Một": "Thủ Dầu Một",
            "how do I get to Landmark 81": "Landmark 81",
            "đổi điểm đến chợ Lớn": "chợ Lớn",
        }
        for text, destination in routes.items():
            r = va.parse_rules(text, now=NOON)
            self.assertEqual((r["action"], r["destination"]), (R, destination), text)
        nav = {"nav": {"active": True, "destination": "chợ Bến Thành", "remaining_km": 3.2, "remaining_min": 9}}
        r = va.parse_rules("đổi sang đến chợ Lớn", nav, now=NOON)
        self.assertEqual((r["action"], r["destination"]), (R, "chợ Lớn"))
        route = {"route": {"destination": "chợ Bến Thành", "distance_km": 5.1, "duration_min": 14}}
        self.assertIn("5,1 km", va.parse_rules("tuyến này dài bao nhiêu", route, now=NOON)["reply"])
        r = va.parse_rules("is it hot in Da Nang", now=NOON)
        self.assertEqual((r["action"], r["place"]), (W, "Da Nang"))
        stations = {"stations": [
            {"id": "A1", "online": True, "heat_index": 44.0, "distance_km": 3.0},
            {"id": "B2", "online": True, "heat_index": 35.0, "distance_km": 0.8},
            {"id": "C3", "online": False, "heat_index": 20.0},
        ]}
        self.assertIn("A1", va.parse_rules("trạm nào đang nóng nhất", stations)["reply"])
        coolest = va.parse_rules("trạm nào mát nhất", stations)
        self.assertEqual(coolest["action"], A)
        self.assertIn("B2", coolest["reply"])  # trạm mất kết nối không tính
        now_hi = va.parse_rules("chỉ số nóng bức hiện tại", stations)
        self.assertEqual(now_hi["action"], A)
        self.assertIn("B2", now_hi["reply"])  # trạm gần nhất
        self.assertIn("800 mét", now_hi["reply"])
        for text in ("phát nhạc Sơn Tùng", "nghe nhạc"):
            self.assertIn("chỉ điều khiển", va.parse_rules(text)["reply"], text)
        self.assertIn("only control", va.parse_rules("play some music")["reply"])

    def test_asks_where_the_user_is_when_gps_fails(self):
        ctx = {"awaiting": "origin", "trip": {"destination": "chợ Bến Thành", "depart_minutes": 60}}
        for text, origin in (("Thủ Dầu Một", "Thủ Dầu Một"), ("mình đang ở chợ Thủ Dầu Một", "chợ Thủ Dầu Một"),
                             ("ở Dĩ An", "Dĩ An")):
            r = va.parse_rules(text, ctx, now=NOON)
            self.assertEqual((r["action"], r["origin"], r["destination"], r["depart_minutes"]),
                             (R, origin, "chợ Bến Thành", 60), text)
        again = va.parse_rules("ở đây", ctx, now=NOON)
        self.assertEqual((again["action"], again["awaiting"], again["destination"]), (A, "origin", "chợ Bến Thành"))
        self.assertEqual(va.parse_rules("thôi", ctx, now=NOON)["awaiting"], "")
        english = va.parse_rules("I'm at Landmark 81", {"awaiting": "origin", "trip": {"destination": "Ben Thanh"}})
        self.assertEqual((english["action"], english["origin"]), (R, "Landmark 81"))
        self.assertIn("origin", va.OUTPUT_SCHEMA["properties"]["awaiting"]["enum"])
        # Không có chuyến đi kèm theo thì không coi là đang chờ nơi đi.
        self.assertEqual(va.parse_rules("Thủ Dầu Một", {"awaiting": "origin"})["origin"], "")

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


# Bộ test không bao giờ gọi mô hình thật, kể cả khi backend/.env đã có GEMINI_API_KEY.
_no_real_ai = None


def setUpModule():
    global _no_real_ai
    import os as _os
    from unittest.mock import patch as _patch
    _no_real_ai = _patch.dict(_os.environ, {"GEMINI_API_KEY": ""})
    _no_real_ai.start()


def tearDownModule():
    _no_real_ai.stop()


if __name__ == "__main__":
    unittest.main()
