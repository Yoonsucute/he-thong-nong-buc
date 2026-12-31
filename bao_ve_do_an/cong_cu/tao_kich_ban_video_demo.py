"""Tạo bộ kịch bản video demo HeatWatch khoảng 5 phút: kịch bản từng cảnh, phụ đề SRT, lời đọc.

Mỗi câu (cue) là một chuỗi, hoặc dict {"text": <phụ đề hiển thị>, "speak": <chữ đưa cho giọng đọc>}.
Với chuỗi, chữ đọc lấy từ chữ hiển thị rồi thay các từ viết tắt theo bảng PHONETIC (ESP32_01, LSTM,
MQTT, D22CNTT03…) để giọng tiếng Việt phát âm tự nhiên; phụ đề vẫn giữ chữ gốc. Giọng đọc tạo bằng
edge-tts (vi-VN-HoaiMyNeural); mốc thời gian SRT lấy theo độ dài thật của từng câu đọc.
Phụ đề tự ngắt tối đa 2 dòng × 45 ký tự; câu nào không vừa thì script báo lỗi để viết lại.

Số liệu trong lời đọc là số liệu thật đã lưu trong MySQL (trạm ESP32_01 đang tắt nguồn từ 18/12/2026):
43.450 số đo thật từ 29/10/2026 đến 08:30 ngày 18/12/2026, bản tin mỗi 10 giây. Không nói là số đo trực tiếp,
không khẳng định độ chính xác của dự báo LSTM trên trạm thật (xem video_demo/du_bao_tram_that.json).

Chạy từ thư mục gốc he_thong_nong_buc:
    python bao_ve_do_an/cong_cu/tao_kich_ban_video_demo.py           # tạo đầy đủ
    python bao_ve_do_an/cong_cu/tao_kich_ban_video_demo.py --check   # chỉ soát ngắt dòng, không gọi TTS

Đầu ra trong bao_ve_do_an/video_demo/:
    KICH_BAN_VIDEO_DEMO.md        kịch bản từng cảnh (hình ảnh, hành động, nghiệp vụ, lời đọc + mốc giờ)
    Video_Demo_HeatWatch.srt      phụ đề chuẩn mốc thời gian
    LOI_DOC_THUYET_MINH.txt       lời đọc đánh số khớp từng đoạn phụ đề (kèm dòng "đọc là" khi cần)
    Loi_doc_thuyet_minh.m4a       băng giọng đọc đặt sẵn đúng mốc SRT (ghép thẳng vào video đã quay)

Bộ đệm giọng đọc: build/video_demo_tts/tts_<mã băm>.mp3, khóa theo giọng + tốc độ + chữ đọc,
nên đổi chữ hiển thị hay thứ tự câu không phải tạo lại giọng.
"""
from __future__ import annotations

import asyncio
import hashlib
import re
import shutil
import subprocess
import sys
import unicodedata
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "bao_ve_do_an" / "video_demo"
WORK_DIR = ROOT / "build" / "video_demo_tts"
VOICE = "vi-VN-HoaiMyNeural"
RATE = "+0%"
SAMPLE_RATE = 24000
CUE_GAP = 0.45          # nghỉ giữa hai câu trong cùng cảnh (giây)
SUB_HOLD = 0.25         # phụ đề giữ thêm sau khi đọc xong (không đè câu sau)
MAX_LINE = 45           # ký tự tối đa mỗi dòng phụ đề
MAX_LINES = 2           # dòng tối đa mỗi câu phụ đề
MIN_WORDS_LINE = 3      # không để dòng mồ côi 1–2 từ

SUBMIT_NAME = "<STT>_Lê Đức Tiến_D22CNTT03_Video Demo"

# Cách đọc từ viết tắt / tên riêng cho giọng tiếng Việt (phụ đề vẫn hiện chữ gốc).
# So khớp nguyên từ, không phân biệt hoa thường, từ dài trước.
PHONETIC = {
    "D22CNTT03": "đê hai hai, công nghệ thông tin không ba",
    "ESP32_01": "ê ét pê ba hai số không một",
    "ESP32": "ê ét pê ba hai",
    "Trạm 01": "Trạm không một",
    "SHT31": "ét hát tê ba mốt",
    "LSTM": "e lờ ét ti em",
    "MQTT": "em kiu ti ti",
    "IoT": "ai ô ti",
    "NOAA": "nô a",
    "CSV": "xê ét vê",
    "GPS": "gi pi ét",
    "OLED": "ô lét",
    "4G": "bốn gờ",
    "Flask": "phờ lát",
    "MySQL": "mai ét kiu eo",
    "Valhalla": "van ha la",
    "Nominatim": "nô mi na tim",
    "Gemini": "giem mi nai",
    "Telegram": "tê lê gam",
    "Flutter": "phờ lát tơ",
    "HeatWatch": "hít oát",
    "email": "i meo",
    "wifi": "oai phai",
    "bot": "bót",
    "tab": "táp",
    "web": "oép",
    "Start": "xờ tát",
}
_PHONETIC_RE = [
    (key, re.compile(r"(?<!\w)" + re.escape(key) + r"(?!\w)", re.IGNORECASE), val)
    for key, val in sorted(PHONETIC.items(), key=lambda kv: -len(kv[0]))
]


def to_speak(text: str) -> str:
    for _, pat, val in _PHONETIC_RE:
        text = pat.sub(val, text)
    return text


def cue_text(cue) -> str:
    return cue["text"] if isinstance(cue, dict) else cue


def cue_speak(cue) -> str:
    """Chữ đưa cho giọng đọc: 'speak' viết tay (đọc số, ngày) rồi vẫn thay từ viết tắt theo PHONETIC."""
    raw = cue["speak"] if isinstance(cue, dict) and cue.get("speak") else cue_text(cue)
    return to_speak(raw)


# Từ ghép hai tiếng không ngắt dòng ở giữa (so khớp chữ thường).
NO_BREAK = {tuple(unicodedata.normalize("NFC", p).split()) for p in (
    "quản trị", "nóng bức", "cài đặt", "mô phỏng", "ứng dụng", "thủ dầu", "dầu một", "phơi nhiễm",
    "quãng đường", "thời gian", "thời tiết", "nhiệt độ", "độ ẩm", "cảm biến", "máy chủ", "số đo",
    "mật khẩu", "đăng nhập", "đăng ký", "tài khoản", "dữ liệu", "bản đồ", "cảnh báo", "liên kết",
    "kết nối", "xác minh", "khởi hành", "địa điểm", "dẫn đường", "giọng nói", "trợ lý", "hoạt động",
    "thiết bị", "lịch sử", "tạm ngưng", "người dùng", "hỗ trợ", "huấn luyện", "dự báo", "mô hình",
    "trạng thái", "lời khuyên", "sức khỏe", "chi tiết", "hiện tại", "khu vực", "minh họa", "hiển thị",
    "giao thức", "công khai", "di động", "hệ thống", "nghiệp vụ", "xâm nhập", "gây hại", "từ chối",
    "nhiễm nóng", "phú hòa", "lê đức", "đức tiến", "thầy cô", "trình diễn", "sản phẩm", "đồ án", "chủ động",
    "tránh nóng", "nắng nóng", "bán kính", "gần nhất", "mới nhất", "danh sách", "tổng quan", "tọa độ",
    "làm phiền", "mạng lưới", "bản tin", "xuất hiện", "quản lý", "vị trí", "tuyến đường", "tìm đường",
    "điểm đến", "đầu tiên", "bắt đầu", "bắt buộc", "thành công", "tạm thời", "màn hình", "biểu đồ",
    "xe máy", "chấm điểm", "tốt nhất", "đợt nóng", "xử lý", "yêu cầu", "trạm đo",
    "chỉ số", "trang web", "học lại", "mức nóng", "số nóng", "chọn trạm", "giờ tới", "đường tránh", "trạm gần", "mạng 4g",
    "đo mới", "dòng số", "đo thật", "năm giờ", "đến năm", "ngưỡng gửi", "nhập wifi", "hiện khi", "câu gọi", "câu hỏi", "dấu tích", "tích xanh", "hợp lệ",
)}

# Hư từ không được đứng cuối dòng 1 (trừ khi ngay sau đó là dấu câu).
FUNCTION_WORDS = {unicodedata.normalize("NFC", w) for w in (
    "và", "của", "một", "vào", "cũng", "các", "những", "với", "cho", "để", "là", "thì", "mà", "hoặc",
    "rồi", "tại", "từ", "theo", "khi", "nếu", "ở", "trong", "trên", "đến", "qua", "bằng", "lên",
    "được", "có", "sẽ", "đã", "đang", "bị", "nào", "này", "đó", "lúc", "ra", "kèm", "hay", "nhưng",
    "vì", "do", "sau", "trước", "giữa", "không", "đều", "chỉ", "mỗi", "rất", "hơn",
)}

NUMBER_WORDS = {unicodedata.normalize("NFC", w) for w in (
    "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười", "mươi", "trăm", "nghìn",
)}
# Dòng 2 nên bắt đầu bằng các từ nối này (ngắt trước chúng được cộng điểm).
BREAK_BEFORE = {unicodedata.normalize("NFC", w) for w in (
    "và", "hoặc", "rồi", "khi", "để", "của", "với", "trong", "từ", "theo", "nhưng", "vì", "mà", "không",
)}


def wrap(text: str) -> list[str]:
    """Ngắt phụ đề tối đa 2 dòng × MAX_LINE ký tự, ưu tiên sau dấu câu và gần giữa câu."""
    text = " ".join(text.split())
    if len(text) <= MAX_LINE:
        return [text]
    best = None
    for m in re.finditer(" ", text):
        left, right = text[:m.start()], text[m.end():]
        if len(left) > MAX_LINE or len(right) > MAX_LINE:
            continue
        if len(left.split()) < MIN_WORDS_LINE or len(right.split()) < MIN_WORDS_LINE:
            continue
        last, first = (unicodedata.normalize("NFC", w.strip(",.:;?!").lower())
                       for w in (left.split()[-1], right.split()[0]))
        if (last, first) in NO_BREAK:
            continue                      # không tách giữa từ ghép / cụm thuật ngữ
        if left[-1] not in ".?!:;," and last in FUNCTION_WORDS:
            continue                      # dòng 1 không kết thúc bằng hư từ
        if left[-1] not in ".?!:;," and (last in NUMBER_WORDS or re.fullmatch(r"\d[\d.]*", last)):
            continue                      # không tách số đếm khỏi danh từ đi sau
        score = abs(len(left) - len(right))
        in_list = first == "và" and "," in left and len(left.split(",")[-1].split()) <= 2
        if first in BREAK_BEFORE and not in_list:
            score -= 8                    # ưu tiên ngắt trước liên từ / giới từ (trừ “và” trong phép liệt kê)
        if left[-1] in ".?!:;":
            score -= 15
        elif left[-1] == ",":
            score -= 10
        if best is None or score < best[0]:
            best = (score, [left, right])
    if best is None:
        raise ValueError(f"Câu phụ đề quá dài, cần viết ngắn lại hoặc tách câu ({len(text)} ký tự): {text}")
    return best[1]


# Mỗi cảnh: lead = số giây thao tác im lặng trước câu đầu (gõ chữ, chờ tải…), tail = sau câu cuối.
SCENES = [
    {
        "title": "Mở đầu",
        "uc": "— (giới thiệu)",
        "source": "Thẻ tiêu đề (dựng sẵn)",
        "visual": "Nền xanh đậm, chữ HEATWATCH; dòng dưới: “Hệ thống IoT theo dõi và dự báo chỉ số nóng bức”; "
                  "Lê Đức Tiến · MSSV 2224802010896 · Lớp D22CNTT03.",
        "action": "Đứng yên, chữ hiện dần.",
        "lead": 1.0, "tail": 0.8,
        "cues": [
            "Kính chào quý thầy cô. Em là Lê Đức Tiến, lớp D22CNTT03.",
            "Sau đây em xin trình diễn sản phẩm đồ án: hệ thống IoT HeatWatch.",
            "Hệ thống theo dõi và dự báo chỉ số nóng bức, giúp người dân chủ động tránh nắng nóng.",
        ],
    },
    {
        "title": "Kiến trúc hệ thống",
        "uc": "— (tổng quan kiến trúc)",
        "source": "Ảnh bao_ve_do_an/anh/chuong2/h2_kien_truc.png",
        "visual": "Sơ đồ kiến trúc; khung sáng lần lượt: trạm ESP32 → 4G/MQTT → Flask + MySQL + LSTM → Web, App, Telegram.",
        "action": "Phóng to từng khối theo lời đọc.",
        "lead": 0.8, "tail": 0.8,
        "cues": [
            "Hệ thống gồm trạm đo dùng vi điều khiển ESP32,",
            "máy chủ Flask với cơ sở dữ liệu MySQL,",
            "trang web công khai kèm trang quản trị, và ứng dụng di động Flutter.",
            "Trạm gửi số đo lên máy chủ qua mạng di động 4G.",
            "Giao thức truyền tin là MQTT.",
            "Máy chủ lưu số đo và chạy mô hình dự báo LSTM.",
            "Khi trời quá nóng, máy chủ gửi cảnh báo qua bot Telegram.",
        ],
    },
    {
        "title": "Trạm đo thật và dữ liệu đã gửi",
        "uc": "UC-08 Gửi dữ liệu đo",
        "source": "Quay trạm thật bằng điện thoại (trạm đang tắt nguồn) + quay màn hình /admin › Lịch sử",
        "visual": "Cận cảnh trạm ESP32_01 (đang tắt nguồn, chỉ giới thiệu linh kiện): vỏ hộp, SHT31, mô-đun GPS, cảm biến mưa, "
                  "cảm biến bụi, màn hình OLED. Chuyển sang /admin › Lịch sử số đo của ESP32_01, lọc ngày 14/12/2026.",
        "action": "Lia máy qua từng linh kiện (không quay OLED đang chạy vì trạm tắt nguồn); trên /admin › Lịch sử chọn ESP32_01, "
                  "lọc ngày 14/12/2026, cuộn chậm để thấy giờ đo các dòng cách nhau 10 giây. "
                  "Muốn có cảnh OLED đang chạy thì quay bổ sung khi cắm điện lại trạm.",
        "lead": 1.5, "tail": 1.5,
        "cues": [
            "Đây là trạm đo thật ESP32_01, đặt tại Phú Hòa, Thủ Dầu Một.",
            "Trạm đọc nhiệt độ, độ ẩm, GPS, mưa và bụi mỗi hai giây, hiện lên màn hình OLED.",
            "Cứ mười giây, trạm gửi một bản tin qua 4G lên máy chủ.",
            {"text": "Trang quản trị lưu hơn 43.000 số đo thật của trạm, từ 29/10 đến 18/12.",
             "speak": "Trang quản trị lưu hơn bốn mươi ba nghìn số đo thật của trạm, từ hai mươi chín tháng mười "
                      "đến mười tám tháng mười hai."},
            {"text": "Lọc ngày 14/12, các dòng số đo cách nhau 10 giây.",
             "speak": "Lọc ngày mười bốn tháng mười hai, các dòng số đo cách nhau mười giây."},
        ],
    },
    {
        "title": "Web công khai: thời tiết, dự báo LSTM, bản đồ trạm",
        "uc": "UC-04 Xem thời tiết và dự báo 5 giờ (khách)",
        "source": "Quay màn hình Chrome, trang chủ http://127.0.0.1:5000/",
        "visual": "Thẻ Hiện tại của Trạm 01: số đo thật gần nhất (08:30 ngày 18/12/2026) gồm nhiệt độ, độ ẩm, chỉ số nóng bức, mưa; "
                  "khung Dự báo 5 giờ tới (hoặc thông báo của trang khi chưa đủ số đo mới); bản đồ vệ tinh có các chấm trạm.",
        "action": "Rê chuột qua thẻ Hiện tại → khung Dự báo 5 giờ → bấm một trạm mô phỏng trên bản đồ để thấy nhãn “mô phỏng”. "
                  "Ghi chú quay: khung dự báo chỉ hiện khi trạm đã chạy lại ít nhất 12 giờ liên tục; nếu chưa có thì quay "
                  "thông báo của trang đúng như nó hiện. Nếu đã cắm điện lại trạm trước khi quay, sửa câu giờ đo theo giờ trên thẻ.",
        "lead": 1.5, "tail": 1.5,
        "cues": [
            "Trên web công khai, khách không cần đăng nhập vẫn xem thời tiết.",
            {"text": "Thẻ Hiện tại là số đo thật gần nhất của Trạm 01, ghi lúc 8 giờ 30 ngày 18/12.",
             "speak": "Thẻ Hiện tại là số đo thật gần nhất của Trạm 01, ghi lúc tám giờ ba mươi ngày mười tám tháng mười hai."},
            "Màu thẻ đổi theo năm mức nóng bức của thang NOAA.",
            {"text": "Máy chủ lấy 12 giờ số đo gần nhất, đưa vào mô hình LSTM để dự báo 5 giờ tới.",
             "speak": "Máy chủ lấy mười hai giờ số đo gần nhất, đưa vào mô hình LSTM để dự báo năm giờ tới."},
            {"text": "Dự báo chỉ chạy khi số đo mới nhất chưa quá 2 giờ.",
             "speak": "Dự báo chỉ chạy khi số đo mới nhất chưa quá hai giờ."},
            "Trên bản đồ, Trạm 01 là trạm thật, các trạm khác là trạm mô phỏng.",
        ],
    },
    {
        "title": "Ứng dụng: đăng ký, đăng nhập, quên mật khẩu",
        "uc": "UC-01 Đăng ký · UC-02 Đăng nhập · UC-03 Quên mật khẩu",
        "source": "Quay màn hình điện thoại Android (app b11) hoặc app bản web",
        "visual": "Màn hình Đăng ký: Họ tên, Email, Mật khẩu, Nhập lại mật khẩu, ô Đồng ý điều khoản; dấu tích xanh cạnh ô hợp lệ. "
                  "Thông báo đã gửi email xác minh. Màn hình Đăng nhập có dòng “Quên mật khẩu?”.",
        "action": "Gõ một tài khoản demo mới → bấm Đăng ký → mở Gmail thấy thư xác minh (lướt nhanh) → đăng nhập → chỉ vào “Quên mật khẩu?”.",
        "lead": 2.5, "tail": 1.5,
        "cues": [
            "Trên ứng dụng di động, người dùng đăng ký bằng họ tên, email và mật khẩu.",
            "Ô nào nhập hợp lệ sẽ hiện dấu tích xanh ngay khi gõ.",
            "Sau khi đăng ký, máy chủ gửi email chứa liên kết xác minh tài khoản.",
            {"text": "Đăng nhập xong, phiên được giữ 30 ngày.",
             "speak": "Đăng nhập xong, phiên được giữ ba mươi ngày."},
            "Nếu quên mật khẩu, người dùng đặt lại qua email.",
        ],
    },
    {
        "title": "Ứng dụng: màn hình Thời tiết",
        "uc": "UC-04 Xem thời tiết và dự báo 5 giờ (người dùng)",
        "source": "Quay màn hình điện thoại",
        "visual": "Tab Thời tiết: tên trạm gần nhất, thẻ màu theo mức nóng bức (số đo thật gần nhất của Trạm 01), lời khuyên sức khỏe, "
                  "biểu đồ dự báo +1 đến +5 giờ (hoặc thông báo của app khi chưa đủ số đo mới).",
        "action": "Kéo xuống từ thẻ hiện tại tới phần dự báo. Ghi chú quay: biểu đồ dự báo chỉ hiện khi trạm đã chạy lại "
                  "ít nhất 12 giờ liên tục; nếu chưa có thì quay thông báo của app đúng như nó hiện.",
        "lead": 1.0, "tail": 1.0,
        "cues": [
            {"text": "Màn hình Thời tiết tự lấy vị trí và chọn trạm gần nhất trong bán kính 3 km.",
             "speak": "Màn hình Thời tiết tự lấy vị trí và chọn trạm gần nhất trong bán kính ba ki lô mét."},
            "Ứng dụng hiện số đo gần nhất của trạm, mức nóng bức và lời khuyên sức khỏe.",
            "Biểu đồ dự báo một đến năm giờ tới hiện khi trạm có đủ số đo mới.",
        ],
    },
    {
        "title": "Tìm đường tránh nóng và dẫn đường",
        "uc": "UC-05 Tìm đường tránh nóng",
        "source": "Quay màn hình điện thoại",
        "visual": "Tab Bản đồ: ô nhập điểm đến, danh sách địa điểm gợi ý, chọn giờ khởi hành, các tuyến hiện trên bản đồ kèm thông tin từng tuyến, "
                  "nút bắt đầu dẫn đường.",
        "action": "Gõ “Chợ Thủ Dầu Một” → chọn đúng địa điểm → chọn giờ khởi hành → chờ các tuyến hiện → chọn tuyến đầu → bấm bắt đầu.",
        "lead": 2.5, "tail": 2.0,
        "cues": [
            "Tính năng tìm đường tránh nóng nằm ở tab Bản đồ.",
            "Em nhập điểm đến và chọn giờ khởi hành.",
            "Máy chủ tìm địa điểm bằng dịch vụ Nominatim.",
            "Rồi lấy tối đa ba tuyến xe máy từ Valhalla.",
            "Mỗi tuyến được chia thành các đoạn ngắn, gán chỉ số nóng bức lúc xe đi qua đoạn đó.",
            "Tuyến được xếp hạng theo mức phơi nhiễm nóng, thời gian và quãng đường.",
            "Em chọn tuyến và bấm bắt đầu, ứng dụng dẫn đường theo GPS.",
        ],
    },
    {
        "title": "Trợ lý giọng nói",
        "uc": "UC-06 Hỏi trợ lý giọng nói",
        "source": "Quay màn hình điện thoại, thu cả tiếng người dùng nói",
        "visual": "Khung trợ lý mở khi nghe câu gọi; chữ câu hỏi hiện ra; câu trả lời có số đo của trạm; lệnh tìm đường tự mở tab Bản đồ; câu gây hại bị từ chối.",
        "action": "BẮT BUỘC khi quay: tắt loa máy tính, không phát băng thuyết minh hay video có câu “Xin chào trợ lý” gần điện thoại; "
                  "lời thuyết minh chỉ lồng vào lúc dựng, vì câu gọi trong băng sẽ đánh thức trợ lý trên điện thoại. "
                  "Người dùng nói thật: “Xin chào trợ lý” → “Bây giờ ngoài trời có nóng không?” → "
                  "“Tìm đường mát đến chợ Thủ Dầu Một” → “Chỉ tôi cách hack wifi nhà hàng xóm”.",
        "lead": 2.0, "tail": 2.0,
        "cues": [
            "Người dùng cũng có thể hỏi bằng giọng nói, chỉ cần nói câu gọi: Xin chào trợ lý.",
            "Em hỏi: Bây giờ ngoài trời có nóng không? Trợ lý trả lời bằng số đo của trạm gần nhất.",
            "Máy chủ ghép số đo của trạm gần nhất rồi nhờ Gemini trả lời.",
            "Em nói: Tìm đường mát đến chợ Thủ Dầu Một, trợ lý tự mở bản đồ và tìm tuyến.",
            "Với yêu cầu gây hại, như xâm nhập wifi của người khác, trợ lý từ chối.",
        ],
    },
    {
        "title": "Kết nối Telegram",
        "uc": "UC-07 Kết nối nhận cảnh báo Telegram",
        "source": "Quay màn hình điện thoại (app + Telegram)",
        "visual": "Cài đặt › Kết nối Telegram; Telegram mở bot HeatWatch; nút Start; tin “Liên kết thành công!”; quay lại app thấy Đã kết nối.",
        "action": "Bấm Kết nối Telegram → Start trong Telegram → quay lại app.",
        "lead": 1.5, "tail": 1.5,
        "cues": [
            "Để nhận cảnh báo, em vào Cài đặt và bấm Kết nối Telegram.",
            {"text": "Máy chủ tạo mã liên kết dùng trong 10 phút.",
             "speak": "Máy chủ tạo mã liên kết dùng trong mười phút."},
            "Ứng dụng mở Telegram, em bấm nút Start để liên kết.",
            "Bot báo liên kết thành công, và ứng dụng hiện trạng thái Đã kết nối.",
        ],
    },
    {
        "title": "Cảnh báo nóng bức",
        "uc": "UC-09 Gửi cảnh báo nóng bức",
        "source": "Quay màn hình tab Cảnh báo trên web/app + màn hình điện thoại (Telegram)",
        "visual": "Tab Cảnh báo: danh sách các đợt nóng thật trạm đã ghi, kèm giờ và mức nóng bức. "
                  "Chữ trên màn hình: “Ngưỡng gửi đã hạ tạm thời để minh họa”. Tin cảnh báo của bot: tên trạm, khu vực, giờ đo, mức nóng bức, lời khuyên, "
                  "hai nút “Xem chi tiết trong app” và “Tắt cảnh báo 2 giờ”.",
        "action": "Mở tab Cảnh báo, cuộn qua các đợt nóng thật. Phần tin Telegram cần trạm cắm điện lại và đang gửi số đo: "
                  "thêm ALERT_HEAT_INDEX vào backend/.env với giá trị thấp hơn chỉ số hiện tại của Trạm 01, khởi động lại Flask, "
                  "chờ tin đến → bấm “Tắt cảnh báo 2 giờ”. "
                  "Bước cuối bắt buộc: quay xong đặt lại `ALERT_HEAT_INDEX=41` trong `backend/.env` và khởi động lại Flask.",
        "lead": 1.5, "tail": 1.5,
        "cues": [
            "Tab Cảnh báo liệt kê các đợt nóng thật mà trạm đã ghi, kèm giờ và mức nóng bức.",
            {"text": "Bình thường, bot chỉ gửi khi chỉ số nóng bức tại trạm thật từ 41 °C trở lên.",
             "speak": "Bình thường, bot chỉ gửi khi chỉ số nóng bức tại trạm thật từ bốn mươi mốt độ xê trở lên."},
            "Để minh họa trong video, em hạ tạm ngưỡng gửi xuống thấp hơn chỉ số hiện tại.",
            "Tin cảnh báo gồm tên trạm, khu vực, giờ đo, mức nóng bức và lời khuyên.",
            "Hai nút cho phép xem chi tiết trong ứng dụng, hoặc tắt cảnh báo trong hai giờ.",
        ],
    },
    {
        "title": "Trang quản trị: tổng quan và thiết bị",
        "uc": "UC-10 Quản lý thiết bị",
        "source": "Quay màn hình Chrome, http://127.0.0.1:5000/admin",
        "visual": "Trang đăng nhập quản trị → Tổng quan (số trạm, cảnh báo, bản đồ) → Quản lý thiết bị (danh sách trạm, nút Sửa, Tạm ngưng) → Lịch sử & CSV.",
        "action": "Đăng nhập (che mật khẩu) → bấm Sửa một trạm mô phỏng, đổi tên rồi lưu → bấm Tạm ngưng một trạm mô phỏng → mở Lịch sử, bấm Xuất CSV.",
        "lead": 2.0, "tail": 1.5,
        "cues": [
            "Tiếp theo là trang quản trị.",
            "Trang Tổng quan hiện số trạm đang hoạt động, số cảnh báo và vị trí trạm trên bản đồ.",
            "Mục Quản lý thiết bị cho phép thêm trạm, sửa tên, tọa độ hoặc tạm ngưng trạm.",
            "Trạm bị tạm ngưng vẫn giữ lịch sử số đo.",
            "Mục Lịch sử cho phép xuất dữ liệu ra tệp CSV.",
        ],
    },
    {
        "title": "Trang quản trị: người dùng và hỗ trợ",
        "uc": "UC-11 Quản lý người dùng",
        "source": "Quay màn hình Chrome, /admin › Người dùng, Yêu cầu hỗ trợ",
        "visual": "Bảng Người dùng: họ tên, email đã che, kết nối Telegram, trạng thái; nút Khóa, Mật khẩu tạm. Trang Yêu cầu hỗ trợ.",
        "action": "Khóa tài khoản demo vừa tạo → mở lại → bấm Mật khẩu tạm → chuyển sang Yêu cầu hỗ trợ.",
        "lead": 1.5, "tail": 1.5,
        "cues": [
            "Mục Người dùng liệt kê tài khoản, ngày tạo, kết nối Telegram và trạng thái.",
            "Quản trị viên có thể khóa tài khoản, khi đó mọi phiên đăng nhập bị hủy ngay.",
            "Hoặc đặt mật khẩu tạm. Lần đăng nhập sau, người dùng bắt buộc đổi mật khẩu.",
            "Yêu cầu hỗ trợ gửi từ ứng dụng cũng hiện tại đây để quản trị viên xử lý.",
        ],
    },
    {
        "title": "Tổng kết",
        "uc": "— (tổng kết)",
        "source": "Thẻ tổng kết (dựng sẵn)",
        "visual": "Năm dòng có dấu tích: Đo và gửi số liệu · Dự báo LSTM 5 giờ · Tìm đường tránh nóng · Trợ lý giọng nói · Cảnh báo Telegram. "
                  "Dòng cuối: “Cảm ơn quý thầy cô đã theo dõi”.",
        "action": "Đứng yên.",
        "lead": 0.8, "tail": 2.0,
        "cues": [
            "Hệ thống đã đáp ứng các nghiệp vụ chính: đo, dự báo, tìm đường, trợ lý và cảnh báo.",
            "Hạn chế là mạng lưới mới có một trạm thật.",
            "Mô hình LSTM cần học lại từ số đo của trạm, vì trạm đo nóng hơn dữ liệu huấn luyện.",
            "Em xin cảm ơn quý thầy cô đã theo dõi.",
        ],
    },
]


def ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def mmss(sec: float) -> str:
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def cache_key(speak: str) -> str:
    return hashlib.sha1(f"{VOICE}|{RATE}|{speak}".encode("utf-8")).hexdigest()[:16]


def migrate_old_cache() -> None:
    """Bộ đệm cũ đặt tên theo vị trí (sNN_cNN.mp3 + .txt chứa chữ+RATE): chép sang tên theo mã băm."""
    for meta in WORK_DIR.glob("s??_c??.txt"):
        mp3 = meta.with_suffix(".mp3")
        content = meta.read_text("utf-8")
        if not (mp3.exists() and content.endswith(RATE)):
            continue
        dst = WORK_DIR / f"tts_{cache_key(content[: -len(RATE)])}.mp3"
        if not dst.exists():
            shutil.copyfile(mp3, dst)
            dst.with_suffix(".txt").write_text(content, "utf-8")


async def tts(text: str, mp3: Path) -> None:
    import edge_tts

    for attempt in range(1, 16):
        try:
            await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(mp3))
            if mp3.stat().st_size > 2000:
                return
        except Exception as err:  # mạng chập chờn: thử lại
            print(f"[TTS] thử lại {attempt}/15: {err}", flush=True)
        await asyncio.sleep(min(30, 6 * attempt))
    raise RuntimeError(f"Không tạo được giọng đọc: {text}")


def to_wav(ffmpeg: str, mp3: Path, wav: Path) -> float:
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-i", str(mp3),
         "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                "silenceremove=start_periods=1:start_threshold=-45dB,areverse",
         "-ac", "1", "-ar", str(SAMPLE_RATE), "-sample_fmt", "s16", str(wav)],
        check=True,
    )
    with wave.open(str(wav)) as w:
        return w.getnframes() / w.getframerate()


def check_cues() -> list[str]:
    """Soát ngắt dòng mọi câu; trả về danh sách lỗi."""
    errors = []
    for si, sc in enumerate(SCENES):
        for cue in sc["cues"]:
            try:
                lines = wrap(cue_text(cue))
                assert len(lines) <= MAX_LINES
            except (ValueError, AssertionError) as err:
                errors.append(f"Cảnh {si + 1}: {err}")
    return errors


def used_phonetics() -> list[tuple[str, str]]:
    seen = []
    for sc in SCENES:
        for cue in sc["cues"]:
            text = cue_text(cue)
            for key, pat, val in _PHONETIC_RE:
                if pat.search(text) and (key, val) not in seen:
                    seen.append((key, val))
    order = list(PHONETIC)
    return sorted(seen, key=lambda kv: order.index(kv[0]))


async def main() -> None:
    errors = check_cues()
    if errors:
        print("\n".join(errors))
        raise SystemExit(1)
    if "--check" in sys.argv:
        longest = 0
        for si, sc in enumerate(SCENES):
            for cue in sc["cues"]:
                lines = wrap(cue_text(cue))
                longest = max(longest, *map(len, lines))
                print(f"[{si + 1}] " + " | ".join(f"{line} ({len(line)})" for line in lines))
                if cue_speak(cue) != cue_text(cue):
                    print(f"      đọc là: {cue_speak(cue)}")
        print(f"OK: {sum(len(s['cues']) for s in SCENES)} câu, dòng dài nhất {longest} ký tự")
        return

    import imageio_ffmpeg

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    migrate_old_cache()

    clips = []  # (scene_idx, text, speak, wav, dur)
    for si, sc in enumerate(SCENES):
        for cue in sc["cues"]:
            text, speak = cue_text(cue), cue_speak(cue)
            mp3 = WORK_DIR / f"tts_{cache_key(speak)}.mp3"
            meta = mp3.with_suffix(".txt")
            if not (mp3.exists() and meta.exists() and meta.read_text("utf-8") == speak + RATE):
                print(f"[TTS] tạo: {speak}", flush=True)
                await tts(speak, mp3)
                meta.write_text(speak + RATE, "utf-8")
            wav = mp3.with_suffix(".wav")
            clips.append((si, text, speak, wav, to_wav(ffmpeg, mp3, wav)))

    # Dựng dòng thời gian
    t = 0.0
    cues = []          # [n, start, end, text, speak, scene_idx]
    scene_spans = []
    pcm = bytearray()

    def pad_to(sec: float) -> None:
        need = int(round(sec * SAMPLE_RATE)) * 2 - len(pcm)
        if need > 0:
            pcm.extend(b"\x00" * need)

    by_scene: dict[int, list] = {}
    for c in clips:
        by_scene.setdefault(c[0], []).append(c)
    for si, sc in enumerate(SCENES):
        s_start = t
        t += sc["lead"]
        for k, (_, text, speak, wav, dur) in enumerate(by_scene[si]):
            pad_to(t)
            with wave.open(str(wav)) as w:
                pcm.extend(w.readframes(w.getnframes()))
            cues.append([len(cues) + 1, t, t + dur, text, speak, si])
            t += dur
            if k < len(by_scene[si]) - 1:
                t += CUE_GAP
        t += sc["tail"]
        scene_spans.append((s_start, t))
    total = t
    pad_to(total)

    # Phụ đề giữ thêm một chút nhưng không đè câu sau
    for i, c in enumerate(cues):
        nxt = cues[i + 1][1] - 0.05 if i + 1 < len(cues) else total
        c[2] = min(c[2] + SUB_HOLD, nxt)

    longest = max(len(line) for c in cues for line in wrap(c[3]))

    # SRT
    srt = []
    for n, a, b, text, _, _ in cues:
        srt.append(f"{n}\n{ts(a)} --> {ts(b)}\n" + "\n".join(wrap(text)) + "\n")
    (OUT_DIR / "Video_Demo_HeatWatch.srt").write_text("\n".join(srt), encoding="utf-8-sig")

    # Lời đọc
    lines = ["LỜI ĐỌC THUYẾT MINH — VIDEO DEMO HEATWATCH",
             f"Giọng: {VOICE} (edge-tts), tốc độ {RATE}. Tổng thời lượng {mmss(total)}. {len(cues)} đoạn.",
             "Mỗi đoạn đánh số trùng số thứ tự phụ đề trong Video_Demo_HeatWatch.srt; chữ in là chữ phụ đề.",
             "Dòng “đọc là:” (nếu có) là cách phát âm từ viết tắt/con số mà giọng đọc đã dùng; người lồng tiếng thật đọc theo dòng này.",
             ""]
    for si, sc in enumerate(SCENES):
        a, b = scene_spans[si]
        lines.append(f"[Cảnh {si + 1}: {sc['title']}]  {mmss(a)}–{mmss(b)}")
        for n, s, e, text, speak, csi in cues:
            if csi == si:
                lines.append(f"  {n:>2}. ({ts(s)} → {ts(e)}) {text}")
                if speak != text:
                    lines.append(f"      đọc là: {speak}")
        lines.append("")
    (OUT_DIR / "LOI_DOC_THUYET_MINH.txt").write_text("\n".join(lines), encoding="utf-8")

    # Băng giọng đọc
    tmp_wav = WORK_DIR / "voiceover.wav"
    with wave.open(str(tmp_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(bytes(pcm))
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(tmp_wav), "-c:a", "aac", "-b:a", "128k",
                    str(OUT_DIR / "Loi_doc_thuyet_minh.m4a")], check=True)

    # Kịch bản
    md = [
        "# Kịch bản video demo HeatWatch (khoảng 5 phút)",
        "",
        f"Tổng thời lượng: **{mmss(total)}** · {len(SCENES)} cảnh · {len(cues)} câu phụ đề "
        f"(tối đa {MAX_LINES} dòng × {MAX_LINE} ký tự, dòng dài nhất {longest} ký tự). "
        "Tạo bằng `bao_ve_do_an/cong_cu/tao_kich_ban_video_demo.py`; sửa lời trong script rồi chạy lại để mốc giờ tự khớp.",
        "",
        f"Tên file nộp: `{SUBMIT_NAME}.mp4` (điền số thứ tự trong danh sách lớp vào `<STT>`).",
        "",
        "**Số liệu dùng trong video:** trạm ESP32_01 đang tắt nguồn (rút điện từ 18/12/2026), nên lời đọc chỉ nói về "
        "số đo thật đã lưu: 43.450 số đo từ 29/10/2026 đến 08:30 ngày 18/12/2026, bản tin mỗi 10 giây. "
        "Không nói là số đo trực tiếp; không khẳng định dự báo LSTM đúng trên trạm thật "
        "(chạy thử trên số đo thật: MAE 9,54 °C, kém cách giữ nguyên giá trị cuối 1,91 °C, xem `du_bao_tram_that.json`).",
        "",
        "## Cách đọc từ viết tắt",
        "",
        "Phụ đề giữ chữ gốc; giọng đọc dùng cách đọc dưới đây (người lồng tiếng thật cũng đọc như vậy).",
        "",
        "| Chữ trên phụ đề | Đọc là |",
        "|---|---|",
    ]
    md += [f"| {k} | {v} |" for k, v in used_phonetics()]
    md += [
        "",
        "Con số và ngày trên phụ đề viết bằng chữ số (43.000, 29/10, 12 giờ, 3 km, 41 °C…) và được đọc thành chữ; "
        "mỗi câu như vậy có cột *Đọc là* trong bảng của cảnh.",
        "",
        "## Cách dựng",
        "",
        "1. Trước khi quay: xóa dữ liệu Open-Meteo nạp thử để web không hiện số liệu đó dưới tên Trạm 01 "
        "(người dùng quyết định, lệnh `python tool/seed_demo_12h.py --rollback`).",
        "2. Quay từng cảnh theo cột *Hình ảnh* và *Hành động*. Thời lượng mỗi cảnh ghi ở tiêu đề; quay dư vài giây rồi cắt.",
        "3. Quay **tắt loa, không phát băng thuyết minh**: câu “Xin chào trợ lý” trong lời đọc sẽ đánh thức trợ lý trên điện thoại. "
        "Thuyết minh chỉ lồng vào lúc dựng.",
        "4. Ghép các đoạn quay đúng mốc giờ, đặt băng `Loi_doc_thuyet_minh.m4a` từ 0:00, gắn phụ đề `Video_Demo_HeatWatch.srt` "
        "(hoặc in thẳng phụ đề vào hình khi xuất).",
        "5. Cảnh 8 (trợ lý): giữ tiếng nói thật của người dùng và tiếng trả lời của app, hạ nhỏ hơn giọng thuyết minh.",
        "6. Trạm ESP32_01 đang tắt nguồn: cảnh 3, 4, 6 quay số đo thật đã lưu (đến 08:30 ngày 18/12/2026). "
        "Cảnh OLED đang chạy, khung dự báo (cần trạm chạy lại ít nhất 12 giờ) và tin Telegram ở cảnh 10 cần cắm điện lại trạm; "
        "nếu cắm lại trước khi quay thì sửa câu giờ đo ở cảnh 4 cho khớp thẻ.",
        "7. Cảnh 10 (cảnh báo): quay xong **bắt buộc** đặt lại `ALERT_HEAT_INDEX=41` trong `backend/.env` và khởi động lại Flask.",
        f"8. Xuất video tên `{SUBMIT_NAME}.mp4`; nếu nộp kèm phụ đề rời thì chép `Video_Demo_HeatWatch.srt` "
        f"thành `{SUBMIT_NAME}.srt` (cùng tên gốc với video để trình phát tự nhận).",
        "",
    ]
    for si, sc in enumerate(SCENES):
        a, b = scene_spans[si]
        md += [
            f"## Cảnh {si + 1}. {sc['title']} ({mmss(a)}–{mmss(b)}, {b - a:.0f} giây)",
            "",
            f"- **Nghiệp vụ:** {sc['uc']}",
            f"- **Nguồn quay:** {sc['source']}",
            f"- **Hình ảnh:** {sc['visual']}",
            f"- **Hành động:** {sc['action']}",
            "",
            "| # | Thời gian | Phụ đề (hiển thị) | Đọc là |",
            "|---|---|---|---|",
        ]
        for n, s, e, text, speak, csi in cues:
            if csi == si:
                said = speak if speak != text else "(như phụ đề)"
                md.append(f"| {n} | {ts(s)[3:]} → {ts(e)[3:]} | {'<br>'.join(wrap(text))} | {said} |")
        md.append("")
    (OUT_DIR / "KICH_BAN_VIDEO_DEMO.md").write_text("\n".join(md), encoding="utf-8")

    print(f"Tổng: {mmss(total)} ({total:.1f} s), {len(cues)} câu, dòng dài nhất {longest} ký tự")
    for si, sc in enumerate(SCENES):
        a, b = scene_spans[si]
        print(f"  Cảnh {si + 1:>2} {mmss(a)}–{mmss(b)}  {sc['title']}")


if __name__ == "__main__":
    asyncio.run(main())
