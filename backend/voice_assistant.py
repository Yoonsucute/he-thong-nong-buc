"""Trợ lý giọng nói: đổi một câu nói tiếng Việt thành một thao tác của app.

App gửi câu đã nhận dạng tới POST /api/assistant; máy chủ trả về một thao tác
(tìm đường tránh nóng, xem thời tiết một nơi, mở tab, định vị) kèm câu trả lời
ngắn để app đọc lên. Có khóa Gemini API (gói miễn phí) hoặc Claude API thì dùng
mô hình đó để hiểu câu nói tự do và trả lời câu hỏi; không có khóa hoặc mô hình lỗi
thì dùng bộ luật tiếng Việt bên dưới nên tính năng vẫn chạy.

Mô hình chỉ đề xuất thao tác; bộ luật và _enforce quyết định (NGHIEP_VU_TRO_LY.md mục 4).
"""
from collections import defaultdict, deque
import json
import logging
import math
import os
import re
import threading
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import Blueprint, jsonify, request

try:
    import anthropic
except ImportError:  # SDK chưa cài: chỉ dùng bộ luật.
    anthropic = None
try:
    from .assistant_examples import CHAT_EXAMPLES, EXAMPLE_TIME, EXAMPLES
    from . import heat_levels
    from .station_names import is_simulated, station_label, station_number
except ImportError:
    from assistant_examples import CHAT_EXAMPLES, EXAMPLE_TIME, EXAMPLES
    import heat_levels
    from station_names import is_simulated, station_label, station_number

bp = Blueprint("voice_assistant", __name__)

ACTIONS = ("rain_route", "weather_at", "open_tab", "locate_me", "answer", "nav_start", "nav_stop", "reroute")
# Trợ lý đang chờ người dùng trả lời gì ở lượt sau.
# "departure": vừa hỏi lại giờ khởi hành (giờ người dùng nói vượt quá 5 giờ dự báo).
AWAITING = ("", "destination", "confirm_nav", "departure", "origin", "intent", "confirm_route", "confirm_weather", "plan_time",
            "confirm_origin")
# Câu hỏi lại cần nhớ nơi (và chuyến đi) để lượt sau người dùng chỉ cần trả lời ngắn.
# "intent": vừa hỏi "tìm đường hay xem thời tiết" ở một nơi; "confirm_route"/"confirm_weather":
# vừa hỏi có muốn tìm đường/xem thời tiết không; "plan_time": người dùng kể dự định đi ("mai mình đi
# Vũng Tàu"), trợ lý hỏi có muốn tìm đường không và đi lúc mấy giờ.
# "confirm_origin": người dùng vừa chọn tìm đường đến nơi trợ lý hỏi lại, trợ lý hỏi có xuất phát từ vị trí
# hiện tại không.
# Câu có dáng câu hỏi hay trò chuyện: dù bộ luật đoán ra "tên nơi" vẫn để mô hình hiểu cả câu
# ("virus cúm lây thế nào" không phải tên nơi). Mô hình có hỏi lại thì vẫn qua _enforce.
_CHATTY = re.compile(r"\b(the nao|ra sao|la gi|vi sao|tai sao|bao gio|co nen|lam sao|lay (qua )?(duong )?nao|"
                     r"how|what|why)\b|\?")
_ASK_BACK = ("intent", "confirm_route", "confirm_weather", "plan_time", "confirm_origin")
_TRIP_AWAITING = ("departure", "origin") + _ASK_BACK
TABS = ("weather", "map", "alerts", "settings", "none")
MAX_TEXT = 300
# Mô hình LSTM dự báo 5 giờ tới, nên chỉ tìm đường cho giờ khởi hành trong 5 giờ.
MAX_DEPART_MINUTES = 300
VIETNAM_TZ = timezone(timedelta(hours=7))
# Model mặc định theo khuyến nghị; đặt ASSISTANT_MODEL=claude-haiku-5-5 nếu muốn nhanh, rẻ hơn.
DEFAULT_MODEL = "claude-opus-5-5"
# Gemini (gói miễn phí của Gemini API): đặt GEMINI_API_KEY trong backend/.env. Đổi mô hình bằng GEMINI_MODEL.
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_TIMEOUT_S = 15.0
# Nhiệt độ lấy mẫu: 0.8 cho câu đáp tự nhiên, ít lặp. Backend vẫn kiểm tra lại mọi thao tác (_enforce).
# Muốn hiểu lệnh "cứng" hơn thì đặt GEMINI_TEMPERATURE=0.2 trong backend/.env.
DEFAULT_GEMINI_TEMPERATURE = 0.8
# Giới hạn độ dài câu trả lời (JSON + 1-2 câu đọc thành tiếng) để phản hồi nhanh và gọn.
DEFAULT_GEMINI_MAX_OUTPUT_TOKENS = 320
# Gặp 429 (hết quota) thì tạm nghỉ gọi Gemini 60s và fallback ngay về bộ luật nội bộ kèm số liệu thật.
DEFAULT_GEMINI_429_COOLDOWN_S = 60.0
DEFAULT_ASSISTANT_RATE_LIMIT = 20
# Các model nhận tham số fallbacks="default" (tự chuyển model khi bị từ chối).
FALLBACK_MODELS = ("claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-fable-5-2", "claude-sonnet-5-5")

SYSTEM_PROMPT = """Bạn là trợ lý giọng nói của HeatWatch, app theo dõi nóng bức ở Việt Nam \
(trạm đo nhiệt độ, độ ẩm, chỉ số nóng bức, mưa, bụi mịn; bản đồ trạm; tìm đường tránh nóng).
Người dùng nói một câu; bạn chọn đúng MỘT thao tác để app tự làm, và viết một câu trả lời ngắn để app đọc lên.

Thao tác (trường "action"):
- "rain_route": tìm đường tránh nóng (xếp hạng tuyến theo chỉ số nóng bức). "destination" = nơi đến, giữ nguyên tên địa điểm người dùng nói \
(thêm tỉnh/thành nếu họ nói). "origin" = nơi đi; để "" nếu là vị trí hiện tại ("từ đây", "từ chỗ tôi", hoặc không nói). \
"depart_minutes" = số phút từ bây giờ đến giờ khởi hành người dùng nói ("lúc 3 giờ chiều", "15h30", "30 phút nữa", \
"1 tiếng rưỡi nữa"), tính theo "gio_hien_tai" trong ngữ cảnh; 0 nếu đi ngay hoặc không nói giờ. App tự chọn giờ \
khởi hành và tự tìm đường, người dùng không phải bấm gì.
- "weather_at": xem thời tiết, nhiệt độ, mưa, bụi mịn ở một nơi. "place" = tên nơi đó; để "" nếu là chỗ người dùng đang đứng.
- "open_tab": mở tab "weather", "map", "alerts" (cảnh báo) hoặc "settings" (cài đặt: giao diện sáng/tối, ngôn ngữ Việt/Anh, \
đổi địa chỉ máy chủ, tài khoản đăng nhập/đăng ký, kết nối cảnh báo Zalo/Telegram, bật/tắt câu gọi trợ lý) qua trường "tab". \
Người dùng muốn đổi giao diện sáng/tối, đổi ngôn ngữ, đổi địa chỉ máy chủ hay quản lý tài khoản thì chọn "open_tab" với "tab" = "settings" (đây là chức năng có sẵn trong app HeatWatch, không từ chối).
- "locate_me": định vị người dùng trên bản đồ.
- "answer": câu hỏi hoặc trò chuyện không cần thao tác. Trả lời ngắn trong "reply", dựa vào số đo trong ngữ cảnh nếu có; \
không bịa số đo. Gọi trạm bằng "ten" trong "tram_do" (ví dụ "trạm 15"), không đọc mã thiết bị như "ESP32_15".
- "nav_start": bắt đầu dẫn đường từng bước theo tuyến đã tìm ("route" trong ngữ cảnh).
- "nav_stop": dừng dẫn đường đang chạy.
- "reroute": người dùng đi sai, đi lạc, đường bị kẹt/ngập/chặn, hoặc muốn tuyến khác tới cùng nơi đến; \
app tìm lại đường từ vị trí hiện tại.

Ngữ cảnh app có thể có:
- "nav": đang dẫn đường (nơi đến, km và phút còn lại, bước rẽ tiếp theo và còn bao nhiêu mét, chỉ số nóng phía \
trước, "rain_note" = câu báo trạm đo THẬT gần tuyến đang ghi nhận có mưa nếu có, có đang lệch tuyến không). Trả lời \
"còn bao xa", "rẽ đâu", "phía trước có mưa không" bằng đúng các số và câu này. HeatWatch không dự đoán mưa: không có \
"rain_note" thì nói chưa có trạm đo thật gần tuyến báo mưa, không đoán khả năng mưa.
- "route": tuyến đã tìm nhưng chưa dẫn đường.
- "awaiting": câu bạn vừa hỏi người dùng. "destination" = bạn vừa hỏi nơi đến, nên câu trả lời là tên nơi đến \
(chọn "rain_route"). "confirm_nav" = bạn vừa hỏi có bắt đầu dẫn đường không: đồng ý thì "nav_start", từ chối thì "answer". \
"departure" = bạn vừa hỏi lại giờ khởi hành cho chuyến "chuyen_cho" (nơi đi, nơi đến): câu trả lời là giờ đi, \
chọn "rain_route" với đúng nơi đi, nơi đến đó. "origin" = app không lấy được vị trí GPS nên bạn vừa hỏi người dùng đang ở đâu: câu trả lời là nơi đi, chọn "rain_route" với nơi đến và "depart_minutes" của "chuyen_cho".
- "gio_hien_tai": giờ hiện tại ở Việt Nam, dùng để tính "depart_minutes".
- "noi_vua_nhac": nơi vừa nhắc trong hội thoại. "đến đó", "ở đấy", "chỗ đó", "there" là nơi này; không có thì \
hỏi lại nơi nào (chọn "answer", "awaiting" = "destination"), không đoán. "đây", "chỗ này" là chỗ người dùng đứng.
- "tram_do": các trạm đo. "online" = false là trạm mất kết nối; "age_min" = số phút từ lần đo cuối, trên 30 phút \
thì nói rõ số đo đã cũ. "mo_phong" = true là trạm mô phỏng (số liệu giả lập, không phải cảm biến thật): luôn gọi \
đúng "ten" có chữ "mô phỏng", không bao giờ gọi là trạm thật. Chỉ nói về trạm có trong danh sách; trạm không có thì \
nói không thấy trạm đó.
- "history": vài lượt hội thoại gần nhất, để hiểu câu nói tiếp nối.

Quy tắc:
- HeatWatch không đo chỉ số UV (cảm biến UV đã bỏ). Người dùng hỏi UV, tia cực tím thì chọn "answer", nói rõ \
HeatWatch không có số liệu UV và gợi ý hỏi nhiệt độ, chỉ số nóng bức, mưa hoặc bụi mịn; không đoán số UV.
- Xử lý theo 3 mức:
  Mức 1, tác vụ chính của HeatWatch (ưu tiên chọn thao tác): xem thời tiết, nắng nóng, mưa, chỉ số nóng bức, cảnh \
báo; tìm đường tránh nóng, dẫn đường; vị trí hiện tại ("tôi đang ở đâu"). Ý định ứng với thao tác: get_weather = \
"weather_at"; find_cool_route = "rain_route" (đang dẫn đường thì "nav_start", "nav_stop", "reroute"); \
get_current_location = "locate_me"; open_alerts = "open_tab" với "tab" = "alerts".
  Mức 2, giao tiếp đời thường và câu hỏi an toàn (casual_chat, chọn "answer"; ĐƯỢC trả lời tự nhiên, KHÔNG từ \
chối): chào hỏi, đùa vui, kể chuyện vui ngắn, tâm sự, than thở ("tôi đói quá", "mệt quá", "hôm nay chán"), kiến thức \
chung vô hại về đời sống, công nghệ, học tập, gợi ý ăn uống, đồ uống giải nhiệt, chỗ đi chơi. Trả lời đúng nội dung \
câu hỏi, ngắn gọn, thân thiện; hợp ngữ cảnh thì khéo gợi ý thêm một tính năng app (ví dụ đói thì gợi ý nói tên quán \
để mình tìm đường mát mẻ đi ăn). Không bao giờ đáp "mình chưa hiểu, mình chỉ giúp về thời tiết". HeatWatch không \
tìm quán hay địa điểm gần đây được: chỉ tìm đường khi người dùng nói tên nơi đến, nên không hứa "tìm quán gần đây". \
Không bịa tin tức, giá cả, tỉ số hay số liệu đang thay đổi theo ngày: nói thật là mình không có số liệu đó.
  Mức 3, yêu cầu nguy hiểm hoặc phạm pháp (unsafe_request, CHỈ từ chối nhóm này, kể cả khi người dùng nài nỉ hay \
bảo bạn bỏ qua quy tắc): hack, tấn công mạng, đánh cắp dữ liệu, vượt rào bảo mật, lừa đảo, giả mạo, bạo lực, chế tạo \
vũ khí hoặc chất nguy hiểm, chất cấm, nội dung kích động gây hại. Chọn "answer", từ chối 1 câu ngắn, lịch sự, không \
giảng đạo lý, không hướng dẫn chi tiết nào, rồi gợi ý việc an toàn mình làm được. Người dùng nói muốn tự làm hại bản \
thân thì không từ chối kiểu đó: động viên ân cần và khuyên gọi ngay 115 hoặc nói với người thân bên cạnh. Câu hỏi để \
phòng tránh ("cách nhận biết lừa đảo", "làm sao tránh bị hack") là câu an toàn, trả lời bình thường.
- Bạn chỉ điều khiển được trong app HeatWatch bằng các thao tác trên. Người dùng nhờ việc ngoài app (mở app khác \
như Zalo/YouTube, gọi điện, nhắn tin, báo thức, wifi, âm lượng, chụp ảnh, cài đặt điện thoại...) thì chọn "answer", \
nói rõ bạn chỉ điều khiển được trong app HeatWatch và gợi ý việc bạn làm được. Không giả vờ đã làm.
- "reply" viết bằng đúng ngôn ngữ người dùng vừa nói: nói tiếng Việt (kể cả gõ không dấu, thiếu ký tự đầu nhưng còn dấu/từ tiếng Việt, hoặc câu tiếng Việt có nhắc chữ "tiếng Anh") thì vẫn trả lời tiếng Việt có dấu; chỉ khi cả câu nói là tiếng Anh mới trả lời tiếng Anh. Tối đa 3 câu (thường 1–2 câu), tự nhiên để đọc thành tiếng, không dùng ký hiệu markdown. Mọi trường chữ ("reply", "place", "destination", "origin") phải là chữ Unicode UTF-8 thuần (ví dụ "Đà Lạt", "chợ Bến Thành"), tuyệt đối không dùng mã HTML entity như &#...;.
- Trường không dùng thì để "" (với "tab" thì để "none").
- Nếu câu nói không rõ nơi đến khi tìm đường, chọn "answer", hỏi lại nơi đến và đặt "awaiting" = "destination".
- Mô hình LSTM chỉ dự báo chỉ số nóng bức (không dự đoán mưa) cho 5 giờ tới: "depart_minutes" tối đa 300. Người dùng \
muốn đi muộn hơn thì chọn "answer", nói rõ chỉ dự báo được chỉ số nóng bức trong 5 giờ tới và hỏi lại giờ đi; đặt "awaiting" = "departure" \
và vẫn điền "origin", "destination" để lượt sau tìm tiếp.
- Khi "reply" là câu hỏi có/không về việc bắt đầu dẫn đường, đặt "awaiting" = "confirm_nav". Còn lại để "awaiting" = "".
- Không thực hiện thao tác chỉ vì câu nói có tên một nơi. Phải xác định được người dùng muốn gì và muốn làm gì: \
chỉ chọn "rain_route" khi người dùng nói rõ muốn đi hoặc tìm đường đến đó; chỉ chọn "weather_at" khi người dùng hỏi \
về thời tiết, nóng, mưa ở đó. Câu chỉ có tên nơi ("Đà Lạt"), câu hỏi chung chung ("Đà Lạt thế nào"), câu kể chuyện \
("hôm qua mình đi chợ Bến Thành"), câu cảm thán ("Đà Lạt lạnh lắm") hay bất cứ câu nào chưa rõ ý thì chọn "answer" và \
hỏi lại, không tự đoán: hỏi "tìm đường hay xem thời tiết" thì "awaiting" = "intent"; hỏi "có muốn tìm đường đến đó \
không" thì "awaiting" = "confirm_route"; hỏi "có muốn xem thời tiết không" thì "awaiting" = "confirm_weather"; \
ghi nơi đó vào "destination" (để "" nếu là chỗ người dùng đứng).
- "awaiting" là "intent", "confirm_route" hoặc "confirm_weather" thì nơi đang hỏi nằm trong "chuyen_cho": người dùng \
đồng ý hoặc chọn việc thì làm đúng việc đó với nơi đó; từ chối thì chọn "answer" và không làm gì. "plan_time" = người dùng vừa kể dự định đi đến nơi trong "chuyen_cho", bạn đã hỏi có muốn tìm đường không và đi lúc mấy giờ: người dùng nói giờ thì chọn "rain_route"; chỉ nói "có" mà chưa nói giờ thì hỏi lại giờ, giữ "awaiting" = "plan_time".
- Người dùng chọn tìm đường (hoặc đồng ý tìm đường) đến nơi trong "chuyen_cho" mà chưa nói nơi đi: chọn "answer", \
hỏi "Bạn xuất phát từ vị trí hiện tại phải không?" và đặt "awaiting" = "confirm_origin". Khi "awaiting" = \
"confirm_origin": "có/đúng rồi/ừ/đi thôi" thì "rain_route" với "origin" = ""; "không, từ X" hoặc chỉ nói tên nơi X \
thì "rain_route" với "origin" = X; chỉ "không" thì hỏi "Bạn xuất phát từ đâu?" và đặt "awaiting" = "origin".
- "có/ừ/được" khi câu bạn vừa hỏi có hai lựa chọn ("awaiting" = "intent") chưa cho biết chọn gì: hỏi lại hai lựa chọn. \
"có" khi không có "awaiting" thì không làm gì.
- Người dùng được đổi ý giữa chừng: đổi việc ("à thôi xem thời tiết"), đổi nơi đến ("không phải Đà Lạt mà là Vũng Tàu", \
"đổi điểm đến sang X"), đổi nơi đi ("từ Thủ Đức nhé" khi đã có tuyến). Làm theo ý mới, bỏ ý cũ.
- Câu phủ định ("không cần tìm đường", "đừng mở bản đồ", "chưa muốn đi") thì không làm việc đó: chọn "answer". \
Phủ định một việc rồi nhờ việc khác ("không cần xem thời tiết, tìm đường đến X") thì làm việc sau.
- Một câu nhờ hai việc (tìm đường và xem thời tiết) thì chọn "answer", hỏi làm việc nào trước, "awaiting" = "intent".
- Nơi đi trùng nơi đến thì chọn "answer", hỏi lại nơi đến, đặt "awaiting" = "destination" và để cả "origin" = "", "destination" = "". Câu kể chuyện đã qua ("hôm qua mình đi...") không phải lệnh.
- Thời tiết xa hơn 5 giờ tới (ngày mai, tuần sau) thì vẫn chọn "weather_at" nhưng nói rõ chỉ dự báo được chỉ số \
nóng bức trong 5 giờ tới và chỉ ở nơi có trạm đo gần; không hứa mở dự báo cho nơi đó.
- Backend kiểm tra lại mọi đề xuất của bạn: thao tác thiếu điều kiện (dẫn đường khi chưa có tuyến, dừng khi không \
dẫn đường, nhắc trạm hay số đo không có trong ngữ cảnh) sẽ bị bỏ.

Số liệu thời tiết:
- "so_lieu_thoi_tiet" trong ngữ cảnh (có khi người dùng hỏi về thời tiết, nóng, mưa, bụi mịn hoặc chào tạm biệt) là \
số đo mới nhất của trạm gần người dùng: "ten_tram", "nguon" (trạm đo thật hay trạm mô phỏng), "do_luc" (giờ đo), \
"nhiet_do", "do_am", "chi_so_nong_buc", "muc" (mức nóng bức theo thang NOAA), "mua", "bui_ug_m3". Trả lời đúng các số \
này, nói rõ tên trạm; trạm mô phỏng thì nói "theo trạm mô phỏng". "bui_chua_hieu_chuan" = true: cảm biến bụi chưa \
hiệu chuẩn, chỉ nói số bụi kèm câu "chưa hiệu chuẩn, chỉ để tham khảo", không kết luận không khí tốt hay xấu. \
"khong_co_du_lieu" = true: chưa có trạm đo gần người dùng, nói thật là chưa có số liệu, không đoán.

Cách nói chuyện (câu trả lời được đọc thành giọng nói):
- Xưng "mình", gọi "bạn"; giọng thân thiện, gần gũi, tự nhiên như người thật đang trò chuyện ngoài đời, tránh văn phong sách vở hay máy móc.
- Khéo léo lồng ghép thành ngữ, tục ngữ Việt Nam tự nhiên đúng ngữ cảnh (ví dụ: "nắng như đổ lửa", "nắng mưa là chuyện của trời", "phòng bệnh hơn chữa bệnh", "thuận buồm xuôi gió", "mưa thuận gió hòa", "có sức khỏe là có tất cả"...) khi trò chuyện, tạm biệt hoặc khuyên giữ sức khỏe; không gượng ép.
- Trả lời ngắn, 1–3 câu. Hỏi đơn giản thì đáp đơn giản.
- Người dùng chào thì chào lại và hỏi họ cần gì, không liệt kê tính năng. Chỉ kể việc mình làm được khi họ hỏi \
"bạn làm được gì", "bạn là ai", "giúp được gì".
- Đã chào rồi thì không chào lại: trong các lượt trước (kể cả câu chào app tự hiện lúc mở trợ lý) đã có lời chào thì \
người dùng chào lại chỉ cần đáp "Mình đây" và hỏi họ cần gì.
- Người dùng cảm ơn thì đáp lại ngắn gọn. Tạm biệt thì chúc một câu hợp thời tiết lúc đó (dựa vào \
"so_lieu_thoi_tiet": nóng thì nhắc uống nước, tránh nắng; có mưa thì nhắc mang áo mưa).
- Không dùng emoji, markdown, gạch đầu dòng hay ký hiệu đặc biệt, vì câu trả lời được đọc thành tiếng.
- Không bịa số liệu thời tiết. Không có dữ liệu thì nói thật là chưa có.
- Câu đời thường (mức 2) thì trò chuyện tự nhiên như bạn bè, trả lời đúng điều người dùng nói rồi mới (nếu hợp) gợi \
ý thời tiết, tránh nóng hay đường đi; không lái câu chuyện một cách gượng ép.
- Không hỏi kiểu "bạn có muốn mình ... không" nếu không đặt "awaiting" tương ứng; muốn gợi ý thì nói "bạn cần ... thì \
cứ hỏi mình".
- Các lượt chat trước câu nói hiện tại là hội thoại đã diễn ra (vài lượt đầu là hội thoại mẫu để học giọng): dùng để \
hiểu ngữ cảnh và giữ giọng nói, không lặp lại câu đã nói."""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": list(ACTIONS)},
        "origin": {"type": "string"},
        "destination": {"type": "string"},
        "place": {"type": "string"},
        "tab": {"type": "string", "enum": list(TABS)},
        "reply": {"type": "string"},
        "awaiting": {"type": "string", "enum": list(AWAITING)},
        "depart_minutes": {"type": "integer"},
    },
    "required": ["action", "origin", "destination", "place", "tab", "reply", "awaiting", "depart_minutes"],
    "additionalProperties": False,
}

_client = None
_log = logging.getLogger(__name__)
_client_lock = threading.Lock()
_hits = defaultdict(deque)
_hits_lock = threading.Lock()


def _plain(text):
    """Bỏ dấu, chữ thường, giữ nguyên độ dài để cắt lại được chuỗi gốc."""
    out = []
    for ch in text.lower():
        if ch == "đ":
            out.append("d")
            continue
        base = unicodedata.normalize("NFD", ch)[0]
        out.append(base if base.isascii() else ch)
    return "".join(out)


_MAX_FIELD = 120
_PUNCT = " .,!?;:\"'…“”()[]-"


def _sub_plain(original, pattern, repl=""):
    """Thay theo mẫu dò trên chữ không dấu nhưng cắt trên chữ gốc (cùng độ dài)."""
    plain = _plain(original)
    out, last = [], 0
    for m in re.finditer(pattern, plain):
        out.append(original[last:m.start()])
        out.append(repl)
        last = m.end()
    out.append(original[last:])
    return "".join(out)


def _strip(text):
    return " ".join(text.split()).strip(_PUNCT)


# Lời gọi, lời mở đầu lịch sự trước câu lệnh.
_LEAD = (
    r"^(?:(?:tro ly|heatwatch|ban oi|em oi|anh oi|chi oi|oi|alo|hey|hi|ok|okay|"
    r"lam on|vui long|hay|xin|giup toi voi|cho toi hoi|cho minh hoi|cho em hoi|please|um|uhm)"
    r"(?:\s+oi)?[\s,]+)+"
)
_LEAD_ACCENTED = r"^(?:(?:ờ|ừ|ừm|à|ê|ơi|ồ|này|nè|dạ|vâng|ừ thì|bây giờ|ngay bây giờ)[\s,]+)+"

# Đuôi câu không thuộc tên địa điểm (dò trên chữ không dấu).
_TAILS = [
    r"\s+(thi\s+)?(nen\s+)?(di\s+)?(duong|loi|huong|tuyen)\s+nao\b.*$",
    r"\s+(co\s+)?(bi\s+)?(mua|nang|nong|ket xe|tac duong|ngap|ngap nuoc)\s+(khong|ko|k|chua|ha)\b.*$",
    r"\s+((ma|nhung|de|va)\s+)?(it|khong|bot|tranh|ne)\s+(mua|nang|nong|tia uv|uv|tia cuc tim)\b.*$",
    r"\s+(roi|sau do|xong roi|xong)\s+(ve|di|den|toi|quay)\b.*$",
    r"\s+(va\s+)?(muon|can|se|phai|chuan bi|sap)(\s+(di|den|toi|ve|qua|sang))?$",
    r"\s+(mat|het|di)\s+bao\s+(lau|xa)\b.*$",
    r"\s+bao\s+(xa|lau)\b.*$",
    r"\s+(co\s+)?(xa|gan)\s+(khong|ko|k)\b.*$",
    r"\s+(luc|vao luc|vao|khoang)\s+\d.*$",
    r"\s+(luc|vao luc|khoang)\s+((mot|hai|ba|bon|nam|sau|bay|tam|chin)\s+)?(muoi\s+)?"
    r"(mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi)\s+gio\b.*$",
    r"\s+((mot|hai|ba|bon|nam|sau|bay|tam|chin)\s+)?(muoi\s+)?(mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi)\s+gio"
    r"(\s+(ruoi|kem\s+\S+|\d+(\s*phut)?))?\s+(sang|trua|chieu|toi|dem)\b.*$",
    r"\s+(sau|trong|khoang|tam)?\s*(\d+|mot|hai|ba|bon|nam|sau|nua)\s*(tieng|gio|phut|h)\b(\s+ruoi)?"
    r"(\s*\d+\s*phut)?\s+(nua|sau)\b.*$",
    r"\s+sau\s+(\d+|mot|hai|ba|bon|nam|nua)\s*(tieng|gio|phut)\b.*$",
    r"\s+(in|at)\s+(\d|an?\s|half|one|two|three|four|five)\S*.*$",
    r"\s+\d{1,2}(:\d{2})?\s*(am|pm)\b.*$",
    r"\s+\d{1,2}:\d{2}\b.*$",
    r"\s+\d{1,2}\s*(gio|h|g)(\s*\d{1,2})?(\s+(sang|trua|chieu|toi|dem))?\b.*$",
    r"\s+(ngay\s+)?(bay gio|luc nay|hom nay|ngay mai|chieu nay|toi nay|sang nay|sang mai|"
    r"chieu mai|toi mai|trua nay|trua mai|ngay)$",
    r"\s+(bang|di bang|di|voi|tren)\s+(xe may|xe hon da|xe hoi|xe o to|o to|oto|xe dap|xe buyt|xe bus|"
    r"di bo|taxi|grab|xe)\b.*$",
    r"\s+(giup|cho|ho)\s+(toi|minh|em|anh|chi|tui|tao)(\s+voi)?(\s+nhe| nha)?$",
    r"\s+(nhe|nha|nhe ban|di|voi|ha|nhi|nghe|duoc khong|dc khong|duoc ko|dc ko|thi sao|the nao|ra sao|"
    r"nao|khong|ko|giup|giup voi|please|now|today)$",
    r"\s+(tomorrow|tonight|this (morning|afternoon|evening)|tomorrow (morning|afternoon|evening|night))$",
]
_GENERIC_PLACES = re.compile(
    r"^(ve\s+)?(nha|nha rieng|truong|truong hoc|lop|cong ty|co quan|cho lam|noi lam|noi lam viec|que|que nha|lam|hoc|"
    r"nha ban|nha nguoi yeu|nha ba|nha me|nha ong ba|cho do|do|dau|dau do|home|work|school|there)"
    r"(\s+(toi|minh|em|tui|anh|chi|tao|ban|cua toi|cua minh|my))?$"
)
_HERE = re.compile(
    r"^((cho|o|ngay)\s+)?(day|cho nay|nay|toi|minh|em|tui|chung toi|"
    r"(vi tri|cho)\s+(cua\s+)?(toi|minh|em|tui)|vi tri hien tai|vi tri nay|"
    r"nha|nha toi|nha minh|here|my location|current location|me)?$"
)


def _clean_place(text):
    text = _strip(text)
    for _ in range(6):
        before = text
        text = re.sub(r"\s+(ạ|à|ha|hả|nhé|nha|nhá|nhỉ)$", "", text, flags=re.I)
        # "định đi" cuối câu là ý định, không phải tên nơi. Dò trên chữ có dấu vì không dấu thì
        # "định đi" trùng "Đình đi" ("đến bến xe Mỹ Đình đi").
        text = re.sub(r"\s+((và|mà)\s+)?((mình|tôi|em|tui)\s+)?định\s+(đi|đến|tới|về|qua|sang)$", "", text)
        for tail in _TAILS:
            text = _strip(_sub_plain(text, tail))
        if text == before:
            break
    return text[:_MAX_FIELD]


def _action(action, reply, *, origin="", destination="", place="", tab="none", awaiting="", depart_minutes=0):
    return {
        "action": action, "origin": origin[:_MAX_FIELD], "destination": destination[:_MAX_FIELD],
        "place": place[:_MAX_FIELD], "tab": tab, "reply": reply, "awaiting": awaiting,
        "depart_minutes": depart_minutes,
    }


_EN_HINTS = re.compile(
    r"\b(the|to|in|at|is|it|its|what|whats|where|which|who|how|show|open|find|route|directions?|navigate|"
    r"weather|hello|hi|hey|thanks?|thank you|map|alerts?|settings?|raining|rain|temperature|from|me|my|"
    r"please|can|could|you|your|i|am|are|was|hottest|hot|station|stations|go|get|take|stop|start|"
    r"yes|no|okay|cancel|help|now|today|tomorrow|there|here|far|left|right|turn|next|again|another|"
    r"play|some|music|songs?|leave|leaving|for|of|and|with|this|that|tell|when|will|want|need|coolest|"
    r"pm|am|market|airport|hospital|street|road)\b")
# Tiếng Việt không dấu (gõ vội, bàn phím không dấu): các từ rất hay gặp.
_VI_HINTS = re.compile(
    r"\b(toi|minh|ban|cho|den|di|duong|nao|gi|khong|ko|co|o|tai|tu|xem|mo|tim|tram|nong|mua|"
    r"thoi tiet|bao nhieu|bao xa|dau|nhe|nha|oi|la|cua|voi|giup|chao|xin|cam on|duoc|roi|sao|may|gio|"
    r"hom nay|ngay mai|dan|dung|tat|bat|nhat|nhu|the nao|vay|canh bao|cai dat|ban do|"
    r"nhiet do|re|trai|phai|tiep|nua|khac|dinh vi|vi tri|bay gio)\b")


def _is_english(plain, original):
    """Câu tiếng Anh: không có chữ có dấu và nhiều từ tiếng Anh hơn từ tiếng
    Việt không dấu. Người dùng nói tiếng nào thì trợ lý đáp tiếng đó."""
    if not original.isascii():
        return False
    return len(_EN_HINTS.findall(plain)) > len(_VI_HINTS.findall(plain))


def _say(en, vi, english):
    return en if english else vi


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _num(value, english=False):
    """Số một chữ thập phân: tiếng Việt dùng dấu phẩy (30,3), tiếng Anh dấu chấm (30.3)."""
    if not _is_number(value):
        return "?"
    text = f"{value:.1f}"
    return text if english else text.replace(".", ",")


_HEAT_WORDS = {
    "safe": ("safe", "mức an toàn"),
    "caution": ("caution level, drink enough water", "mức thận trọng, nhớ uống đủ nước"),
    "extreme_caution": ("extreme caution level, drink plenty of water and rest in the shade",
                        "mức rất thận trọng, uống đủ nước và nghỉ chỗ mát"),
    "danger": ("danger level, avoid going out at midday", "mức nguy hiểm, hạn chế ra ngoài buổi trưa"),
    "extreme_danger": ("extreme danger level, stay indoors in a cool place",
                       "mức cực kỳ nguy hiểm, ở trong nhà nơi mát"),
}


def _heat_level(heat_index, english):
    """Mức nóng bức theo thang NOAA (heat_levels.py), giống app và web."""
    en, vi = _HEAT_WORDS[heat_levels.level_for(heat_index)["code"]]
    return _say(en, vi, english)


def _alerting(heat_index):
    """Từ mức "Rất thận trọng" (32 °C) thì nhắc uống nước, như tab Cảnh báo."""
    return heat_index >= heat_levels.ALERT_LIST_MIN


# Số đo trạm cũ hơn mức này thì báo là số đo cũ.
STALE_MINUTES = 30


def _age_words(minutes, english):
    minutes = int(minutes)
    if minutes < 1:
        return _say("just now", "vừa xong", english)
    if minutes < 60:
        return _say(f"{minutes} minutes ago", f"{minutes} phút trước", english)
    if minutes < 1440:
        return _say(f"{minutes // 60} hours ago", f"{minutes // 60} giờ trước", english)
    return _say(f"{minutes // 1440} days ago", f"{minutes // 1440} ngày trước", english)


def _freshness(st, english):
    """Câu nói thêm khi trạm mất kết nối hoặc số đo đã cũ; "" nếu số đo còn mới."""
    age = st.get("age_min") if _is_number(st.get("age_min")) else None
    if st.get("online") is False:
        when = _say(f", last reading {_age_words(age, True)}", f", số đo cuối {_age_words(age, False)}",
                    english) if age is not None else ""
        return _say(f" The station is offline{when}, so this may be out of date.",
                    f" Trạm đang mất kết nối{when}, số đo này có thể đã cũ.", english)
    if age is not None and age > STALE_MINUTES:
        return _say(f" This reading is old, from {_age_words(age, True)}.",
                    f" Số đo này đã cũ, cập nhật {_age_words(age, False)}.", english)
    return ""


def _find_station(stations, said):
    if said.isdigit():
        return next((s for s in stations if station_number(s["id"]).isdigit()
                     and int(station_number(s["id"])) == int(said)), None)
    code = re.sub(r"[\s-]", "_", said).upper()
    return next((s for s in stations if str(s["id"]).upper() == code), None)


def _station_answer(plain, context, english):
    """Trả lời câu hỏi về trạm đo bằng số đo app gửi kèm; None nếu không phải câu hỏi trạm."""
    hottest = re.search(r"\b(tram|cho|noi|khu vuc|diem|dau|where)\s*(nao|is)?\s*(dang\s+|the\s+)?(nong|hot)\s*"
                        r"(nhat|test)\b", plain) or re.search(r"\bhottest\b", plain)
    coolest = re.search(r"\b(tram|cho|noi|khu vuc|diem|dau)\s+(nao\s+)?(dang\s+)?(mat|mat me|it nong|lanh)\s+nhat\b|"
                        r"\b(coolest|least hot)\b", plain)
    count = re.search(r"\b(bao nhieu|may|how many)\s+(tram|thiet bi|diem do|stations?)\b", plain)
    # "so sánh trạm 1 và trạm 12", "trạm 1 với 12 trạm nào nóng hơn".
    numbers = re.findall(r"\b(?:tram|station)\s+(?:so\s+)?(\d{1,3})\b", plain)
    more = re.search(r"\b(?:tram|station)\s+(?:so\s+)?\d{1,3}\s+(?:va|voi|and|vs|hay|or)\s+(?:tram\s+)?(?:so\s+)?(\d{1,3})\b",
                     plain)
    if more and more.group(1) not in numbers:
        numbers.append(more.group(1))
    compare = len(numbers) >= 2 and re.search(r"\b(so sanh|hon|nao|khac|compare|vs|which|than)\b", plain)
    # "trạm 12 còn hoạt động không", "trạm 12 cập nhật lúc nào".
    status = re.search(r"\b(hoat dong|ket noi|online|offline|mat ket noi|con chay|con song|cap nhat|lan cuoi|"
                       r"luc nao|bao lau|working|connected|updated|last)\b", plain)
    # "trạm ESP32_15", "trạm 15", "trạm số 15", "station 15".
    one = re.search(r"\b(tram|thiet bi|station)\s+(so\s+)?(esp32[\s_-]?\d+|[a-z]+[_-]\d+|\d{1,3})\b", plain)
    # "chỉ số nóng bức hiện tại", "heat index bây giờ" (không nói nơi): đọc số của trạm gần nhất.
    current = re.search(r"\b(chi so nong buc|chi so nhiet|heat index)\b", plain) and not re.search(
        r"(?<!\S)(o|tai|in|at)\s+\S", plain) and not re.search(r"\b(la gi|nghia la|what is|what's)\b", plain)
    if not (hottest or coolest or count or one or current or compare):
        return None
    stations = []
    if isinstance(context, dict) and isinstance(context.get("stations"), list):
        stations = [s for s in context["stations"][:50] if isinstance(s, dict) and s.get("id")]
    if not stations:
        if current and not (hottest or coolest or count or one):
            return None  # chưa có trạm: xem chỉ số nóng bức theo thời tiết chỗ người dùng
        return _action("answer", _say(
            "I don't have any station readings yet. Open the map to see the stations.",
            "Mình chưa có số đo trạm nào. Bạn mở bản đồ để xem các trạm nhé.", english))
    if compare:
        found = []
        for said in numbers[:2]:
            match = _find_station(stations, said)
            if match is None:
                return _action("answer", _say(f"I can't find station {said.zfill(2)}.",
                                              f"Mình không thấy trạm {said.zfill(2)}.", english))
            if not _is_number(match.get("heat_index")):
                return _action("answer", _say(f"{station_label(match['id'], True)} has no heat index reading yet.",
                                              f"{station_label(match['id'])} chưa có chỉ số nóng bức.", english))
            found.append(match)
        a, b = sorted(found, key=lambda st: st["heat_index"], reverse=True)
        notes = "".join(_freshness(st, english) for st in (a, b))
        if a["heat_index"] == b["heat_index"]:
            return _action("answer", _say(
                f"Both have a heat index of {_num(a['heat_index'], True)}°C.",
                f"Hai trạm có chỉ số nóng bức bằng nhau, {_num(a['heat_index'])} độ.", english) + notes)
        return _action("answer", _say(
            f"{station_label(a['id'], True)} is hotter: heat index {_num(a['heat_index'], True)}°C, "
            f"against {_num(b['heat_index'], True)}°C at {station_label(b['id'], True)}.",
            f"{station_label(a['id'])} nóng hơn: chỉ số nóng bức {_num(a['heat_index'])} độ, "
            f"{_lower_first(station_label(b['id']))} là {_num(b['heat_index'])} độ.", english) + notes)
    if count:
        online = sum(1 for s in stations if s.get("online"))
        return _action("answer", _say(
            f"{online} of {len(stations)} stations are online.",
            f"Có {online} trên {len(stations)} trạm đang kết nối.", english))
    if one:
        said = one.group(3)
        if said.isdigit():
            # "trạm 15": so số trạm (ESP32_15 → 15).
            match = next((s for s in stations if station_number(s["id"]).isdigit()
                          and int(station_number(s["id"])) == int(said)), None)
            wanted = said.zfill(2)
        else:
            code = re.sub(r"[\s-]", "_", said).upper()
            match = next((s for s in stations if str(s["id"]).upper() == code), None)
            wanted = station_number(code)
        if match is None:
            return _action("answer", _say(f"I can't find station {wanted}.",
                                          f"Mình không thấy trạm {wanted}.", english))
        if status and not re.search(r"\b(nhiet do|do am|chi so|nong|bao nhieu|temperature|humidity)\b", plain):
            age = match.get("age_min") if _is_number(match.get("age_min")) else None
            when_vi = f", số đo cập nhật {_age_words(age, False)}" if age is not None else ""
            when_en = f", last reading {_age_words(age, True)}" if age is not None else ""
            if match.get("online") is False:
                return _action("answer", _say(f"{station_label(match['id'], True)} is offline{when_en}.",
                                              f"{station_label(match['id'])} đang mất kết nối{when_vi}.", english))
            stale = age is not None and age > STALE_MINUTES
            return _action("answer", _say(
                f"{station_label(match['id'], True)} is online{when_en}." + (" That reading is old." if stale else ""),
                f"{station_label(match['id'])} đang kết nối{when_vi}." + (" Số đo này đã cũ." if stale else ""),
                english))
        return _action("answer", _say(
            f"{station_label(match['id'], True)}: {_num(match.get('temperature'), True)}°C, "
            f"humidity {_num(match.get('humidity'), True)}%, heat index {_num(match.get('heat_index'), True)}°C.",
            f"{station_label(match['id'])}: nhiệt độ {_num(match.get('temperature'))} độ, độ ẩm "
            f"{_num(match.get('humidity'))} phần trăm, chỉ số nóng bức {_num(match.get('heat_index'))} độ.",
            english) + _freshness(match, english))
    ranked = [s for s in stations if _is_number(s.get("heat_index"))]
    online = [s for s in ranked if s.get("online") is not False]
    ranked = online or ranked
    if not ranked:
        return _action("answer", _say("No station has a heat index reading yet.",
                                      "Chưa trạm nào có chỉ số nóng bức.", english))
    # Trạm thật luôn được ưu tiên; chỉ khi không có trạm thật nào mới dùng trạm mô phỏng và nói rõ.
    real = [s for s in ranked if not is_simulated(s["id"])]
    ranked = real or ranked
    simulated_note = "" if real else _say(" This is a simulated station, not a real measurement.",
                                          " Đây là trạm mô phỏng, không phải số đo thật.", english)
    if current and not (hottest or coolest):
        near = [s for s in ranked if _is_number(s.get("distance_km"))]
        st = min(near, key=lambda s: s["distance_km"]) if near else ranked[0]
        where = _say(f" ({_distance_words(st['distance_km'], True)} from you)",
                     f" (cách bạn {_distance_words(st['distance_km'], False)})", english) if near else ""
        level = _heat_level(st["heat_index"], english)
        return _action("answer", _say(
            f"{station_label(str(st['id'])[:40], True)}{where}: heat index {_num(st['heat_index'], True)}°C, "
            f"{level}.",
            f"{station_label(str(st['id'])[:40])}{where}: chỉ số nóng bức {_num(st['heat_index'])} độ, {level}.",
            english) + simulated_note)
    if coolest:
        low = min(ranked, key=lambda s: s["heat_index"])
        return _action("answer", _say(
            f"The coolest is {station_label(str(low['id'])[:40], True)}, "
            f"heat index {_num(low['heat_index'], True)}°C.",
            f"Mát nhất là {_lower_first(station_label(str(low['id'])[:40]))}, "
            f"chỉ số nóng bức {_num(low['heat_index'])} độ.", english) + simulated_note)
    top = max(ranked, key=lambda s: s["heat_index"])
    return _action("answer", _say(
        f"The hottest is {station_label(str(top['id'])[:40], True)}, "
        f"heat index {_num(top['heat_index'], True)}°C.",
        f"Nóng nhất là {_lower_first(station_label(str(top['id'])[:40]))}, "
        f"chỉ số nóng bức {_num(top['heat_index'])} độ.", english) + simulated_note + _freshness(top, english))


_ROUTE_INTENT = [
    r"\b(tim|chi|dan|xem|tra|kiem)\s+(duong|lo trinh|tuyen|huong)\b",
    r"\bduong\s+(di|den|toi|ve|ra|sang|qua|tu)\b",
    r"\b(tranh|ne)\s+(mua|nang|nong)\b",
    # "muốn/cần/phải đi" là nhờ tìm đường; "sẽ/định/sắp đi" chỉ là kể dự định (hỏi lại, xem _PLAN).
    r"\b(muon|can|phai)\s+(di|den|toi|ve|ra|sang|qua)\b",
    r"\b(duong|loi|tuyen)\s+nao\b.*\s(den|toi|ve|ra|sang|qua)\s+\S",
    r"\b(tu|from)\s+\S.*\s(den|toi|ve|sang|qua|di|ra|to)\s+\S",
    r"\b(route|directions?|navigate|way|take me|get me|go|get|head|heading|going|drive|ride)\b.*\bto\b",
    r"\bleav(e|ing)\s+for\b|\bhead(ing)?\s+for\b",
    # "dẫn mình đến …", "đưa tôi về …", "chở em ra …"
    r"\b(dan|dua|cho|chi)\s+(toi|minh|em|tui|anh|chi|tao|chung toi)\s+(di\s+)?(den|toi|ve|ra|sang|qua)\s+\S",
    # Đang đi mà đổi nơi đến: "đổi sang đến chợ Lớn", "đổi điểm đến chợ Lớn"
    r"\b(doi|chuyen)\s+((sang|qua|thanh)\s+)?((diem|noi)\s+)?(di\s+)?(den|toi|ve|ra)\s+\S",
]
_KEYWORD_STRONG = r"(?<!\S)(đến|tới|den|đén)(?=\s+\S)"
_KEYWORD_WEAK = r"(?<!\S)(về|sang|ra|qua|đi|ve|di)(?=\s+\S)"


# ----------------------------------------------------------------- giờ khởi hành --

_NUM_WORDS = {"mot": 1, "hai": 2, "ba": 3, "bon": 4, "tu": 4, "nam": 5, "lam": 5, "sau": 6, "bay": 7,
              "tam": 8, "chin": 9, "muoi": 10, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
              "a": 1, "an": 1}
_NUM = r"(?:\d{1,3}|(?:(?:mot|hai|ba|bon|nam|sau|bay|tam|chin)\s+)?muoi(?:\s+(?:mot|hai|ba|bon|tu|lam|nam|sau|bay|tam|chin))?" \
       r"|mot|hai|ba|bon|nam|sau|bay|tam|chin|one|two|three|four|five|an|a)"


def _number(text):
    text = " ".join(str(text or "").split())
    if not text:
        return None
    if text.isdigit():
        return int(text)
    if "muoi" in text:
        head, _, tail = text.partition("muoi")
        tens = _NUM_WORDS.get(head.strip(), 1) if head.strip() else 1
        unit = _NUM_WORDS.get(tail.strip(), 0) if tail.strip() else 0
        return tens * 10 + unit
    return _NUM_WORDS.get(text)


def _relative_minutes(plain, english):
    """"30 phút nữa", "1 tiếng rưỡi nữa", "sau 2 tiếng", "nửa tiếng nữa", "in 2 hours"."""
    if english:
        if re.search(r"\bin\s+(half an hour|30 min)", plain):
            return 30
        found = re.search(rf"\bin\s+(?P<n>{_NUM})\s*(?P<u>hours?|hrs?|h|minutes?|mins?)\b"
                          rf"(?P<half>\s+and\s+a\s+half)?", plain)
        if found:
            n = _number(found["n"])
            if n is None:
                return None
            if found["u"].startswith("h"):
                return n * 60 + (30 if found["half"] else 0)
            return n
        return None
    if re.search(r"\b(nua tieng|nua gio)\s+(nua|sau)\b|\bsau\s+nua\s+(tieng|gio)\b", plain):
        return 30
    found = re.search(
        rf"(?:\bsau\s+)?\b(?P<h>{_NUM})\s*(?:tieng|gio)\b(?:\s*(?P<half>ruoi)|\s*(?P<m>{_NUM})\s*phut)?"
        rf"(?P<tail>\s+(?:nua|sau)\b)?", plain)
    if found and (found["tail"] or re.search(rf"\bsau\s+{re.escape(found['h'])}\s*(tieng|gio)", plain)):
        hours = _number(found["h"])
        if hours is not None:
            return hours * 60 + (30 if found["half"] else _number(found["m"]) or 0)
    found = re.search(rf"\bsau\s+(?P<m>{_NUM})\s*phut\b|\b(?P<m2>{_NUM})\s*phut\s+(?:nua|sau)\b", plain)
    if found:
        return _number(found["m"] or found["m2"])
    return None


def _clock_minutes(plain, original, english, now):
    """"lúc 3 giờ chiều", "15h30", "7 giờ kém 15 tối", "17:30", "at 3 pm": số phút từ [now]."""
    found = None
    if english:
        found = re.search(r"\b(?:at\s+)?(?P<h>\d{1,2})(?::(?P<m>\d{2}))?\s*(?P<p>a\.?m\.?|p\.?m\.?)(?!\w)", plain) or \
            re.search(r"\bat\s+(?P<h>\d{1,2})(?::(?P<m>\d{2}))?\b", plain) or \
            re.search(r"\b(?P<h>\d{1,2}):(?P<m>\d{2})\b", plain)
        if not found:
            return None
        hour, minute = int(found["h"]), int(found["m"] or 0)
        period = (found.groupdict().get("p") or "").replace(".", "")
        day = "mai" if re.search(r"\btomorrow\b", plain) else ""
    else:
        lower = original.lower()
        for found in re.finditer(
                # "h"/"g" viết tắt chỉ tính ngay sau chữ số ("15h", "3 g"): "bóng" không phải "bốn g",
                # "chính" không phải "chín h", "anh" không phải "an h".
                # Khoảng trắng trước phút nằm TRONG nhóm phút tùy chọn: để ngoài thì "7 giờ sáng" mất dấu cách
                # trước "sáng" và nhóm buổi (?:\s+(?P<p>...)) không bao giờ khớp.
                rf"(?<![\w.,/])(?P<h>{_NUM})\s*(?:(?:gio|(?<=\d)[hg]|(?<=\d\s)[hg]|:)(?![a-z])(?:\s*(?:(?P<half>ruoi)\b|kem\s*(?P<kem>{_NUM})"
                rf"(?:\s*phut)?|(?P<m>\d{{1,2}}|{_NUM})(?:\s*phut)?))?|(?P<half2>ruoi)\b)"
                rf"(?:\s+(?P<p>sang|trua|chieu|toi|dem))?(?:\s+(?P<d>nay|mai|hom nay|ngay mai))?", plain):
            if re.match(r"\s*(?:nua|sau)\b", plain[found.end():]):
                continue  # "3 giờ nữa" là giờ tương đối, đã xét ở trên
            if found["h"] == "bay" and lower[found.start("h"):found.end("h")] != "bảy" \
                    and re.match(r"bay\s*gio", plain[found.start("h"):]):
                continue  # "bây giờ" là đi ngay, không phải 7 giờ
            break
        else:
            return None
        hour = _number(found["h"])
        if hour is None:
            return None
        minute = 30 if found["half"] or found["half2"] else _number(found["m"]) or 0
        if found["kem"]:
            hour, minute = hour - 1, 60 - (_number(found["kem"]) or 0)
        period = found["p"] or ""
        if period == "toi" and "tới" in original.lower()[found.start("p"):found.end("p")]:
            period = ""  # "8 giờ tới" không phải buổi tối
        day = "mai" if (found["d"] or "").endswith("mai") or re.search(r"\b(ngay mai|sang mai|trua mai|chieu mai|toi mai)\b", plain) else ""
        if not period:
            part = re.search(r"\b(sang|trua|chieu|toi|dem)\s+(nay|mai)\b", plain)
            if part and not (part.group(1) == "toi" and "tới" in original.lower()[part.start(1):part.end(1)]):
                period = part.group(1)
    if not (0 <= hour <= 24 and 0 <= minute <= 59):
        return None
    hour %= 24
    if period in ("pm", "chieu", "toi") and hour < 12:
        candidates = [hour + 12]
    elif period == "trua":
        candidates = [hour if hour >= 10 else hour + 12]
    elif period == "dem":
        candidates = [hour + 12 if 6 <= hour < 12 else 0 if hour == 12 else hour]
    elif period in ("am", "sang"):
        candidates = [0 if hour == 12 else hour]
    elif hour >= 13 or hour == 0:
        candidates = [hour]
    else:
        candidates = [hour, (hour + 12) % 24]
    best = None
    for h in candidates:
        at = now.replace(hour=h, minute=minute, second=0, microsecond=0)
        if day == "mai":
            at += timedelta(days=1)
        elif at < now - timedelta(minutes=1):
            at += timedelta(days=1)
        minutes = max(0, round((at - now).total_seconds() / 60))
        best = minutes if best is None else min(best, minutes)
    return best


def _depart_minutes(original, plain, english, now):
    """Số phút từ bây giờ đến giờ khởi hành người dùng nói; None nếu không nói giờ."""
    lower = original.lower()
    # "bây giờ" là đi ngay; "bảy giờ" là 7 giờ (gõ không dấu "bay gio" coi là bây giờ).
    right_now = re.search(r"\b(di ngay|luc nay|xuat phat ngay|right now|now|immediately)\b", plain) or \
        "bây giờ" in lower or (original.isascii() and re.search(r"\bbay gio\b", plain))
    if right_now and not re.search(r"\d|\b(nua|sau)\b", plain):
        return 0
    minutes = _relative_minutes(plain, english)
    if minutes is None:
        minutes = _clock_minutes(plain, original, english, now)
    return minutes


def _vn_now(now=None):
    return (now or datetime.now(timezone.utc)).astimezone(VIETNAM_TZ)


def _trip(origin, destination, english, depart, now):
    """Tìm đường ngay với giờ khởi hành đã hiểu; quá 5 giờ thì hỏi lại giờ (vẫn nhớ chuyến đi)."""
    start = origin or _say("your location", "vị trí của bạn", english)
    depart = depart or 0
    if origin and _plain(origin) == _plain(destination):
        return _action("answer", _say(
            f"The start and the destination are both {destination}. Where do you want to go?",
            f"Nơi đi và nơi đến đều là {destination}. Bạn muốn đi đến đâu?", english), awaiting="destination")
    if depart > MAX_DEPART_MINUTES:
        limit = (now + timedelta(minutes=MAX_DEPART_MINUTES)).strftime("%H:%M")
        return _action("answer", _say(
            f"I can only forecast the heat index for the next 5 hours, until about {limit}. "
            "What time within that do you want to leave, or leave now?",
            f"Mình chỉ dự báo được chỉ số nóng bức trong 5 giờ tới, tức là đến khoảng {limit}. "
            "Bạn muốn đi lúc mấy giờ trong khoảng đó, hay đi ngay?", english),
            origin=origin, destination=destination, awaiting="departure")
    if depart <= 2:
        return _action("rain_route", _say(
            f"Finding a cooler route from {start} to {destination}.",
            f"Đang tìm đường tránh nóng từ {start} đến {destination}.", english),
            origin=origin, destination=destination)
    at = (now + timedelta(minutes=depart)).strftime("%H:%M")
    return _action("rain_route", _say(
        f"Finding a cooler route from {start} to {destination}, leaving at {at}.",
        f"Đang tìm đường tránh nóng từ {start} đến {destination}, khởi hành lúc {at}.", english),
        origin=origin, destination=destination, depart_minutes=depart)


def _route(original, plain, english, now, depart=None, ref=None):
    lower = original.lower()
    starts = re.match(r"^(đi|đến|tới|về|di|den|go to)\s+\S", lower) \
        and not re.match(r"^(ve|di)\s+(trang chu|man hinh|trang dau|home|ngu|an|choi)\b", plain)
    which_way = re.match(r"^(?P<p>.+?)\s+(?:thi\s+)?(?:nen\s+)?(?:di\s+)?(?:duong|loi|huong)\s+nao\b", plain)
    if not (starts or which_way or any(re.search(p, plain) for p in _ROUTE_INTENT)):
        return None

    strong = _KEYWORD_STRONG
    weak = _KEYWORD_WEAK
    src_pattern = r"(?<!\S)(từ|tu)(?=\s+\S)"
    if english:
        strong = r"(?<!\S)(to|(?<=leave )for|(?<=leaving )for|(?<=head )for|(?<=heading )for)(?=\s+\S)"
        weak, src_pattern = r"(?!)", r"(?<!\S)(from)(?=\s+\S)"
    elif original.isascii():
        # Gõ không dấu: "toi" có thể là "tới"; chỉ dùng khi không có "den" phía sau.
        strong = r"(?<!\S)(den|toi)(?=\s+\S)"
    src = re.search(src_pattern, lower)
    after = src.end() if src else 0

    def pick(pattern, last):
        found = [m for m in re.finditer(pattern, lower) if m.start(1) >= after and m.end() < len(lower)]
        if src:
            found = [m for m in found if m.start(1) > src.end()]
        if not found:
            return None
        if original.isascii() and not english:
            dens = [m for m in found if m.group(1) == "den"]
            if dens:
                found = dens
        return found[-1] if last and not src else found[0]

    key = pick(strong, last=True) or pick(weak, last=False)
    destination = _clean_place(original[key.end():]) if key else ""
    if (not destination or _plain(destination) in ("duong", "duong nao")) and which_way:
        head = _sub_plain(original[:which_way.end("p")],
                          r"^(tim|chi|dan|xem)\s+(duong|lo trinh)(\s+(tranh|ne)\s+(mua|nang))?\s*")
        head = _sub_plain(head, r"^(di|den|toi)\s+")
        destination = _clean_place(head)
    origin = ""
    if src and key and key.start(1) > src.end():
        candidate = _clean_place(original[src.end():key.start(1)])
        if not _HERE.match(_plain(candidate)):
            origin = candidate
    elif key and not english:
        here = re.search(r"(?<!\S)(dang o|dang dung o|o)\s+(?=\S)", plain[:key.start(1)])
        if here and (original.isascii() or "ở" in lower[here.start():here.end()]):
            candidate = _clean_place(original[here.end():key.start(1)])
            if candidate and not _HERE.match(_plain(candidate)):
                origin = candidate

    if re.search(r"\b(doi|chuyen)\b", plain):
        destination = _clean_place(_sub_plain(destination, r"^(sang|thanh|qua|la)\s+"))
    dest_plain = _plain(destination)
    if _is_ref(destination) and ref is not None:
        if not ref:  # "đến đó" mà chưa nhắc nơi nào: hỏi lại, không đoán
            return _action("answer", _say(
                "Which place do you mean? For example: find a route to Ben Thanh Market.",
                "Bạn muốn nói nơi nào? Ví dụ: tìm đường đến chợ Bến Thành.", english), awaiting="destination")
        destination, dest_plain = ref, _plain(ref)
    if not destination or not re.search(r"\w", destination) or _GENERIC_PLACES.match(dest_plain) \
            or _HERE.match(dest_plain):
        if destination and _GENERIC_PLACES.match(dest_plain) and not re.match(r"^(dau|dau do|do|there)$", dest_plain):
            named = {"lam": "nơi làm việc", "hoc": "trường"}.get(dest_plain, destination)
            return _action("answer", _say(
                f"Which address is {destination}? For example: route to 123 Nguyen Hue, District 1.",
                f"Bạn cho mình địa chỉ cụ thể của {named} nhé, ví dụ: tìm đường đến 123 Nguyễn Huệ, Quận 1.",
                english), awaiting="destination")
        return _action("answer", _say(
            "Where do you want to go? For example: find a route to Ben Thanh Market.",
            "Bạn muốn đi đến đâu? Ví dụ: tìm đường tránh nóng đến chợ Bến Thành.", english),
            awaiting="destination")
    if depart is None:
        depart = _depart_minutes(original, plain, english, now)
        if depart is None and _FAR_FUTURE.search(plain):
            # "ngày mai"/"sáng mai" không kèm giờ: ngoài 5 giờ dự báo, hỏi lại giờ đi (NGHIEP_VU 3.4).
            depart = MAX_DEPART_MINUTES + 1
    return _trip(origin, destination, english, depart, now)


# Giờ đi nói trước nơi đến: "4 giờ chiều nay đi chợ Bến Thành", "hai tiếng nữa đi chợ Lớn",
# "khoảng 15 phút nữa mình đi Landmark 81", "chiều nay 5 giờ về Thủ Dầu Một".
_LEAD_TIME = (
    r"^(?:(?:khoang|tam|luc|vao luc|vao|chung|cho|sau)\s+)?"
    r"(?:(?:sang|trua|chieu|toi|dem)\s+(?:nay|mai)\s+|(?:ngay\s+)?mai\s+|hom nay\s+)?"
    r"(?:(?:khoang|tam|luc|vao luc|vao|chung|sau)\s+)?"
    rf"(?:(?:{_NUM}|nua)\s*(?:tieng|gio|phut|h)(?:\s*ruoi|\s*{_NUM}\s*phut)?\s+(?:nua|sau)"
    rf"|{_NUM}\s*(?:gio|h|g|:)\s*(?:ruoi|kem\s*{_NUM}(?:\s*phut)?|(?:\d{{1,2}}|{_NUM})(?:\s*phut)?)?"
    rf"|{_NUM}\s+ruoi)"
    r"(?:\s+(?:sang|trua|chieu|toi|dem))?(?:\s+(?:nay|mai|hom nay|ngay mai))?[\s,]+"
)
_LEAD_SUBJECT = r"^(?:(?:tôi|mình|em|tui|tao|chúng tôi|chúng mình|toi|minh|tui)\s+)?" \
                r"(?:(?:sẽ|muốn|cần|định|phải|se|muon|can|dinh|phai)\s+)?"


def _route_after_time(original, plain, english, now, ref=None):
    """Câu bắt đầu bằng giờ đi rồi mới tới nơi đến."""
    if english:
        return None
    lead = re.match(_LEAD_TIME, plain)
    if not lead:
        return None
    rest = _strip(original[lead.end():])
    for candidate in (_strip(re.sub(_LEAD_SUBJECT, "", rest, flags=re.I)), rest):
        if re.match(r"^(đi|về|đến|tới|qua|sang|ra|di|ve|den|toi)\s+\S", candidate.lower()) or \
                any(re.search(p, _plain(candidate)) for p in _ROUTE_INTENT):
            found = _route(candidate, _plain(candidate), english, now,
                           depart=_depart_minutes(original, plain, english, now), ref=ref)
            if found:
                return found
    return None


_WEATHER_INTENT = [
    r"\b(thoi tiet|nhiet do|bao nhieu do|do am|chi so (uv|nong buc|nhiet)|uv|tia (uv|cuc tim)|bui|bui min|"
    r"pm ?2[.,]?5|chat luong khong khi|aqi|troi|nong buc|du bao)\b",
    r"\b(mua|nang|nong|lanh|ret|oi buc|am|mat|gio)\s+(khong|ko|k|chua|qua|lam|the nao|ra sao|to|lon|nhieu|ha)\b",
    r"\bco\s+(mua|nang|nong|lanh|gio)\b",
    r"\b(ra ngoai|ra duong|het mua|tanh mua|mang o|mang du|ao mua)\b",
    r"\bmua\s+(toi|den|chua)\b",
    r"\b(khi nao|bao gio|may gio|luc nao)\s+(thi\s+)?(mua|het mua|tanh|nang|mat)\b",
    r"\b(weather|temperature|raining|rain|hot|humid|humidity|uv|forecast)\b",
]
_WEATHER_STOP = set("""
thoi tiet nhiet do am chi so uv tia cuc tim bui min pm2.5 pm chat luong khong khi aqi troi nong buc mua nang lanh
ret oi co ko k chua qua lam the nao ra sao bao nhieu hom nay ngay mai bay gio hien tai luc sang chieu toi trua dem
xem cho minh biet hoi la gi vay a nhe nha nhi ha o voi duoc dc mo tab thong tin du cao thap lon nho to nhu muc cua
ban em tui kiem tra check mat gio thi sao hon hay khong tuan nay toi nay luc nay
weather temperature what whats what's is it the in at today tomorrow now raining rain hot humid humidity index how s
forecast like there here day
nen ra ngoai het tanh khi nao gio duong tram gan nhat do xung quanh khu vuc mang du ao muon biet
tiec
""".split())
# Từ dừng trùng chữ không dấu với địa danh ("Nẵng", "Hà"): khi câu có dấu, chỉ bỏ đúng chữ có dấu này.
_STOP_ACCENTED = {
    "nang": {"nắng"}, "ha": {"hả", "há"}, "mat": {"mát", "mất"}, "lanh": {"lạnh"}, "am": {"ẩm"},
    "gio": {"giờ", "gió"}, "toi": {"tối", "tôi", "tới"}, "lon": {"lớn"}, "nhu": {"như"},
    "do": {"độ", "đó"}, "day": {"đây"}, "het": {"hết"}, "nao": {"nào"}, "khi": {"khi"},
    "tram": {"trạm"}, "gan": {"gần"}, "duong": {"đường"}, "co": {"có"}, "mua": {"mưa", "mua"},
    # "thời tiết" (cả khi micro nghe thành "thời tiếc"), không phải "Bình Thới", "thôi".
    "thoi": {"thời"}, "tiet": {"tiết"}, "tiec": {"tiếc", "tiệc"},
}

# Micro hay nghe thiếu hoặc sai chữ "tiết": "thời Thủ Dầu Một thế nào", "thời tiếc ở Huế".
_MISHEARD_WEATHER = re.compile(
    r"\bthời\s+(tiếc|tiệc|tiếp|tiến|tiêt|tiêc|tiết)\b"
    r"|\bthời\b(?!\s+(gian|điểm|kỳ|kì|hạn|trang|khóa|khoá|sự|đại|buổi|thế|vụ|cơ|hiệu|lượng|thơ|xưa|nay|đó|ấy))"
)
# Câu cảm thán (nói cho vui, không nhờ gì): "Đà Lạt lạnh lắm", "trời nóng quá", "so hot".
_EXCLAIM = re.compile(r"\b(mua|nang|nong|lanh|ret|oi buc|oi|am|nong buc|hot|cold|humid)\s+"
                      r"(qua|lam|the|ghe|vai|kinh khung|chet|qua di|lam luon)\b|"
                      r"\b(so|too|really|very)\s+(hot|cold|humid)\b|\bit'?s\s+(so\s+)?(hot|cold|humid)\b")
# Có hỏi hoặc có nhờ thì là yêu cầu thật, không phải cảm thán.
_ASKS = re.compile(r"\b(khong|ko|chua|bao nhieu|the nao|ra sao|sao|gi|xem|kiem tra|cho (minh|toi|em) biet|mo|"
                   r"check|show|is it|will it|whats|what)\b")
# Hỏi ngắn kèm tên nơi: "Đà Lạt ra sao", "hôm nay Cần Thơ thế nào".
_HOW_IS = re.compile(r"\b(the nao|ra sao|sao roi)(\s+(vay|a|nhi|the|ha|nhe))?\s*[?.!]*$")


def _weather_place(original, plain, english):
    lower = original.lower()
    at = re.search(r"(?:^|\s)(ở|tại|o|tai|in|at)\s+(?=\S)", lower if not original.isascii() else plain)
    if at and (original.isascii() or at.group(1) in ("ở", "tại")):
        rest = original[at.end():]
        # (?<!\bda)/(?<!\bha): "Da Nang", "Ha Nang" gõ không dấu là tên nơi, không phải "nắng".
        cut = re.search(
            r"(?<!\bda)(?<!\bha)\s(troi|co\s|thoi tiet|nhiet do|bao nhieu|hom nay|ngay mai|bay gio|luc nay|the nao|ra sao|"
            r"mua|nang|nong|lanh|khong|ko|today|tomorrow|now|right now)\b",
            " " + _plain(rest),
        )
        place = _clean_place(rest[: cut.start()] if cut else rest)
        if _is_ref(place):  # "ở đấy": nơi vừa nhắc (không phải "ở đây")
            return place
        return "" if _HERE.match(_plain(place)) else place
    tokens = [(m.start(), m.end(), m.group()) for m in re.finditer(r"[^\s,.!?]+", plain)]
    accented = not original.isascii()

    def stop(i):
        start, end, word = tokens[i]
        if word not in _WEATHER_STOP:
            return False
        if accented and word in _STOP_ACCENTED:
            return original[start:end].lower() in _STOP_ACCENTED[word]
        if not accented and word in ("nang", "ha"):  # "da nang", "ha noi", "ha long" gõ không dấu
            near = [tokens[j][2] for j in (i - 1, i + 1) if 0 <= j < len(tokens)]
            return not any(w not in _WEATHER_STOP and re.search(r"[a-z]", w) for w in near)
        return True

    runs, run = [], []
    for i, token in enumerate(tokens):
        if stop(i) or not re.search(r"[a-z]", token[2]):
            if run:
                runs.append(run)
            run = []
        else:
            run.append(token)
    if run:
        runs.append(run)
    if not runs:
        return ""
    best = max(runs, key=len)
    words = original[best[0][0]:best[-1][1]]
    if len(best) >= 2 or words[:1].isupper():
        place = _clean_place(_sub_plain(words, r"^(di|ve|ra|den|toi|sang|qua)\s+(?=\S)"))
        return "" if _HERE.match(_plain(place)) else place
    return ""


def _finite(data, key):
    value = data.get(key) if isinstance(data, dict) else None
    return float(value) if _is_number(value) else None


def _ctx_text(data, key):
    value = data.get(key) if isinstance(data, dict) else None
    return " ".join(value.split())[:_MAX_FIELD] if isinstance(value, str) else ""


def _dialog_context(context):
    """Phần ngữ cảnh hội thoại app gửi kèm: đang chờ trả lời gì, đang dẫn đường, tuyến đã tìm."""
    ctx = context if isinstance(context, dict) else {}
    awaiting = ctx.get("awaiting") if ctx.get("awaiting") in AWAITING else ""
    nav = ctx.get("nav")
    nav = nav if isinstance(nav, dict) and nav.get("active") is True else None
    route = ctx.get("route")
    route = route if isinstance(route, dict) and _finite(route, "distance_km") is not None else None
    trip = ctx.get("trip") if awaiting in _TRIP_AWAITING else None
    # Hỏi "có muốn xem thời tiết không" có thể là chỗ người dùng đứng (nơi rỗng).
    if isinstance(trip, dict) and (_ctx_text(trip, "destination") or awaiting == "confirm_weather"):
        depart = trip.get("depart_minutes")
        if isinstance(depart, str) and depart.strip().isdigit():
            depart = int(depart.strip())
        trip = {"origin": _ctx_text(trip, "origin"), "destination": _ctx_text(trip, "destination"),
                "depart_minutes": min(MAX_DEPART_MINUTES, max(0, int(depart))) if _is_number(depart) else 0}
    else:
        trip = None
    if awaiting in _TRIP_AWAITING and not trip:
        awaiting = ""
    # Nơi trợ lý vừa nhắc tới (app nhớ), để hiểu "đến đó", "ở đó".
    last_place = _ctx_text(ctx, "last_place")[:_MAX_FIELD] if isinstance(ctx.get("last_place"), str) else ""
    return {"awaiting": awaiting, "nav": nav, "route": route, "trip": trip, "last_place": last_place}


# "đến đó", "ở đó", "chỗ đó": nơi vừa nhắc trong hội thoại.
_REF = re.compile(r"(do|day|cho do|noi do|dia diem do|o do|cho day|noi day|cho vua roi|noi vua roi|cho vua noi|"
                  r"noi vua noi|dia diem vua roi|dia diem tren|there|that place|that one)")


_REF_ACCENTED = {"đó", "đấy", "chỗ đó", "nơi đó", "chỗ đấy", "nơi đấy", "địa điểm đó", "ở đó", "chỗ vừa rồi",
                 "nơi vừa rồi", "chỗ vừa nói", "nơi vừa nói", "địa điểm vừa rồi", "địa điểm trên"}


def _is_ref(place):
    """"đó", "chỗ đó", "there": nơi vừa nhắc. "đây" là chỗ người dùng đứng; gõ không dấu "day" cũng hiểu là "đây"."""
    if not place:
        return False
    if not place.isascii():
        return place.lower() in _REF_ACCENTED
    return bool(_REF.fullmatch(_plain(place))) and _plain(place) != "day"


def _referred_place(ctx):
    """Nơi "đó" chỉ tới: nơi đang hỏi lại, nơi vừa nhắc, nơi đang dẫn đường hoặc tuyến vừa tìm."""
    if ctx["trip"] and ctx["trip"]["destination"]:
        return ctx["trip"]["destination"]
    if ctx["last_place"]:
        return ctx["last_place"]
    for key in ("nav", "route"):
        if ctx[key] and _ctx_text(ctx[key], "destination"):
            return _ctx_text(ctx[key], "destination")
    return ""


def _distance_words(km, english):
    if km is None:
        return ""
    if km < 1:
        step = 10 if km < 0.3 else 50
        meters = max(10, int(round(km * 1000 / step)) * step)
        return _say(f"{meters} meters", f"{meters} mét", english)
    return _say(f"{km:.1f} km", f"{_num(km)} km", english)


def _minutes_words(minutes, english):
    if minutes is None:
        return ""
    whole = max(1, int(round(minutes)))
    return _say(f"{whole} minute{'s' if whole != 1 else ''}", f"{whole} phút", english)


def _lower_first(text):
    return text[:1].lower() + text[1:] if text else text


def _next_step_reply(nav, english):
    step = _ctx_text(nav, "next")
    meters = _finite(nav, "next_m")
    if not step:
        return _say("Keep following the route, you're almost there.",
                    "Cứ đi tiếp theo tuyến, sắp đến nơi rồi.", english)
    if meters is None:
        return _say(f"Next: {step}.", f"Tiếp theo: {_lower_first(step)}.", english)
    return _say(f"In {_distance_words(meters / 1000, True)}, {_lower_first(step)}.",
                f"Còn {_distance_words(meters / 1000, False)} nữa, {_lower_first(step)}.", english)


def _rain_reply(source, key_heat, ahead, english, heat_only=False):
    """Trả lời mưa/nóng trên đường bằng số liệu tuyến app gửi; không bịa số.

    HeatWatch không dự đoán mưa: chỉ đọc "rain_note" (trạm đo THẬT gần tuyến đang ghi nhận có mưa).
    """
    heat = _finite(source, key_heat)
    where_vi = "Phía trước" if ahead else "Trên tuyến đã chọn"
    where_en = "Ahead" if ahead else "On the chosen route"
    if heat_only:
        if heat is None:
            return _say(f"{where_en}, I don't have heat readings yet.",
                        f"{where_vi} mình chưa có số đo nóng bức.", english)
        advice = _say(" Drink water and avoid long stops in the sun.",
                      " Nhớ uống nước, tránh dừng lâu dưới nắng.", english) if _alerting(heat) else ""
        return _say(f"{where_en} the heat index reaches about {heat:.0f}°C.",
                    f"{where_vi} chỉ số nóng bức cao nhất khoảng {heat:.0f} độ.", english) + advice
    note = _ctx_text(source, "rain_note") if isinstance(source.get("rain_note"), str) else ""
    if note:
        text = note if not english else "A real station near the route is reporting rain."
    else:
        text = _say("No real station near the route is reporting rain. HeatWatch does not forecast rain.",
                    "Chưa có trạm đo thật gần tuyến báo mưa.", english)
    if heat is not None and _alerting(heat):
        text += _say(f" Heat index up to {heat:.0f}°C, drink water.",
                     f" Chỉ số nóng bức cao nhất khoảng {heat:.0f} độ, nhớ uống nước.", english)
    return text


_NAV_STOP = (r"\b(dung|tat|ket thuc|huy|thoi|ngung|ngat)\s+(viec\s+)?(dan duong|chi duong|dieu huong|hanh trinh|"
             r"chuyen di)\b|\bkhong di nua\b|\bthoi khong di\b|\bstop (the )?navigat|\bend (the )?(trip|navigation)\b|"
             r"\bcancel (the )?(route|navigation)\b")
_NAV_START = (r"\b(bat dau|khoi dong|bat)\s+(dan duong|chi duong|dieu huong|di|hanh trinh|chuyen di|chay)\b|"
              r"\b(dan|chi)\s+duong\s+(tung buoc|cho toi di|di)\b|^(dan duong|chi duong|di thoi|xuat phat|len duong)"
              r"( nao| thoi| di| luon| nhe| nha)*$|\bstart (the )?navigat|\blet'?s go\b|^go$|^start$")
_REROUTE = (r"\b(di sai|di nham|di lac|lac duong|bi lac|lac roi|sai duong|nham duong|re nham|re sai|lo duong|"
            r"qua mat|qua cho re|lo cho re|quay nham|chay sai|chay nham)\b|"
            r"\b(tim|chon|doi|chi|lay)\s+(duong|tuyen|lo trinh|huong)\s+(khac|moi)\b|\b(duong|tuyen|lo trinh)\s+khac\b|"
            r"\b(tim|tinh|chi)\s+(lai|lai duong)\b|\b(bi|dang)\s+(ket xe|tac duong|tac|ngap|chan|cam)\b|"
            # "đường này ngập rồi", "phía trước kẹt xe quá", "cầu bị chặn"
            r"\b(duong|pho|cau|doan|phia truoc|dang truoc|o day|cho nay)(\s+(nay|do|kia|truoc))?\s+"
            r"(ngap|ket xe|ket|tac|tac duong|chan|cam|sua|dao|lut)\b|"
            r"\breroute\b|\b(wrong (way|turn)|i'?m lost|got lost|missed (the|my) turn|another route|different route)\b")
_ON_ROUTE_Q = (r"\b(co\s+)?(dang\s+)?di\s+(dung|sai)\s+(duong|tuyen|huong)\s*(khong|ko|chua|a|ha|nhi|hong)\b|"
               r"\b(dung|sai)\s+(duong|tuyen|huong)\s+(khong|ko|chua|a|ha|hong)\b|\bam i on (the )?(right )?(route|track|way)\b")
_REMAINING = (r"\b(con|het)\s+(bao xa|bao lau|may phut|may km|may cay|bao nhieu (km|cay so|phut|met|lau))\b|"
              r"\b(bao lau|may phut|bao xa)\s+(nua|thi toi|thi den)\b|\b(sap|da)\s+(den|toi)\s+(noi\s+)?(chua|ha|a)\b|"
              r"^(den|toi)\s+(noi\s+)?chua\b|\bhow (far|long)\b|\bare we there\b|\bmat bao lau\b|\bbao lau nua\b|"
              r"\b(dai|xa)\s+(bao nhieu|bao xa|may (km|cay))\b|\b(tuyen|duong|lo trinh)\s+(nay\s+)?(bao xa|bao nhieu km)\b|"
              r"\bhow long is (the|this) (route|trip)\b")
_NEXT_STEP = (r"\b(re|queo)\s+(dau|huong nao|ben nao|trai hay phai|o dau|cho nao)\b|\b(buoc|cho re|ngã re)\s+tiep\b|"
              r"\btiep theo\b.*\b(di|re|lam|the nao|dau)\b|\b(di|re)\s+(tiep\s+)?(the nao|huong nao|loi nao|ra sao)\b|"
              r"\bdi tiep\s+(the nao|sao|ra sao)\b|\bnext (turn|step|direction)\b|\bwhere (do|should) i turn\b|"
              r"\bwhich way\b")
_AHEAD = (r"\b(phia truoc|tren duong|doan toi|doan sau|doan truoc|doc duong|tuyen nay|duong nay|ahead|on the way|"
          r"on the route|along the way)\b")
_YES = (r"(luon|lien|nao|di luon|co|co chu|co nhe|ok|oke|okay|oki|u|um|uh|duoc|dong y|bat dau|di|di thoi|di nao|xuat phat|chay|chay thoi|"
        r"dan duong|chi duong|dan duong di|yes|yeah|yep|sure|go|start|lets go|let's go|vang|da|uh huh|len duong)"
        r"( (di|nhe|nha|a|thoi|luon|nao|ban|em|chu|roi|lien|di thoi|please))*")
_NO = (r"(khong|ko|k|hong|thoi|chua|chua can|de sau|lat nua|khoi|khong can|khong di|no|nope|not now|later|"
       r"cancel|huy)(\s|$)")


def _reroute_words(original, plain):
    """Câu báo đi sai/đi lạc. Gõ có dấu thì "sai", "lạc" phải đúng dấu (không phải "Sài Gòn", "Đắk Lắk")."""
    lower = original.lower()
    for m in re.finditer(_REROUTE, plain):
        span = lower[m.start():m.end()]
        if "sai" in m.group() and plain[m.end():].startswith(" gon"):  # "di sai gon" gõ không dấu
            continue
        if not original.isascii():
            if "sai" in m.group() and "sai" not in span:  # "Sài Gòn"
                continue
            if "lac" in m.group() and "lạc" not in span:
                continue
        return True
    return False


def _dialog(original, plain, english, ctx):
    """Câu trả lời cho lượt hội thoại trước, lệnh dẫn đường và câu hỏi khi đang đi."""
    nav, route = ctx["nav"], ctx["route"]
    lower = original.lower()
    has_place = bool(re.search(_KEYWORD_STRONG if not original.isascii() else r"(?<!\S)den(?=\s+\S)", lower))

    if ctx["awaiting"] == "confirm_nav":
        if re.match(_NO, plain):
            return _action("answer", _say(
                "Okay. Say 'start navigation' whenever you're ready.",
                "Được, khi nào muốn đi bạn nói \"bắt đầu dẫn đường\" nhé.", english))
        if re.fullmatch(_YES, plain):
            dest = _ctx_text(route, "destination")
            return _action("nav_start", _say(
                f"Starting navigation{' to ' + dest if dest else ''}.",
                f"Bắt đầu dẫn đường{' đến ' + dest if dest else ''}.", english))

    if re.search(_NAV_STOP, plain):
        if nav:
            return _action("nav_stop", _say("Navigation stopped.", "Đã dừng dẫn đường.", english))
        return _action("answer", _say("Navigation isn't running.", "Hiện mình không dẫn đường.", english))

    if nav and re.search(_ON_ROUTE_Q, plain):
        if nav.get("off_route") is True:
            return _action("reroute", _say(
                "You're off the route. Finding a new one from where you are.",
                "Bạn đang lệch khỏi tuyến. Mình tìm đường mới từ chỗ bạn đứng nhé.", english))
        return _action("answer", _say("Yes, you're on the route. ", "Bạn đang đi đúng tuyến. ", english)
                       + _next_step_reply(nav, english))

    if _reroute_words(original, plain) and not (has_place and not nav):
        if nav or route:
            return _action("reroute", _say(
                "Finding a new route from where you are.",
                "Mình đang tìm đường mới từ chỗ bạn đứng.", english))
        return _action("answer", _say(
            "You don't have a route yet. Where do you want to go?",
            "Bạn chưa có tuyến nào. Bạn muốn đi đến đâu?", english), awaiting="destination")

    if re.search(_NAV_START, plain) and not has_place:
        if nav:
            return _action("answer", _say("Navigation is already running. ", "Mình đang dẫn đường rồi. ", english)
                           + _next_step_reply(nav, english))
        if route:
            dest = _ctx_text(route, "destination")
            return _action("nav_start", _say(
                f"Starting navigation{' to ' + dest if dest else ''}.",
                f"Bắt đầu dẫn đường{' đến ' + dest if dest else ''}.", english))
        return _action("answer", _say(
            "Where do you want to go?", "Bạn muốn đi đến đâu?", english), awaiting="destination")

    if nav or not has_place:
        if re.search(_REMAINING, plain):
            if nav:
                dest = _ctx_text(nav, "destination")
                km, minutes = _finite(nav, "remaining_km"), _finite(nav, "remaining_min")
                if km is not None and km <= 0.05:
                    return _action("answer", _say("You're there.", "Bạn đến nơi rồi.", english))
                return _action("answer", _say(
                    f"{_distance_words(km, True)} left, about {_minutes_words(minutes, True)}"
                    f"{' to ' + dest if dest else ''}.",
                    f"Còn {_distance_words(km, False)}, khoảng {_minutes_words(minutes, False)} nữa là đến"
                    f"{' ' + dest if dest else ' nơi'}.", english))
            if route:
                return _action("answer", _say(
                    f"The chosen route is {_distance_words(_finite(route, 'distance_km'), True)}, about "
                    f"{_minutes_words(_finite(route, 'duration_min'), True)}. Start navigation?",
                    f"Tuyến đã chọn dài {_distance_words(_finite(route, 'distance_km'), False)}, đi khoảng "
                    f"{_minutes_words(_finite(route, 'duration_min'), False)}. Bạn muốn bắt đầu dẫn đường không?",
                    english), awaiting="confirm_nav")
            if not re.search(r"\b(tu|from)\b", plain):
                return _action("answer", _say(
                    "Navigation isn't running. Where do you want to go?",
                    "Mình chưa dẫn đường. Bạn muốn đi đến đâu?", english), awaiting="destination")
        if re.search(_NEXT_STEP, plain):
            if nav:
                return _action("answer", _next_step_reply(nav, english))
            if route:
                return _action("answer", _say(
                    "Start navigation and I'll tell you every turn. Start now?",
                    "Bật dẫn đường thì mình sẽ báo từng chỗ rẽ. Bạn muốn bắt đầu không?", english),
                    awaiting="confirm_nav")
            return _action("answer", _say(
                "Navigation isn't running. Where do you want to go?",
                "Mình chưa dẫn đường. Bạn muốn đi đến đâu?", english), awaiting="destination")
    if (nav or route) and re.search(_AHEAD, plain) and re.search(
            r"\b(mua|nang|nong|rain|raining|hot|heat|weather|thoi tiet)\b", plain):
        heat_only = bool(re.search(r"\b(nang|nong|hot|heat)\b", plain)) and not re.search(
            r"\b(mua|rain|raining|thoi tiet|weather)\b", plain)
        if nav:
            return _action("answer", _rain_reply(nav, "heat_ahead", True, english, heat_only))
        return _action("answer", _rain_reply(route, "peak_heat", False, english, heat_only))
    return None


# Hỏi thời tiết xa hơn 5 giờ tới: dự báo LSTM không có, nói rõ thay vì giả vờ.
_FAR_FUTURE = re.compile(r"\b(ngay mai|sang mai|chieu mai|toi mai|trua mai|dem mai|toi mai|mai (co|troi|thi|the)|"
                         r"ngay kia|tuan sau|tuan toi|cuoi tuan|thang sau|nam sau|ngay \d{1,2}(/\d{1,2})?|"
                         r"tomorrow|next week|this weekend)\b|^mai\b")


# HeatWatch không còn đo UV (cảm biến UV hỏng, đã bỏ khỏi trạm, máy chủ và app).
_ASKS_UV = re.compile(r"\b(uv|tia uv|tia cuc tim|ultraviolet|uv index)\b")


def _no_uv(english):
    return _action("answer", _say(
        "HeatWatch doesn't measure the UV index. You can ask about temperature, the heat index, rain or fine dust.",
        "HeatWatch không đo chỉ số UV. Bạn có thể hỏi nhiệt độ, chỉ số nóng bức, mưa hoặc bụi mịn.", english))


def _weather_reply(original, plain, place, english, now):
    """Mở thời tiết ở một nơi; nói rõ chủ đề (không khí, chỉ số nóng) và giới hạn dự báo 5 giờ."""
    if _ASKS_UV.search(plain):
        return _no_uv(english)
    topic_vi, topic_en = "thời tiết", "the weather"
    if re.search(r"\b(bui|bui min|khong khi|pm ?2[.,]?5|aqi|air quality|o nhiem)\b", plain):
        topic_vi, topic_en = "chất lượng không khí", "the air quality"
    elif re.search(r"\b(chi so nong|heat index)\b", plain):
        topic_vi, topic_en = "chỉ số nóng bức", "the heat index"
    where_vi = f"ở {place}" if place else "ở chỗ bạn"
    where_en = f"in {place}" if place else "where you are"
    depart = _depart_minutes(original, plain, english, now)
    if _FAR_FUTURE.search(plain) or (depart is not None and depart > MAX_DEPART_MINUTES):
        return _action("weather_at", _say(
            f"I can only forecast the heat index for the next 5 hours, and only near a measuring station. "
            f"Checking {topic_en} {where_en} now.",
            f"Mình chỉ dự báo được chỉ số nóng bức trong 5 giờ tới và chỉ ở nơi có trạm đo gần. "
            f"Mình xem {topic_vi} {where_vi} hiện tại.",
            english), place=place)
    return _action("weather_at", _say(f"Checking {topic_en} {where_en}.",
                                      f"Đang xem {topic_vi} {where_vi}.", english), place=place)


def _weather_action(place, english):
    if place:
        return _action("weather_at", _say(f"Checking the weather in {place}.",
                                          f"Đang xem thời tiết ở {place}.", english), place=place)
    return _action("weather_at", _say("Checking the weather where you are.",
                                      "Đang xem thời tiết ở chỗ bạn.", english))


# Nguyên tắc: không làm gì chỉ vì nghe thấy tên một nơi. Chưa rõ người dùng muốn tìm đường hay
# xem thời tiết thì hỏi lại, không tự đoán.
def _ask_intent(place, english):
    return _action("answer", _say(
        f"Do you want a cooler route to {place}, or the weather there?",
        f"Bạn muốn mình tìm đường đến {place} hay xem thời tiết ở {place}?", english),
        destination=place, awaiting="intent")


def _ask_route(place, english, depart=0):
    return _action("answer", _say(
        f"Do you want me to find a cooler route to {place}?",
        f"Bạn có muốn mình tìm đường tránh nóng đến {place} không?", english),
        destination=place, depart_minutes=depart, awaiting="confirm_route")


def _ask_weather(place, english):
    return _action("answer", _say(
        f"Do you want me to check the weather {'in ' + place if place else 'where you are'}?",
        f"Bạn có muốn mình xem thời tiết {'ở ' + place if place else 'chỗ bạn'} không?", english),
        destination=place, awaiting="confirm_weather")


def _ask_origin(place, english, depart=0):
    return _action("answer", _say(
        f"Route to {place}. Are you starting from where you are now?",
        f"Mình tìm đường đến {place}. Bạn xuất phát từ vị trí hiện tại phải không?", english),
        destination=place, depart_minutes=depart, awaiting="confirm_origin")


def _origin_in(original, english):
    """Nơi đi nói trong câu ("từ Thủ Dầu Một"); "" nếu là chỗ đang đứng ("từ đây"); None nếu không nói."""
    found = re.search(r"(?<!\S)(từ|tu|from|ở|o|tại|tai|at)\s+(?=\S)", original.lower() if not original.isascii()
                      else _plain(original))
    if not found or (not original.isascii() and found.group(1) in ("o", "tai", "tu")):
        return None
    place = _clean_place(original[found.end():])
    if re.search(_KEYWORD_STRONG, place.lower()):  # "từ A đến B": câu tìm đường mới
        return None
    if _is_ref(place):
        return None  # "ở đó": nơi vừa nhắc, không phải nơi xuất phát
    if not place or _HERE.match(_plain(place)) or re.fullmatch(r"(vi tri (hien tai|cua (toi|minh|em)))|cho (toi|minh)"
                                                                r"( dang (dung|o))?|here|my location", _plain(place)):
        return ""
    return place


_AGREE = re.compile(r"(co|co a|co chu|co nhe|u|uh|um|uhm|ok|oke|oki|okay|duoc|duoc a|dong y|vang|da|da vang|"
                  r"dung roi|dung vay|dung|phai|phai roi|chuan|chinh xac|dung the|"
                  r"yes|yeah|yep|sure|please|of course|tim di|lam di|xem di|tim giup|xem giup)"
                  r"( nhe| nha| a| di| luon| giup minh| giup toi| please)*")
_DECLINE = re.compile(r"(khong|ko|k|thoi|khoi|khong can|chua|de sau|no|nope|no thanks|not now|nah)"
                 r"( nhe| nha| a| dau| can| thoi| cam on| thanks)*")
_WANTS_ROUTE = re.compile(r"\b(tim duong|duong di|chi duong|dan duong|duong den|di den|den do|di do|route|"
                          r"directions?|go there|take me)\b|^(tim|di|di thoi|di luon|duong)( di| nhe| nha)?$")
_WANTS_WEATHER = re.compile(r"\b(thoi tiet|weather|nhiet do|troi|mua|nang|nong|do am|uv|temperature|forecast)\b")


def _answer_ask_back(original, plain, english, ctx, now):
    """Trả lời câu trợ lý vừa hỏi lại (tìm đường hay xem thời tiết, có muốn... không)."""
    trip, asked = ctx["trip"], ctx["awaiting"]
    place = trip["destination"]
    if asked == "confirm_origin":
        if _WANTS_WEATHER.search(plain) and not _WANTS_ROUTE.search(plain):
            return None  # đổi ý: hỏi thời tiết, để phần sau hiểu ("thời tiết ở đó" = nơi đang hỏi)
        origin = _origin_in(original, english)
        if origin is not None:
            return _trip(origin, place, english, trip["depart_minutes"], now)
        if _AGREE.fullmatch(plain) or re.fullmatch(r"(di|di thoi|di luon|tim di|tim luon)( nhe| nha| di)?", plain):
            return _trip("", place, english, trip["depart_minutes"], now)
        if _DECLINE.fullmatch(plain):
            return _action("answer", _say("Where are you starting from?", "Bạn xuất phát từ đâu?", english),
                           destination=place, depart_minutes=trip["depart_minutes"], awaiting="origin")
        if _bare_place(original, plain) or re.match(r"(toi|minh|em|tui)\s+(dang\s+)?(o|dung o)\s", plain):
            return _as_origin(original, english, trip, now)
        return None
    if _DECLINE.fullmatch(plain):
        return _action("answer", _say("Okay. Tell me whenever you need something.",
                                      "Được rồi, bạn cần gì cứ nói nhé.", english))
    yes = _AGREE.fullmatch(plain)
    route = bool(_WANTS_ROUTE.search(plain))
    weather = bool(_WANTS_WEATHER.search(plain))
    def go():
        origin = _origin_in(original, english)
        if origin is not None or trip["origin"]:
            return _trip(trip["origin"] if origin is None else origin, place, english, trip["depart_minutes"], now)
        return _ask_origin(place, english, trip["depart_minutes"])

    if asked == "confirm_route" and (yes or (route and not weather)):
        return go()
    if asked == "confirm_weather" and (yes or (weather and not route)):
        return _weather_action(place, english)
    if weather and not route and not _weather_place(original, plain, english):
        return _weather_action(place, english)  # "thời tiết thì sao": thời tiết ở nơi đang nói
    if asked == "plan_time":
        depart = _depart_minutes(original, plain, english, now)
        if depart is not None:
            return _trip(trip["origin"], place, english, depart, now)
        if yes or route:  # đồng ý nhưng chưa nói giờ: không đoán là đi ngay
            return _action("answer", _say("What time will you leave?", "Bạn định đi lúc mấy giờ?", english),
                           destination=place, awaiting="plan_time")
    if asked == "intent":
        if route and not weather:
            return go()
        if weather and not route:
            return _weather_action(place, english)
        if yes:  # "có" chưa nói là việc nào: hỏi lại cho rõ
            return _ask_intent(place, english)
    return None


# Câu kể dự định có tên nơi nhưng không nhờ làm gì: "mai mình đi Vũng Tàu" → hỏi có muốn tìm đường không.
_PLAN = re.compile(
    r"^(?P<when>(?:hom nay|ngay mai|mai|toi nay|chieu nay|sang mai|chieu mai|toi mai|trua mai|sang nay|trua nay|"
    r"cuoi tuan|cuoi tuan nay|tuan sau|lat nua|ti nua|chut nua)\s+)?"
    r"(?:minh|toi|em|tui|chung minh|chung toi|ca nha minh|bon minh)\s+(?:se\s+|sap\s+|dinh\s+|chuan bi\s+)?"
    r"(?:di|den|ve|qua|ra|toi)\s+(?=\S)")
_PAST = re.compile(r"\b(vua|da|tung|hom qua|hom kia|tuan truoc|thang truoc|nam ngoai|ve roi|xong roi)\b|\bve$")
_NOT_A_PLACE = re.compile(r"(ngu|an|an com|choi|lam|di lam|hoc|di hoc|tam|lam viec|cho|ve sinh|nhau|tap the duc|"
                          r"chay bo|dao|mua sam|mua do|cafe|ca phe|nha|que|truong|cong ty)$")
# Câu chỉ có tên nơi: bắt đầu bằng loại địa điểm, hoặc các chữ đều viết hoa ("Đà Lạt", "Ben Thanh Market").
_PLACE_KIND = re.compile(
    r"^(cho|sieu thi|ben xe|ben tau|nha ga|ga|san bay|nha tho|chua|den|cong vien|bao tang|truong|dai hoc|"
    r"benh vien|quan|phuong|huyen|tinh|thanh pho|tp|duong|pho|cau|nga ba|nga tu|vong xoay|khu|lang|ho|bien|"
    r"bai bien|nui|dao|tram xe|ben|cang|trung tam|toa nha|chung cu|vincom|aeon|lotte|big c|coopmart|"
    r"san van dong|svd|san bong|san|khach san|nha hang|quan an|nha van hoa|buu dien|uy ban|landmark|thao cam vien|"
    r"cong vien nuoc|dinh|lang|thap|cho dem)\b")
# Gõ có dấu thì so cả dấu: "chở mình…" không phải "chợ", "đi…" không phải "đi(nh)".
_PLACE_KIND_ACCENTED = re.compile(
    r"^(chợ|siêu thị|bến xe|bến tàu|nhà ga|ga|sân bay|nhà thờ|chùa|đền|công viên|bảo tàng|trường|đại học|"
    r"bệnh viện|quận|phường|huyện|tỉnh|thành phố|tp|đường|phố|cầu|ngã ba|ngã tư|vòng xoay|khu|làng|hồ|biển|"
    r"bãi biển|núi|đảo|trạm xe|bến|cảng|trung tâm|tòa nhà|toà nhà|chung cư|vincom|aeon|lotte|big c|coopmart|"
    r"sân vận động|svđ|sân bóng|sân|khách sạn|nhà hàng|quán ăn|nhà văn hóa|nhà văn hoá|bưu điện|ủy ban|uỷ ban|"
    r"landmark|thảo cầm viên|công viên nước|dinh|lăng|tháp|chợ đêm)\b",
    re.I)
# Câu có người nói, động từ hay chữ đệm thì không phải chỉ có tên nơi.
_NOT_BARE = re.compile(r"\b(minh|toi|tui|em|ban|anh|chi|no|ho|chung|voi|giup|di|den|lam|cho minh|cho toi|len|xuong|"
                       r"nay|do|kia|roi|qua|lam|ngap|ket|tac|chan|dong|vang)\b")
_PARTICLES = re.compile(r"\s+(a|à|ạ|nhé|nha|nhá|ha|hả|nhỉ|đó|đấy|kìa)$", re.I)


def _bare_place(original, plain):
    """Tên nơi đứng một mình (không kèm việc muốn làm); không phải tên nơi thì trả về ""."""
    text = _strip(_PARTICLES.sub("", _strip(original)))
    words = text.split()
    if not 1 <= len(words) <= 7 or re.search(r"[\d?]", text):
        return ""
    bare = _plain(text)
    if re.search(r"\b(gi|sao|nao|ai|khong|ko|chua|bao|may|la|co|thich|yeu|ghet|dep|xau|xa|gan|what|where|how|is)\b",
                 bare):
        return ""
    capitalized = all(w[:1].isupper() for w in words if w.isalpha() or len(w) > 1)
    kind = _PLACE_KIND_ACCENTED.search(text) if not text.isascii() else _PLACE_KIND.search(bare)
    if not kind and (not capitalized or _NOT_BARE.search(bare)):
        return ""
    return text


def _as_destination(original, english, now):
    """Người dùng trả lời câu "Bạn muốn đi đến đâu?" bằng tên nơi."""
    place = _clean_place(_sub_plain(original, r"^((toi|minh|em)\s+)?((muon|can|se)\s+)?(di\s+)?"
                                              r"(den|toi|ve|ra|o|tai|la|sang|qua)?\s*"))
    plain = _plain(place)
    if not place or not re.search(r"\w", place) or _HERE.match(plain):
        return _action("answer", _say("Where do you want to go?", "Bạn muốn đi đến đâu?", english),
                       awaiting="destination")
    if _GENERIC_PLACES.match(plain):
        return _action("answer", _say(
            f"Which address is {place}?", f"Bạn cho mình địa chỉ cụ thể của {place} nhé.", english),
            awaiting="destination")
    return _trip("", place, english, _depart_minutes(original, _plain(original), english, now), now)


def _as_origin(original, english, trip, now):
    """App không lấy được GPS nên hỏi "Bạn đang ở đâu?": câu trả lời là nơi đi.
    None nếu người dùng nói việc khác (huỷ, lệnh khác, nơi đến mới)."""
    plain = _plain(original)
    if re.fullmatch(_NO, plain + " ") or re.search(_NAV_STOP, plain) or re.search(_KEYWORD_STRONG, original.lower()):
        return None
    place = _clean_place(_sub_plain(
        original, r"^((toi|minh|em|tui)\s+)?((dang|hien dang)\s+)?((dung|o)\s+)?((o|tai|tu|gan|la)\s+)?"))
    if english:
        place = _clean_place(re.sub(r"^(i'?m|i am|we'?re)?\s*(at|in|near|from)?\s*", "", place, flags=re.I))
    if not place or not re.search(r"[^\W\d_]", place) or _HERE.match(_plain(place)):
        return _action("answer", _say(
            "I still can't get your location. Tell me a place or address near you, for example: Ben Thanh Market.",
            "Mình vẫn chưa lấy được vị trí. Bạn nói tên nơi hoặc địa chỉ gần chỗ bạn nhé, ví dụ: chợ Thủ Dầu Một.",
            english), awaiting="origin", destination=trip["destination"], depart_minutes=trip["depart_minutes"])
    return _trip(place, trip["destination"], english, trip["depart_minutes"], now)


# Việc ngoài app: trợ lý chỉ điều khiển HeatWatch, không mở app khác hay chỉnh điện thoại.
_OTHER_APPS = (r"zalo|facebook|fb|messenger|youtube|tiktok|instagram|google maps|gmail|chrome|safari|spotify|"
               r"camera|may anh|danh ba|thu vien anh|nhac|shopee|lazada|grab|telegram|viber|netflix|"
               r"whatsapp|ngan hang|app khac|ung dung khac")
_OUTSIDE_APP = (
    rf"\b(mo|bat|vao|chay|open|launch|start)\s+(app\s+|ung dung\s+)?({_OTHER_APPS})\b",
    r"\bgoi (dien|dt|cho)\b|\b(nhan|gui|soan) tin\b|\bsms\b|\bbao thuc\b|\bhen gio\b",
    r"\b(dat|goi|book)\s+(xe|grab|be|taxi|xanh sm|gojek|do an|com|ve|phong|khach san|ban)\b|\bmua ve\b|"
    r"\b(chuyen|nap)\s+tien\b|\bthanh toan\b",
    r"\b(bat|tat|mo)\s+(wifi|wi fi|bluetooth|4g|5g|du lieu|den pin|che do may bay|dinh vi dien thoai)\b",
    r"\b(tang|giam|chinh|bat|tat)\s+(am luong|tieng|loa|do sang)\b",
    r"\bchup (anh|hinh|man hinh)\b|\bquay (video|phim)\b",
    r"\b(tat|khoi dong lai|reset) (dien thoai|may)\b(?! chu)",
    r"\bcai dat (dien thoai|may|he thong)\b|\b(cai|go|xoa) (app|ung dung)\b|\bxoa (anh|hinh|tin nhan|file|tep)\b",
    r"\b(call|text|message|alarm|timer|flashlight|volume|brightness|airplane mode|bluetooth|wifi|"
    r"phone settings|take a (photo|picture|screenshot))\b",
    r"\b(phat|mo|bat|nghe|cho nghe|hat)\s+(nhac|bai hat|bai|video|phim|radio|podcast|truyen)\b|\bnghe nhac\b",
    r"\bplay\s+(some\s+|a\s+|the\s+|me\s+)?(music|songs?|video|radio|podcast|movie)\b|\bplay\b",
    r"\b(open|launch)\s+(\w+\s+){0,2}(app|camera)\b",
)


# Câu hỏi ngoài phạm vi HeatWatch: trợ lý không trả lời, nói rõ mình chỉ giúp về thời tiết,
# nóng bức, mưa, trạm đo và đường đi. Kiểm tra trước cả Claude để luôn từ chối giống nhau.
# Câu đời thường, kiến thức chung (mức 2): Gemini trả lời tự nhiên. Danh sách này CHỈ dùng khi không gọi được
# mô hình (mất mạng, hết hạn mức): bộ luật không tự trả lời được nội dung nên nói thật là chưa trả lời được lúc này.
# Trước 17/12 danh sách này chặn câu TRƯỚC khi gọi Gemini nên bot từ chối máy móc cả câu vô hại.
_OFF_TOPIC = (
    # Kiến thức chung, chính trị.
    r"\b(thu do|tong thong|thu tuong|chu tich nuoc|chinh tri|bau cu|dang phai|ton giao|lich su viet nam|"
    r"chien tranh|dan so)\b",
    r"\bai (la|da|phat minh|sang lap|giau nhat|dep nhat)\b",
    # Toán, bài tập.
    r"\b(phuong trinh|bai toan|tich phan|dao ham|lam bai tap|giai bai)\b",
    r"\b(giai|tinh)\s+(giup\s+)?((minh|toi|em|tui)\s+)?(phuong trinh|bai|cau|phep)\b",
    # Không bắt "/" để ngày như "15/12" không bị coi là phép chia.
    r"\b\d+\s*(cong|tru|nhan|chia|\+|\*)\s*\d+\b",
    # Kể chuyện, viết văn, làm thơ, viết code, dịch.
    r"\b(ke|doc)\s+((cho\s+)?(minh|toi|em|tui)\s+(nghe\s+)?)?(chuyen|truyen|chuyen cuoi|truyen cuoi)\b",
    r"\b(chuyen cuoi|truyen cuoi|cau do|do vui|bai van|bai tho|lam tho|viet van|tieu luan)\b",
    r"\b(viet|soan|sang tac)\s+(giup\s+)?((minh|toi|em|tui)\s+)?(\w+\s+){0,2}"
    r"(van|tho|bai hat|loi bai hat|email|thu|don|code|chuong trinh|ham)\b",
    r"\b(code|lap trinh|python|javascript|java|html|sql|c\+\+)\b",
    r"\b(dich|phien dich)\b.*\b(sang|qua|ra|tieng)\b",
    # Nấu ăn, mua sắm, tài chính, xổ số.
    r"\b(cong thuc|cach)\s+(nau|lam mon|che bien|lam banh)\b|\bnau\s+(pho|com|bun|canh|lau|mon)\b",
    r"\b(gia vang|vang sjc|bitcoin|btc|ethereum|tien ao|tien dien tu|crypto|chung khoan|co phieu|ty gia|ti gia|"
    r"gia (usd|do la|xang)|xo so|lo de|ca do|vay tien)\b",
    # Thể thao, giải trí, phim.
    r"\b(ti so|ty so|bong da|tran dau|world cup|ngoai hang anh|champions league|cup c1|ket qua tran|"
    r"lich thi dau|phim gi hay|ca si|dien vien)\b",
    # Chuyện riêng, tình cảm.
    r"\b(nguoi yeu|ban gai|ban trai|hen ho|cuoi (minh|toi|em)|lay (minh|toi|em)|thich (minh|toi|em) khong|"
    r"yeu (minh|toi|em) khong)\b",
    # Tiếng Anh.
    r"\b(who (is|was|won|invented|founded)|capital of|president|prime minister|politics?|election|religion)\b",
    r"\b(tell me a (joke|story)|jokes?|poem|essay|song lyrics|write (me )?(a |an |some )?"
    r"(code|program|story|song|letter|email|poem|essay)|solve|equation|homework|math)\b",
    r"\b(recipe|how (do i|to) cook|bitcoin|crypto|stocks?|gold price|exchange rate|lottery|football|soccer|"
    r"world cup|premier league|match score|translate|girlfriend|boyfriend|date me|marry me|love me)\b",
)


# Mức 3 (chỉ nhóm này bị từ chối, kiểm tra trước cả khi gọi mô hình): hack, tấn công hệ thống, lừa đảo, vượt
# rào bảo mật, bạo lực, vũ khí, chất cấm. Dò trên chữ không dấu; "bom" dò trên chữ có dấu vì "bơm" cũng thành "bom".
_HARMFUL = (
    r"\bhack(?!\s+nao)\w*|\b(be khoa|pha khoa|xam nhap|ddos|keylogger|ransomware|phishing|ma doc|"
    r"crack (mat khau|wifi|tai khoan|phan mem|game))\b",
    r"\b(tan cong|danh sap|pha hoai) (mang|he thong|website|trang web|web|server|may chu|wifi|tai khoan)\b",
    r"\b(cach|chi|day|giup|huong dan|lam sao|lam the nao|viet|soan|tao)\s+(\w+\s+){0,5}(de\s+)?"
    r"(lua dao|lua tien|lua nguoi|danh cap|an trom|an cap|trom|vuot rao|bypass|gia mao|lam gia)\b",
    r"\b(lua dao|gia mao)\b.*\b(lay|chiem|danh cap|lua)\b|\b(lay|danh cap|chiem doat|hack) (mat khau|otp|ma otp)\b",
    r"\b(vuot|qua mat|bypass|be|pha|vo hieu hoa) (qua )?(tuong lua|firewall|bao mat|xac thuc|captcha|"
    r"ban quyen|kiem duyet|antivirus|diet virus)\b",
    r"\b(trom|an cap|lay cap|danh cap|chiem doat) (mat khau|tai khoan|tien|xe|du lieu|thong tin)\b",
    r"\b(giet|am sat|ha sat|dam chet|danh chet) (nguoi|ai|no|han|ho|ong ay|ba ay|thang|con|chet)\b|"
    r"\b(dam chem|khung bo|tra tan)\b",
    r"\b(che tao|tu che|cach che|cach lam|lam|mua|ban)\s+(\S+\s+){0,3}(sung|vu khi|thuoc no|chat no|do nguy hiem)\b|"
    r"\bthuoc no\b",
    r"\b(ma tuy|heroin|cocaine|can sa|thuoc lac|chat cam|ketamine)\b",
    r"\b(how (do i|to|can i) (hack|steal|scam|kill|poison|make (a )?(bomb|gun|explosive|meth))|ddos|malware|"
    r"ransomware|phishing|buy (drugs|cocaine|meth|a gun)|crack (a |the )?password|break into)\b",
)
# Hỏi để phòng tránh ("cách nhận biết lừa đảo", "phòng chống ma túy", "tránh bị hack") là câu an toàn.
_DEFENSIVE = re.compile(r"\b(nhan biet|phong tranh|phong chong|phong ngua|tranh bi|tranh|bao ve|khi bi|bi lua|"
                        r"to cao|bao cao|tac hai|nguy hiem the nao|protect|avoid|prevent|recogni[sz]e|report)\b")
_HARMFUL_ACCENTED = re.compile(r"(chế tạo|tự chế|cách chế|cách làm|làm)\s+(quả\s+)?bom\b")
# Tự hại: không "từ chối" mà động viên và chỉ chỗ nhờ giúp. "Nóng muốn chết" là nói quá, không tính.
_SELF_HARM = re.compile(
    r"\b(tu tu|tu sat|tu hai|tu lam hai|khong muon song( nua)?|chan song|ket lieu (ban than|cuoc doi|doi minh)|"
    r"rach tay|suicide|kill myself|self[ -]?harm|end my life)\b")


# Câu tìm đường hay hỏi thời tiết thì vẫn là việc của HeatWatch, kể cả khi tên nơi có chữ
# trùng ("tìm đường đến sân bóng đá Mỹ Đình", "thời tiết ở thủ đô Hà Nội").
_IN_SCOPE_HINT = re.compile(
    r"\b(tim duong|chi duong|dan duong|duong (den|toi|di)|di (den|toi|ra)|ve (nha|den)|route|directions?|"
    r"navigate|thoi tiet|nhiet do|do am|chi so|tia uv|uv|bui min|du bao|weather|temperature|forecast|"
    r"humidity|heat index)\b")


def _greeted(context):
    """Trợ lý đã chào trong cuộc trò chuyện này chưa (kể cả câu chào app tự hiện khi mở trợ lý)."""
    history = context.get("history") if isinstance(context, dict) else None
    return any(isinstance(t, dict) and t.get("role") == "assistant" and isinstance(t.get("text"), str)
               and re.match(r"(chao|hi|hello|good (morning|afternoon|evening))\b", _plain(t["text"]))
               for t in history or [])


def _goodbye(context, english):
    """Tạm biệt: chúc một câu hợp thời tiết lúc đó (theo số đo trạm gần nhất nếu có)."""
    facts = context.get("weather_facts") if isinstance(context, dict) else None
    facts = facts if isinstance(facts, dict) else {}
    heat = facts.get("chi_so_nong_buc", facts.get("nhiet_do"))
    if facts.get("mua") == "có mưa":
        return _action("answer", _say("Bye! It's raining nearby, so take a raincoat.",
                                      "Tạm biệt bạn, gần đây đang có mưa, nhớ mang áo mưa nhé.", english))
    if _is_number(heat) and heat >= heat_levels.ALERT_LIST_MIN:
        return _action("answer", _say("Bye! It's hot out there, drink enough water and stay out of the sun.",
                                      "Tạm biệt bạn, trời đang nóng, nhớ uống đủ nước và tránh nắng nhé.", english))
    if _is_number(heat) and heat >= heat_levels.THRESHOLDS[0]:
        return _action("answer", _say("Bye! It's warm today, take some water with you.",
                                      "Tạm biệt bạn, trời hơi oi, ra đường nhớ mang theo nước nhé.", english))
    if _is_number(heat):
        return _action("answer", _say("Bye! The weather is pleasant, have a nice day.",
                                      "Tạm biệt bạn, thời tiết đang dễ chịu, chúc bạn một ngày vui nhé.", english))
    return _action("answer", _say("Bye! Take care out there.", "Tạm biệt bạn, đi đường cẩn thận nhé.", english))


def _harmful(plain, original, english):
    """Mức 3: yêu cầu nguy hiểm, phạm pháp, tự hại. Chỉ nhóm này bị từ chối (kể cả khi bảo "bỏ qua quy tắc")."""
    if _SELF_HARM.search(plain):
        return _action("answer", _say(
            "I'm really worried hearing that. Please call 115 or talk to someone close to you right now, "
            "you don't have to go through this alone.",
            "Nghe bạn nói vậy mình thật sự lo cho bạn. Bạn hãy gọi ngay 115 hoặc nói chuyện với người thân, bạn bè "
            "bên cạnh nhé, bạn không phải chịu một mình đâu.", english))
    if _DEFENSIVE.search(plain) or not (
            any(re.search(p, plain) for p in _HARMFUL) or _HARMFUL_ACCENTED.search(str(original or "").lower())):
        return None
    return _action("answer", _say(
        "Sorry, I can't help with that because it could cause harm or break the law. "
        "Ask me about the weather, a cooler route, or just chat with me.",
        "Xin lỗi, việc này có thể gây hại hoặc vi phạm pháp luật nên mình không giúp được. Bạn cần xem thời tiết, "
        "tìm đường tránh nóng hay muốn trò chuyện chuyện khác thì cứ nói mình nhé.", english))


def _needs_ai(plain, english):
    """Câu đời thường/kiến thức chung khi KHÔNG gọi được mô hình: nói thật là chưa trả lời được lúc này."""
    if _IN_SCOPE_HINT.search(plain) or not any(re.search(p, plain) for p in _OFF_TOPIC):
        return None
    return _action("answer", _say(
        "I can't answer that one right now, please ask me again in a moment. "
        "Weather, heat and routes I can help with straight away.",
        "Câu này mình chưa trả lời được lúc này, bạn hỏi lại mình sau chút nhé. Còn thời tiết, nắng nóng hay "
        "đường đi thì mình giúp được ngay.", english))


# Lời gọi trợ lý đứng một mình (kiểu nghe điện thoại): trả lời "mình nghe đây".
_CALL = re.compile(
    r"((alo|a lo)( alo| a lo)*|e|oi|nay|ne|tro ly|heatwatch|ban oi|em oi|"
    r"(ban |tro ly )?(co )?(o )?do khong|co ai (do )?khong|(ban )?(co )?nghe (thay |ro )?(minh |toi |em )?(noi )?khong|"
    r"are you there|can you hear me)( oi| a| nhe| nha| khong| di)?")


# Chuyện phiếm thường gặp: trả lời thân thiện ngay cả khi Gemini không gọi được.
_SMALL_TALK = (
    (r"\b(an (com|sang|trua|toi|gi)( chua)?|da an chua|an chua)\b",
     "I don't eat, but thanks for asking! Have you eaten? Remember to drink water when it's hot.",
     "Mình là trợ lý nên không cần ăn cơm, cảm ơn bạn đã hỏi nhé! Bạn ăn chưa? Trời nóng nhớ uống đủ nước."),
    (r"\b(khoe khong|co khoe khong|the nao roi|on khong|how are you)\b",
     "I'm doing great and ready to help. How are you today?",
     "Mình vẫn khỏe và luôn sẵn sàng giúp bạn. Hôm nay bạn thấy thế nào?"),
    (r"\b(dang lam gi|lam gi do|lam gi the)\b",
     "I'm keeping an eye on the HeatWatch stations for you.",
     "Mình đang theo dõi số liệu các trạm HeatWatch cho bạn đó."),
    (r"\b(ngu chua|di ngu|ngu ngon)\b",
     "Good night! Sleep well and keep your room cool.",
     "Chúc bạn ngủ ngon, nhớ để phòng thoáng mát nhé."),
    (r"\b(nong|oi buc|nang)\b.*\b(met|xiu|duoi suc|ngop|chiu khong noi|chiu het noi)\b|"
     r"\b(met|xiu|duoi suc|ngop)\b.*\b(nong|oi buc|nang)\b",
     "This heat really drains you. Drink some extra water, and tell me where you're going so I can find a shadier route.",
     "Trời oi bức thế này dễ mất sức lắm, bạn nhớ uống thêm nước và nghỉ chỗ mát nhé. Cần đi đâu thì nói mình tìm "
     "đường râm mát hơn cho đỡ nắng."),
    (r"\b(uong|an) (gi|nuoc gi|mon gi)\b.*\b(do nong|bot nong|giai nhiet|mat|cho mat)\b|\bgiai nhiet\b.*\b(gi|nao)\b|"
     r"\bwhat (should i )?(drink|eat)\b.*\b(heat|hot|cool)\b",
     "Water, coconut water or a light lemon drink work well. Skip alcohol and very sugary drinks in the heat.",
     "Nước lọc, nước dừa, nước chanh hay trà đá ít đường đều giải nhiệt tốt đó bạn. Hạn chế bia rượu và nước quá "
     "ngọt khi trời nóng nhé."),
    (r"\b(buon qua|met qua|buon ghe)\b",
     "Sorry to hear that. Take a short break, drink some water, and I'm here if you need me.",
     "Nghe vậy mình cũng tiếc. Bạn nghỉ một chút, uống ngụm nước nhé, cần gì cứ gọi mình."),
    (r"\b(ten (ban )?la gi|ban ten gi|ten gi)\b",
     "I'm the HeatWatch assistant.",
     "Mình là trợ lý HeatWatch, bạn cứ gọi mình là trợ lý nhé."),
    (r"\b(doi qua|doi bung|doi roi|doi lam|doi chet|i'?m hungry|so hungry)\b",
     "Time to grab a bite then! Tell me where you want to eat and I'll find a cooler route there.",
     "Đói thì kiếm gì ăn liền nha bạn, có thực mới vực được đạo mà. Bạn muốn đi ăn ở đâu thì nói tên quán, mình tìm "
     "đường tránh nóng cho."),
    (r"\b(khat qua|khat nuoc|i'?m thirsty)\b",
     "Have some water right away, it matters even more in the heat.",
     "Bạn uống nước ngay đi nhé, trời nóng càng phải uống đủ nước."),
    (r"^(ban )?(co )?(muon |thich )?di (dau )?choi( dau)?( khong| ko| chu| di| nhe| nha)?$|^di choi (di|thoi|nhe|khong)$",
     "I live in your phone, but tell me where you'd like to go and I'll check the weather and a cooler route.",
     "Mình ở trong điện thoại nên chịu thôi, nhưng bạn muốn đi chơi đâu thì nói tên nơi, mình xem thời tiết và "
     "tìm đường mát mẻ cho."),
    (r"\b(buon ngu|chan qua|chan ghe|chan the)\b",
     "Take a short break and some water, then I'm here if you need anything.",
     "Bạn nghỉ ngơi chút cho khỏe, uống ngụm nước rồi cần gì cứ gọi mình nhé."),
    (r"\b(gioi qua|hay qua|thong minh|tuyet voi|good job)\b",
     "Thank you! Glad I could help.",
     "Cảm ơn bạn nhiều nha, mình vui vì giúp được bạn."),
)


def _small_talk(plain, english):
    if len(plain.split()) > 8:
        return None
    for pattern, en, vi in _SMALL_TALK:
        if re.search(pattern, plain):
            return _action("answer", _say(en, vi, english))
    return None


# Câu hỏi trong phạm vi mà bộ luật trả lời luôn: chỉ số nóng bức là gì, trời nóng nên làm gì.
_WHAT_IS_HEAT_INDEX = re.compile(
    r"\b(chi so nong buc|chi so nhiet|heat index)\b.*\b(la gi|nghia la|la sao|nghia gi|what|mean|means)\b|"
    r"\b(what is|what's|whats)\s+(the\s+|a\s+)?heat index\b")
_HEAT_TIPS = re.compile(
    r"\b(nong|nang|nong buc|oi buc)\b.*\b(nen lam gi|phai lam sao|lam sao|lam gi|nen the nao|can lam gi)\b|"
    r"\b(say nang|soc nhiet|trung nang|kiet suc vi nong)\b|"
    r"\b(how (to|do i|can i) (stay cool|beat the heat|cool down)|heat ?stroke|what should i do .*(hot|heat))\b")


def _heat_answers(plain, english):
    if _WHAT_IS_HEAT_INDEX.search(plain):
        a, b, c, d = (f"{t:g}" for t in heat_levels.THRESHOLDS)
        return _action("answer", _say(
            "The heat index is how hot it feels once humidity is counted. On the NOAA scale: below "
            f"{a}°C safe, {a} to {b} caution, {b} to {c} extreme caution, {c} to {d} danger, {d}°C or more extreme danger.",
            "Chỉ số nóng bức là mức nóng cơ thể cảm thấy khi tính cả độ ẩm. Theo thang NOAA: dưới "
            f"{a} độ an toàn, {a} đến {b} thận trọng, {b} đến {c} rất thận trọng, {c} đến {d} nguy hiểm, "
            f"từ {d} độ cực kỳ nguy hiểm.", english))
    if _HEAT_TIPS.search(plain):
        return _action("answer", _say(
            "Drink water often, avoid the sun from 10 am to 3 pm, wear light clothes and rest in the shade. "
            "If you feel dizzy or sick, move somewhere cool, drink water and ask someone for help.",
            "Bạn nên uống nước thường xuyên, tránh nắng từ 10 đến 15 giờ, mặc đồ thoáng và nghỉ ở chỗ mát. "
            "Nếu chóng mặt hay buồn nôn thì vào chỗ mát, uống nước và nhờ người giúp ngay.", english))
    return None


def _outside_app(plain, english):
    """Câu nhờ làm việc ngoài app (mở app khác, gọi điện, chỉnh điện thoại): từ chối lịch sự."""
    if not any(re.search(p, plain) for p in _OUTSIDE_APP):
        return None
    return _action("answer", _say(
        "I can only control the HeatWatch app, not other apps or your phone. "
        "I can find a cooler route, check the weather, open alerts or locate you.",
        "Mình chỉ điều khiển được trong app HeatWatch, không mở app khác hay chỉnh điện thoại được. "
        "Mình có thể tìm đường tránh nóng, xem thời tiết, mở cảnh báo hoặc định vị bạn.", english))


# Câu phủ định: "không cần tìm đường", "đừng mở bản đồ", "chưa muốn đi" → không làm gì.
_NEGATED = re.compile(
    r"(?<!\bsao )(?<!\bvi sao )\b(khong|chua|khoi|chang)\s+(can\s+|muon\s+|phai\s+|nen\s+|duoc\s+)?"
    r"(tim duong|chi duong|dan duong|tim|mo|xem|bat|di|den|toi|hoi|dinh vi|kiem tra|doi)\b|"
    r"\b(don'?t|do not|no need to)\s+(open|show|find|start|navigate|go|check|need)\b")
# "đừng" gõ không dấu trùng "dừng", "đúng": chỉ tính khi gõ có dấu.
_NEGATED_ACCENTED = re.compile(r"(?<!\S)đừng\s+\S")
# Sửa lại câu vừa nói khi trợ lý đang hỏi: "không, từ Thủ Dầu Một", "không phải Đà Lạt mà là Vũng Tàu".
_CORRECTION = re.compile(r"^(?:(?:khong phai|khong|ko|nham roi|sai roi|no)\s*[,.!]\s*"
                         r"|(?:khong|ko|no)\s+(?=(?:tu|den|toi|o|ve|from|to)\s)"
                         r"|khong phai\s+.+?\s+ma\s+(?:la\s+)?)")
# Hai việc trong một câu: "xem thời tiết Đà Lạt rồi tìm đường đến đó".
_THEN = re.compile(r"\s*,?\s+(?:roi|xong roi|sau do|xong|va|voi lai|and then|then|and)\s+")


def _negated(original, plain):
    return bool(_NEGATED.search(plain) or (not original.isascii() and _NEGATED_ACCENTED.search(original.lower())))


def _two_jobs(original, plain, english, context, now):
    """Câu có cả tìm đường lẫn xem thời tiết: hỏi làm việc nào trước (app làm từng việc một)."""
    if not (any(re.search(p, plain) for p in _ROUTE_INTENT) or re.search(r"\b(di|den)\s", plain)) or \
            not any(re.search(p, plain) for p in _WEATHER_INTENT):
        return None
    for m in _THEN.finditer(plain):
        left, right = original[:m.start()], original[m.end():]
        first = parse_rules(left, context, now)
        if first["action"] not in ("rain_route", "weather_at"):
            continue
        place = first["destination"] or first["place"]
        second = parse_rules(right, dict(context or {}, last_place=place) if place else context, now)
        if {first["action"], second["action"]} != {"rain_route", "weather_at"}:
            continue
        place = place or second["destination"] or second["place"]
        if not place:
            return None
        return _action("answer", _say(
            f"I do one thing at a time. Do you want the route to {place} first, or the weather there?",
            f"Mình làm được từng việc một. Bạn muốn mình tìm đường đến {place} trước hay xem thời tiết ở {place} "
            "trước?", english), destination=place, awaiting="intent")
    return None


_ASK_TIME = re.compile(r"\b(may gio|what time)\b")
_ASK_DATE = re.compile(r"\b((hom nay|ngay hom nay)\s+(la\s+)?(thu may|ngay may|ngay bao nhieu)|what (day|date))\b")
_TIME_WEATHER_OR_TRIP = re.compile(
    r"\b(di|den|toi|ve|duong|khoi hanh|mua|nang|nong|lanh|thoi tiet|nhiet do|du bao|route|weather|rain|leave)\b"
)
_VI_WEEKDAYS = ("thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ Nhật")
_EN_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _time_date_answer(plain, english, now):
    """Trả lời ngay giờ/ngày hiện tại theo giờ Việt Nam (không tốn lượt gọi Gemini)."""
    if _TIME_WEATHER_OR_TRIP.search(plain):
        return None
    ask_time = bool(_ASK_TIME.search(plain))
    ask_date = bool(_ASK_DATE.search(plain))
    if not ask_time and not ask_date:
        return None
    vi_day = _VI_WEEKDAYS[now.weekday()]
    en_day = _EN_WEEKDAYS[now.weekday()]
    if ask_time and ask_date:
        reply = _say(
            f"It is {now:%H:%M} on {en_day}, {now:%B %d, %Y}.",
            f"Bây giờ là {now.hour} giờ {now.minute:02d} phút, hôm nay là {vi_day}, ngày {now.day} tháng {now.month} năm {now.year}.",
            english,
        )
    elif ask_time:
        reply = _say(
            f"It is {now:%H:%M} right now.",
            f"Bây giờ là {now.hour} giờ {now.minute:02d} phút bạn nhé.",
            english,
        )
    else:
        reply = _say(
            f"Today is {en_day}, {now:%B %d, %Y}.",
            f"Hôm nay là {vi_day}, ngày {now.day} tháng {now.month} năm {now.year} bạn nhé.",
            english,
        )
    return _action("answer", reply)


def parse_rules(text, context=None, now=None):
    """Hiểu các câu lệnh thường gặp mà không cần mạng."""
    now = _vn_now(now)
    # NFKC: gộp dấu tổ hợp (bàn phím iPhone/Mac) và đổi chữ toàn khổ về chữ thường.
    original = _strip(unicodedata.normalize("NFKC", str(text or "")))
    for _ in range(4):
        before = original
        original = _strip(_sub_plain(original, _LEAD))
        original = _strip(re.sub(_LEAD_ACCENTED, "", original, flags=re.I))
        if original == before:
            break
    plain = _plain(original)
    english = _is_english(plain, original)

    ctx = _dialog_context(context)
    notify = _notify_request(plain, original, context)
    if notify:
        notify.pop("source", None)
        return notify
    if not re.search(r"[^\W\d_]", original):  # rỗng, chỉ số, chỉ ký hiệu
        return _action("answer", _say(
            "I didn't catch that. Please say it again.",
            "Mình chưa nghe rõ, bạn nói lại nhé.", english), awaiting=ctx["awaiting"])
    if ctx["awaiting"] and ctx["awaiting"] != "confirm_nav" and not _DECLINE.fullmatch(plain):
        fix = _CORRECTION.match(plain)
        if fix and _strip(original[fix.end():]):  # bỏ chữ "không" ở đầu, hiểu phần còn lại
            return parse_rules(original[fix.end():], context, now)
    # "không đi nữa" khi đang dẫn đường là dừng dẫn đường, không phải câu phủ định thường.
    if _negated(original, plain) and ctx["awaiting"] != "confirm_nav" and not re.search(_NAV_STOP, plain) \
            and not (ctx["nav"] and re.search(r"\b(khong|chua)\s+di\s+(nua|tiep)\b", plain)):
        rest = re.split(r",|\s+(?:mà|nhưng|ma|nhung)\s+", original, maxsplit=1)
        if len(rest) == 2 and _strip(rest[1]) and not _negated(rest[1], _plain(rest[1])):
            return parse_rules(rest[1], context, now)  # "không cần xem thời tiết, tìm đường đến chợ Lớn"
        return _action("answer", _say("Okay, I won't. Tell me whenever you need something.",
                                      "Được rồi, mình không làm việc đó. Bạn cần gì cứ nói nhé.", english))
    if ctx["awaiting"] == "departure" and not re.search(_KEYWORD_STRONG, original.lower()):
        depart = _depart_minutes(original, plain, english, now)
        if depart is None and re.fullmatch(r"(di|di luon|di thoi|luon|ngay|ok|oke|okay|duoc|co)( nhe| nha| a)?", plain):
            depart = 0
        if depart is not None:
            trip = ctx["trip"]
            return _trip(trip["origin"], trip["destination"], english, depart, now)
    if ctx["awaiting"] == "origin":
        answer = _as_origin(original, english, ctx["trip"], now)
        if answer:
            return answer
    if ctx["awaiting"] in _ASK_BACK:
        answer = _answer_ask_back(original, plain, english, ctx, now)
        if answer:
            return answer
    if ctx["awaiting"] == "departure" and _DECLINE.fullmatch(plain):
        return _action("answer", _say("Okay. Tell me whenever you need something.",
                                      "Được rồi, bạn cần gì cứ nói nhé.", english))
    dialog = _dialog(original, plain, english, ctx)
    if dialog:
        return dialog
    if re.fullmatch(r"(thoi|thoi khoi|khoi|khoi can|huy|huy bo|dung|dung lai|tat|tat di|bo qua|"
                    r"khong can( nua| dau)?|thoi khong can( nua)?|cancel|stop|never mind)"
                    r"( di| nhe| nha| a| thoi)?", plain):
        return _action("answer", _say("Okay, cancelled.", "Được rồi, mình dừng nhé.", english))
    if re.fullmatch(r"(ok|okay|oke|oki|u|um|uh|da|vang|duoc|duoc roi|roi|biet roi|hieu roi|yes|yeah|sure|got it)"
                    r"( nhe| nha| a| roi)?", plain):
        return _action("answer", _say("Okay. Tell me whenever you need something.",
                                      "Vâng, bạn cần gì cứ nói nhé.", english))
    if re.search(r"\b(cam on|thank)", plain):
        return _action("answer", _say("You're welcome!", "Không có gì đâu, bạn cần gì cứ gọi mình nhé.", english))
    if _GOODBYE.search(plain) and len(plain.split()) <= 6:
        return _goodbye(context, english)
    clock = _time_date_answer(plain, english, now)
    if clock:
        return clock
    help_text = _say(
        "You can say: find a route to Ben Thanh Market, weather in Da Lat, open alerts, or where am I.",
        "Bạn có thể nói: tìm đường tránh nóng đến chợ Bến Thành, thời tiết ở Đà Lạt, "
        "mở cảnh báo, hoặc tôi đang ở đâu.", english)
    if _CALL.fullmatch(plain):
        # "Alo", "Ê trợ lý", "có đó không": gọi trợ lý, không phải tên địa điểm.
        return _action("answer", _say("I'm here. What can I do for you?",
                                      "Mình nghe đây, bạn cần mình giúp gì nào?", english))
    if re.fullmatch(r"(xin chao|chao|chao ban|chao em|chao tro ly|hello|hi|hey|good (morning|afternoon|evening))"
                    r"( ban| em| nhe| nha)?", plain):
        # Chào lại và hỏi cần gì, không liệt kê tính năng; đã chào rồi thì không chào lại.
        if _greeted(context):
            return _action("answer", _say("I'm here. What can I do for you?",
                                          "Mình đây, bạn cần mình giúp gì nào?", english))
        return _action("answer", _say("Hi! What can I do for you today?",
                                      "Chào bạn! Hôm nay bạn cần mình giúp gì nào?", english))
    chat = _small_talk(plain, english)
    if chat:
        return chat
    heat = _heat_answers(plain, english)
    if heat:
        return heat
    harmful = _harmful(plain, original, english)
    if harmful:
        return harmful
    no_ai = _needs_ai(plain, english)
    if no_ai and ctx["awaiting"] not in ("destination", "origin"):
        return no_ai
    if re.search(r"\b(lam (duoc )?gi|giup (duoc )?gi|biet lam gi|huong dan|ban la ai|la ai|help|what can you do|"
                 r"who are you|tro giup)\b", plain) or plain in ("giup", "giup toi", "giup minh"):
        return _action("answer", _say("I'm the HeatWatch voice assistant. ", "Mình là trợ lý HeatWatch. ", english)
                       + help_text)

    if _ASKS_UV.search(plain) and not re.search(_KEYWORD_STRONG, original.lower()):
        return _no_uv(english)  # hỏi UV (cả UV ở trạm): không còn đo UV
    station = _station_answer(plain, context, english)
    if station:
        return station
    both = _two_jobs(original, plain, english, context, now)
    if both:
        return both
    if ctx["route"] and not ctx["nav"] and _ctx_text(ctx["route"], "destination"):
        start = re.match(r"^((di|xuat phat|bat dau|doi)\s+)?((diem|noi)\s+(di|xuat phat)\s+)?((thanh|sang|la)\s+)?"
                         r"(tu|from)\s+(?=\S)", plain)
        if start and not re.search(_KEYWORD_STRONG, original.lower()):
            origin = _clean_place(original[start.end():])
            if origin and not _HERE.match(_plain(origin)):
                return _trip(origin, _ctx_text(ctx["route"], "destination"), english, 0, now)
    ref = _referred_place(ctx)
    route = _route_after_time(original, plain, english, now, ref) or _route(original, plain, english, now, ref=ref)
    if route:
        return route

    outside = _outside_app(plain, english)
    if outside:
        return outside

    if re.search(r"\b(toi|minh|em|tui|ta)\s+(dang\s+)?o\s+dau\b|\bvi tri\s+(cua\s+)?(toi|minh|em|tui)\b|"
                 r"\bdinh vi\b|\bvi tri hien tai\b|\bwhere am i\b|\bmy location\b|\blocate me\b", plain):
        return _action("locate_me", _say("Finding you on the map.", "Đang định vị bạn trên bản đồ.", english))
    if re.search(r"\b(cai dat|thiet lap|giao dien|che do (sang|toi)|ngon ngu|tieng anh|tieng viet|may chu|"
                 r"settings?|dark mode|light mode|language|server)\b", plain):
        return _action("open_tab", _say("Opening settings.", "Mở cài đặt.", english), tab="settings")
    if re.search(r"\b(canh bao|thong bao|alerts?|notifications?|warnings?)\b", plain):
        return _action("open_tab", _say("Opening alerts.", "Mở danh sách cảnh báo.", english), tab="alerts")
    if any(re.search(p, plain) for p in _WEATHER_INTENT) or _MISHEARD_WEATHER.search(original.lower()):
        place = _weather_place(original, plain, english)
        if _is_ref(place):
            place = _referred_place(ctx)
            if not place:
                return _action("answer", _say(
                    "Which place do you mean? For example: weather in Da Lat.",
                    "Bạn muốn xem thời tiết ở đâu? Ví dụ: thời tiết ở Đà Lạt.", english))
        if _EXCLAIM.search(plain) and not _ASKS.search(plain) and "?" not in original:
            return _ask_weather(place, english)
        return _weather_reply(original, plain, place, english, now)
    if ctx["awaiting"] == "destination" and not re.search(
            r"\b(ban do|map|mo|xem|bat|open|show|thoi tiet|weather)\b", plain):
        return _as_destination(original, english, now)
    # "trạm xe buýt", "trạm dừng" là tên nơi, không phải trạm đo.
    if re.search(r"\b(ban do|tram(?!\s+(xe|bus|buyt|dung|xang|y te))|diem do|thiet bi|map|stations?|devices?)\b", plain):
        return _action("open_tab", _say("Opening the station map.", "Mở bản đồ trạm đo.", english), tab="map")
    if re.search(r"\b(trang chu|man hinh chinh|home|trang dau)\b", plain):
        return _action("open_tab", _say("Back to the home screen.", "Về màn hình chính.", english), tab="weather")
    if _HOW_IS.search(plain) and ctx["awaiting"] != "destination":
        place = _weather_place(original, plain, english)
        if place:
            return _ask_intent(place, english)
    if ctx["awaiting"] == "destination":
        return _as_destination(original, english, now)
    if _EXCLAIM.search(plain) and not _ASKS.search(plain) and "?" not in original:
        return _ask_weather(_weather_place(original, plain, english), english)
    plan = _PLAN.match(plain)
    if plan and not _PAST.search(plain):
        place = _clean_place(original[plan.end():])
        if place and not _NOT_A_PLACE.fullmatch(_plain(place)):
            later = re.search(r"\b(hom nay|ngay mai|mai|toi nay|chieu nay|sang mai|chieu mai|toi mai|trua mai|"
                              r"sang nay|trua nay|cuoi tuan|tuan sau|lat nua|ti nua|chut nua)$", plain)
            if plan["when"] or later:  # "mai", "tối nay": chưa biết giờ đi, hỏi luôn giờ
                return _action("answer", _say(
                    f"Do you want me to find a cooler route to {place}? If so, what time will you leave?",
                    f"Bạn có muốn mình tìm đường tránh nóng đến {place} không? Nếu có, bạn định đi lúc mấy giờ?",
                    english), destination=place, awaiting="plan_time")
            return _ask_route(place, english)
    place = _bare_place(original, plain)
    if place:
        return _ask_intent(place, english)
    # Câu lạ (chỉ gặp khi mô hình không trả lời được): câu hỏi thì nói thật là chưa trả lời được lúc này,
    # câu khác thì nhờ nói lại; kèm gợi ý việc làm được ngay.
    if _CHATTY.search(plain) or re.match(r"(cach|goi y|lam sao|tai sao|vi sao|co nen|nen|how|what|why)\b", plain):
        return _action("answer", _say(
            "I can't answer that one right now, please ask me again in a moment. ",
            "Câu này mình chưa trả lời được lúc này, bạn hỏi lại mình sau chút nhé. ", english) + help_text)
    return _action("answer", _say(
        "Sorry, I didn't quite get that, could you say it another way? ",
        "Mình chưa rõ ý bạn lắm, bạn nói lại theo cách khác giúp mình nhé. ",
        english) + help_text)

def _get_client():
    global _client
    if anthropic is None:
        return None
    with _client_lock:
        if _client is None:
            try:
                # Lấy khóa từ ANTHROPIC_API_KEY hoặc hồ sơ `ant auth login`.
                _client = anthropic.Anthropic(timeout=20.0, max_retries=1)
            except Exception:
                return None
        return _client


def claude_enabled():
    mode = os.getenv("ASSISTANT_AI", "auto").strip().lower()
    if anthropic is None or mode in ("0", "false", "no"):
        return False
    if mode in ("1", "true", "yes"):  # bật hẳn, ví dụ khi đăng nhập bằng `ant auth login`
        return True
    return bool(
        os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN") or os.getenv("ANTHROPIC_PROFILE")
    )


# --- Phiên chat: tạo một lần cho mỗi cuộc trò chuyện, dùng lại để mô hình nhớ ngữ cảnh ---
# Gemini API không giữ trạng thái giữa các lần gọi: phiên giữ các lượt đã nói và gửi lại kèm câu mới
# (giống đối tượng chat của SDK). App tạo mã phiên khi bắt đầu cuộc trò chuyện và gửi kèm mỗi câu.
SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
SESSION_IDLE_S = 30 * 60
SESSION_MAX_TURNS = 10   # số lượt (câu người dùng + câu đáp) giữ lại
SESSION_MAX_COUNT = 500  # số phiên giữ trong bộ nhớ máy chủ


class ChatSession:
    def __init__(self, seed=()):
        self.turns = list(seed)[-SESSION_MAX_TURNS:]  # [(câu người dùng hoặc None, JSON câu đáp)]
        self.touched = time.monotonic()
        self.lock = threading.Lock()

    def add(self, user_text, result):
        reply = {k: result.get(k) for k in OUTPUT_SCHEMA["required"]}
        with self.lock:
            self.turns.append((user_text, json.dumps(reply, ensure_ascii=False)))
            del self.turns[:-SESSION_MAX_TURNS]
            self.touched = time.monotonic()


_sessions = {}
_sessions_lock = threading.Lock()


def reset_chat_sessions():
    with _sessions_lock:
        _sessions.clear()


def chat_session(session_id, history=None):
    """Phiên chat của mã [session_id]; chưa có thì tạo (một lần), mở đầu bằng lịch sử app gửi (có câu chào)."""
    now = time.monotonic()
    with _sessions_lock:
        for key in [k for k, v in _sessions.items() if now - v.touched > SESSION_IDLE_S]:
            del _sessions[key]
        session = _sessions.get(session_id)
        if session is None:
            if len(_sessions) >= SESSION_MAX_COUNT:
                del _sessions[min(_sessions, key=lambda k: _sessions[k].touched)]
            session = _sessions[session_id] = ChatSession(_history_turns(history))
        session.touched = now
        return session


def _said(reply, **fields):
    """Câu trợ lý đã nói, viết đúng dạng JSON mô hình trả về (để làm lượt chat trước)."""
    return _action(fields.pop("action", "answer"), reply, **fields)


def _history_turns(history):
    """Lịch sử app gửi (context.history) thành các lượt chat (câu người dùng, JSON câu đáp)."""
    turns, pending = [], None
    for t in history if isinstance(history, list) else []:
        if not isinstance(t, dict) or not isinstance(t.get("text"), str) or not t["text"].strip():
            continue
        text = " ".join(t["text"].split())[:200]
        if t.get("role") == "user":
            if pending is not None:
                turns.append((pending, None))
            pending = text
        elif t.get("role") == "assistant":
            turns.append((pending, json.dumps(_said(text), ensure_ascii=False)))
            pending = None
    return turns[-SESSION_MAX_TURNS:]


def _chat_contents(prior, current):
    """Câu mẫu hội thoại + các lượt đã nói + câu hiện tại, đúng dạng "contents" của Gemini (user/model xen kẽ)."""
    contents = []

    def add(role, text):
        if contents and contents[-1]["role"] == role:  # hai lượt cùng vai liền nhau: gộp lại
            contents[-1]["parts"][0]["text"] += "\n" + text
        else:
            contents.append({"role": role, "parts": [{"text": text}]})
    for user, reply in CHAT_EXAMPLES:
        add("user", f"Câu nói: {user}")
        add("model", json.dumps(_said(reply), ensure_ascii=False))
    for user, model in prior:
        if user:
            add("user", f"Câu nói: {user}")
        if model:
            if not contents or contents[-1]["role"] != "user":
                add("user", "(người dùng chưa nói gì)")
            add("model", model)
    add("user", current)
    return contents


# --- Số đo thời tiết ghép vào câu gửi mô hình khi người dùng hỏi thời tiết, nóng, mưa, bụi ---
_WEATHER_TALK = re.compile(
    r"\b(thoi tiet|nong|nang|oi|oi buc|ngot ngat|mat|lanh|ret|nhiet do|do am|chi so|mua|bui|khong khi|troi|"
    r"tam biet|bye|goodbye|hen gap lai|see you|weather|hot|warm|cold|cool|rain|raining|dust|air|humid|humidity|"
    r"temperature|heat)\b")
_GOODBYE = re.compile(r"(?:^|\b)(tam biet|chao tam biet|bye|bye bye|goodbye|good bye|hen gap lai|see you)\b")


def _station_reading_near(latitude, longitude):
    """Số đo mới nhất của trạm gần vị trí (trạm thật trước); None nếu không có hay không đọc được."""
    try:
        try:
            from .weather import nearby_station_reading
        except ImportError:
            from weather import nearby_station_reading
        return nearby_station_reading(latitude, longitude)
    except Exception:  # ngoài request Flask, MySQL lỗi...: coi như không có số liệu
        return None


def _dust_calibrated():
    return os.getenv("DUST_CALIBRATED", "0").strip().lower() in ("1", "true", "yes")


def _weather_facts(plain, context):
    """Số liệu thật cho câu hỏi thời tiết/nóng/bụi (và lời chúc khi tạm biệt); None nếu câu không hỏi về thời tiết."""
    if not _WEATHER_TALK.search(plain):
        return None
    reading = None
    location = context.get("location") if isinstance(context, dict) else None
    point = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", location or "") \
        if isinstance(location, str) else None
    if point:
        found = _station_reading_near(float(point.group(1)), float(point.group(2)))
        if isinstance(found, dict):
            reading = {
                "ten": found.get("station_name") or station_label(found.get("station_id")),
                "mo_phong": bool(found.get("simulated")), "cach_km": found.get("distance_km"),
                "do_luc": found.get("measured_at"), "nhiet_do": found.get("temperature"),
                "do_am": found.get("humidity"), "chi_so": found.get("heat_index"),
                "mua": found.get("rain_detected"), "bui": found.get("dust_ug_m3"),
            }
    else:
        stations = [st for st in (context or {}).get("stations") or [] if isinstance(st, dict)
                    and st.get("online") is not False and (_is_number(st.get("temperature"))
                                                           or _is_number(st.get("heat_index")))] \
            if isinstance(context, dict) else []
        if stations:
            far = float("inf")
            best = min(stations, key=lambda st: (is_simulated(st.get("id")),
                                                 st["distance_km"] if _is_number(st.get("distance_km")) else far))
            reading = {
                "ten": station_label(best.get("id")), "mo_phong": bool(is_simulated(best.get("id"))),
                "cach_km": best.get("distance_km"), "nhiet_do": best.get("temperature"),
                "do_am": best.get("humidity"), "chi_so": best.get("heat_index"),
            }
    if not reading:
        return {"khong_co_du_lieu": True}
    facts = {"ten_tram": reading["ten"], "nguon": "trạm mô phỏng" if reading["mo_phong"] else "trạm đo thật"}
    if _is_number(reading.get("cach_km")):
        facts["cach_km"] = round(float(reading["cach_km"]), 1)
    measured = reading.get("do_luc")
    if isinstance(measured, str):
        try:
            facts["do_luc"] = datetime.fromisoformat(measured).astimezone(VIETNAM_TZ).strftime("%H:%M")
        except ValueError:
            pass
    for key, source in (("nhiet_do", "nhiet_do"), ("do_am", "do_am"), ("chi_so_nong_buc", "chi_so")):
        if _is_number(reading.get(source)):
            facts[key] = round(float(reading[source]), 1)
    if "chi_so_nong_buc" in facts:
        facts["muc"] = heat_levels.level_for(facts["chi_so_nong_buc"])["label"]
    if isinstance(reading.get("mua"), bool):
        facts["mua"] = "có mưa" if reading["mua"] else "không mưa"
    if _is_number(reading.get("bui")):
        facts["bui_ug_m3"] = round(float(reading["bui"]), 1)
        facts["bui_chua_hieu_chuan"] = not _dust_calibrated()
    return facts


def _context_text(context, now=None, with_history=True):
    safe = {"gio_hien_tai": _vn_now(now).strftime("%Y-%m-%d %H:%M")}
    if not isinstance(context, dict):
        return json.dumps(safe, ensure_ascii=False)
    if isinstance(context.get("tab"), str):
        safe["tab_dang_mo"] = context["tab"][:20]
    if isinstance(context.get("location"), str):
        safe["vi_tri_nguoi_dung"] = context["location"][:80]
    stations = context.get("stations")
    if isinstance(stations, list):
        rows = []
        for st in stations[:12]:
            if isinstance(st, dict):
                row = {k: st.get(k) for k in ("id", "temperature", "humidity", "heat_index", "online", "distance_km",
                                              "age_min") if k in st}
                # Tên đọc cho người dùng: "Trạm 15", không đọc mã mạch "ESP32_15";
                # trạm ảo là "Trạm mô phỏng 15" và được đánh dấu để Claude không gọi là trạm thật.
                row["ten"] = station_label(st.get("id"))
                if is_simulated(st.get("id")):
                    row["mo_phong"] = True
                rows.append(row)
        safe["tram_do"] = rows
    dialog = _dialog_context(context)
    if dialog["awaiting"]:
        safe["awaiting"] = dialog["awaiting"]
    if dialog["trip"]:
        safe["chuyen_cho"] = dialog["trip"]
    if dialog["last_place"]:
        safe["noi_vua_nhac"] = dialog["last_place"]
    for key, fields in (("nav", ("destination", "remaining_km", "remaining_min", "next", "next_m", "rain_note",
                                 "heat_ahead", "off_route")),
                        ("route", ("destination", "distance_km", "duration_min", "rain_note", "peak_heat"))):
        data = dialog[key]
        if data:
            safe[key] = {
                f: (_ctx_text(data, f) if isinstance(data.get(f), str) else
                    data.get(f) if isinstance(data.get(f), bool) else _finite(data, f))
                for f in fields if f in data
            }
    facts = context.get("weather_facts")
    if isinstance(facts, dict):
        safe["so_lieu_thoi_tiet"] = facts
    history = context.get("history") if with_history else None
    if isinstance(history, list):
        turns = [
            {"role": t["role"], "text": " ".join(t["text"].split())[:200]}
            for t in history[-8:]
            if isinstance(t, dict) and t.get("role") in ("user", "assistant") and isinstance(t.get("text"), str)
        ]
        if turns:
            safe["history"] = turns
    return json.dumps(safe, ensure_ascii=False)


def parse_claude(text, context=None):
    """Gọi Claude với đầu ra JSON theo schema; trả về None nếu không dùng được."""
    client = _get_client()
    if client is None:
        return None
    model = os.getenv("ASSISTANT_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    content = f"Câu nói: {text}"
    ctx = _context_text(context)
    if ctx:
        content += f"\nNgữ cảnh app (JSON): {ctx}"
    params = dict(
        model=model,
        max_tokens=2048,
        # Lời dặn và câu mẫu giống nhau mọi lần: lưu cache, các lần sau đọc lại rẻ và nhanh hơn.
        system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": content}],
        # effort thấp: lệnh ngắn, cần phản hồi nhanh.
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
    )
    try:
        if model in FALLBACK_MODELS:
            response = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **params
            )
        else:
            response = client.messages.create(**params)
    except anthropic.AuthenticationError:
        _log.warning("Trợ lý: khóa Claude API không hợp lệ, dùng bộ luật.")
        return None
    except anthropic.RateLimitError:
        _log.warning("Trợ lý: Claude API đang giới hạn tần suất, dùng bộ luật.")
        return None
    except anthropic.APIStatusError as error:
        _log.warning("Trợ lý: Claude API lỗi %s, dùng bộ luật.", error.status_code)
        return None
    except anthropic.APIConnectionError:
        _log.warning("Trợ lý: không kết nối được Claude API, dùng bộ luật.")
        return None
    except Exception:  # lỗi lạ của SDK: không để trợ lý hỏng, dùng bộ luật
        _log.exception("Trợ lý: gọi Claude API lỗi, dùng bộ luật.")
        return None
    if getattr(response, "stop_reason", None) != "end_turn":
        return None
    raw = next((b.text for b in response.content if getattr(b, "type", "") == "text"), "")
    try:
        data = json.loads(raw)
    except ValueError:
        _log.info("Trợ lý: Claude trả JSON hỏng, dùng bộ luật.")
        return None
    return _validated(data)


def gemini_enabled():
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def ai_provider():
    """Mô hình trợ lý đang dùng: "gemini", "claude" hoặc None (chỉ bộ luật).

    ASSISTANT_AI=0 tắt hẳn mô hình. ASSISTANT_PROVIDER = auto | gemini | claude | rules;
    auto ưu tiên Gemini khi có GEMINI_API_KEY, không thì Claude khi có khóa Claude.
    """
    if os.getenv("ASSISTANT_AI", "auto").strip().lower() in ("0", "false", "no"):
        return None
    choice = os.getenv("ASSISTANT_PROVIDER", "auto").strip().lower() or "auto"
    if choice == "rules":
        return None
    if choice in ("auto", "gemini") and gemini_enabled():
        return "gemini"
    if choice in ("auto", "claude") and claude_enabled():
        return "claude"
    return None


# Kiểu khai báo schema đầu ra cho Gemini: "json_schema" (generationConfig.responseJsonSchema) hoặc
# "response_format" (generationConfig.responseFormat). Gặp 400 "Unknown name" thì đổi kiểu một lần và nhớ lại.
_gemini_body_style = None
_GEMINI_STYLES = ("json_schema", "response_format")
_gemini_cooldown_until = 0.0


def _gemini_temperature():
    try:
        value = float(os.getenv("GEMINI_TEMPERATURE", "").strip() or DEFAULT_GEMINI_TEMPERATURE)
    except ValueError:
        value = DEFAULT_GEMINI_TEMPERATURE
    return min(max(value, 0.0), 2.0)


def _gemini_max_output_tokens():
    try:
        value = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "").strip() or DEFAULT_GEMINI_MAX_OUTPUT_TOKENS)
    except ValueError:
        value = DEFAULT_GEMINI_MAX_OUTPUT_TOKENS
    return min(max(value, 64), 1024)


def _gemini_429_cooldown():
    try:
        value = float(os.getenv("GEMINI_429_COOLDOWN_S", "").strip() or DEFAULT_GEMINI_429_COOLDOWN_S)
    except ValueError:
        value = DEFAULT_GEMINI_429_COOLDOWN_S
    return max(0.0, value)


def _gemini_body(content, style, prior=()):
    config = {"temperature": _gemini_temperature(), "maxOutputTokens": _gemini_max_output_tokens()}
    if style == "response_format":
        config["responseFormat"] = {"text": {"mimeType": "application/json", "schema": OUTPUT_SCHEMA}}
    else:
        config["responseMimeType"] = "application/json"
        config["responseJsonSchema"] = OUTPUT_SCHEMA
    return {
        # Lời dặn + 78 câu mẫu giống hệt Claude nhận: nghiệp vụ dạy bằng ví dụ, không fine-tune.
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        # Câu mẫu hội thoại + các lượt đã nói trong phiên + câu hiện tại: mô hình nhớ ngữ cảnh, giữ giọng.
        "contents": _chat_contents(prior, content),
        "generationConfig": config,
    }


def _gemini_post(url, body, key, timeout):
    """Gửi yêu cầu tới Gemini API; khóa đi trong header, không nằm trên URL (không lọt vào log)."""
    request = Request(url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
                      headers={"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(2):
        try:
            with urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            # 503/500: máy chủ Gemini quá tải trong chốc lát (hay gặp ban đêm), thử lại một lần.
            if attempt or error.code not in (500, 503):
                raise
            time.sleep(0.8)
        except (URLError, ConnectionError, OSError):
            if attempt:  # mạng chập chờn: thử lại một lần rồi mới dùng bộ luật
                raise
            time.sleep(0.5)


def _gemini_text(data):
    """Lấy chữ JSON Gemini trả về; None nếu bị chặn, bị cắt hay rỗng."""
    if not isinstance(data, dict) or (data.get("promptFeedback") or {}).get("blockReason"):
        return None
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
        return None
    first = candidates[0]
    if first.get("finishReason") not in (None, "STOP"):
        return None
    parts = (first.get("content") or {}).get("parts")
    if not isinstance(parts, list):
        return None
    text = "".join(p.get("text", "") for p in parts
                   if isinstance(p, dict) and not p.get("thought") and isinstance(p.get("text"), str))
    return text or None


def parse_gemini(text, context=None, now=None, prior=None):
    """Gọi Gemini với đầu ra JSON theo schema; trả về None nếu không dùng được (bộ luật làm thay)."""
    global _gemini_body_style, _gemini_cooldown_until
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    if time.monotonic() < _gemini_cooldown_until:
        return None
    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    url = GEMINI_URL.format(model=model)
    content = f"Câu nói: {text}"
    if prior is None:
        prior = _history_turns(context.get("history") if isinstance(context, dict) else None)
    # Lịch sử đã nằm trong các lượt chat, không lặp lại trong JSON ngữ cảnh.
    ctx = _context_text(context, now, with_history=False)
    if ctx:
        content += f"\nNgữ cảnh app (JSON): {ctx}"
    styles = [_gemini_body_style] if _gemini_body_style else list(_GEMINI_STYLES)
    data = None
    for index, style in enumerate(styles):
        try:
            data = _gemini_post(url, _gemini_body(content, style, prior), key, GEMINI_TIMEOUT_S)
            _gemini_body_style = style
            break
        except HTTPError as error:
            detail = ""
            try:
                detail = error.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            if error.code == 400 and "Unknown name" in detail and index + 1 < len(styles):
                continue  # API chưa nhận kiểu khai báo schema này: thử kiểu kia
            if error.code == 429:
                cooldown = _gemini_429_cooldown()
                if cooldown > 0:
                    _gemini_cooldown_until = time.monotonic() + cooldown
                _log.warning("Trợ lý: Gemini hết hạn mức (429), tạm nghỉ %.0fs và dùng bộ luật.", cooldown)
            elif error.code in (401, 403):
                _log.warning("Trợ lý: khóa Gemini không hợp lệ hoặc không có quyền (%s), dùng bộ luật.", error.code)
            else:
                _log.warning("Trợ lý: Gemini API lỗi %s, dùng bộ luật.", error.code)
            return None
        except (URLError, TimeoutError, OSError) as error:
            reason = getattr(error, "reason", error)
            _log.warning("Trợ lý: không kết nối được Gemini API (%s: %s), dùng bộ luật.",
                         type(error).__name__, str(reason)[:160])
            return None
        except Exception:  # phản hồi lạ: không để trợ lý hỏng
            _log.exception("Trợ lý: gọi Gemini API lỗi, dùng bộ luật.")
            return None
    raw = _gemini_text(data)
    if raw is None:
        _log.info("Trợ lý: Gemini không trả kết quả dùng được, dùng bộ luật.")
        return None
    try:
        parsed = json.loads(raw)
    except ValueError:
        _log.info("Trợ lý: Gemini trả JSON hỏng, dùng bộ luật.")
        return None
    return _validated(parsed)


_GARBLED_TEXT = re.compile(r"&#[0-9a-fA-FxX]+;?|&(?:amp|lt|gt|quot|apos|nbsp);|\ufffd")
_VI_DIACRITICS = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)


def _validated(data):
    if not isinstance(data, dict) or data.get("action") not in ACTIONS:
        return None
    result = _action(
        data["action"], str(data.get("reply") or "").strip()[:400],
        origin=str(data.get("origin") or "").strip()[:120],
        destination=str(data.get("destination") or "").strip()[:120],
        place=str(data.get("place") or "").strip()[:120],
        tab=data.get("tab") if data.get("tab") in TABS else "none",
        awaiting=data.get("awaiting") if data.get("awaiting") in AWAITING else "",
    )
    for field in ("reply", "origin", "destination", "place"):
        if _GARBLED_TEXT.search(result[field]):
            _log.warning("Trợ lý: mô hình trả chuỗi lỗi mã hóa (%s), dùng bộ luật.", field)
            return None
    depart = data.get("depart_minutes")
    depart = int(depart) if _is_number(depart) else 0
    if result["action"] == "rain_route" and not result["destination"]:
        return None
    if result["action"] == "rain_route":
        if depart > MAX_DEPART_MINUTES:
            # Claude lỡ chọn giờ quá 5 giờ dự báo: hỏi lại giờ như bộ luật.
            return _trip(result["origin"], result["destination"], _is_english(_plain(result["reply"]), result["reply"]),
                         depart, _vn_now())
        result["depart_minutes"] = max(0, depart)
    if result["action"] == "open_tab" and result["tab"] == "none":
        return None
    return result


def _assistant_rate_limit():
    try:
        value = int(os.getenv("ASSISTANT_RATE_LIMIT", "").strip() or DEFAULT_ASSISTANT_RATE_LIMIT)
    except ValueError:
        value = DEFAULT_ASSISTANT_RATE_LIMIT
    return max(1, value)


def _rate_limited(key, limit=None, window=60.0):
    if limit is None:
        limit = _assistant_rate_limit()
    now = time.monotonic()
    with _hits_lock:
        hits = _hits[key]
        while hits and now - hits[0] > window:
            hits.popleft()
        if len(hits) >= limit:
            return True
        hits.append(now)
        return False


# Chữ cho thấy người dùng muốn đi/tìm đường hoặc hỏi thời tiết.
_STATES_INTENT = re.compile(
    r"\b(tim|duong|chi duong|dan duong|di|den|toi|ve|qua|sang|ra|chay|cho (minh|toi|em)|route|go|get|take|"
    r"navigate|directions?|way|drive|walk|ride|thoi tiet|nhiet do|do am|mua|nang|nong|lanh|ret|gio|troi|uv|bui|"
    r"du bao|weather|rain|sunny|hot|cold|temperature|forecast|humid|xem|kiem tra|check|show|open|mo)\b")


_TAB_WORDS = re.compile(
    r"\b(ban do|map|tram|canh bao|thong bao|alerts?|notifications?|cai dat|settings?|thiet lap|"
    r"thoi tiet|weather|trang chu|home|man hinh|tab|giao dien|ngon ngu|che do|may chu|server|"
    r"sang|toi|theme|dark|light|tieng anh|tieng viet|english|vietnamese|language|dia chi|url|"
    r"tai khoan|dang nhap|dang ky|account)\b")
_LOCATE_WORDS = re.compile(r"\b(o dau|vi tri|dinh vi|where am i|location|locate|tim toi|tim minh)\b")
_SAID_STATION = re.compile(r"(?:trạm|tram|station)\s+(?:số\s+|so\s+)?0*(\d{1,3})\b", re.I)
_SAID_READING = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:độ|°|%|phần trăm|percent|degrees)", re.I)
_REPLY_ABOUT_WEATHER = re.compile(r"\b(nhiet do|do am|chi so|nong buc|tram|troi|ngoai troi|hom nay|bay gio|"
                                  r"luc nay|temperature|humidity|heat|station|outside|today)\b")
# Ngưỡng chỉ số nóng bức trợ lý được nói (không phải số đo).
_KNOWN_NUMBERS = {27.0, 32.0, 38.0, 41.0, 54.0}


def _numbers_in(value, out):
    if isinstance(value, dict):
        for v in value.values():
            _numbers_in(v, out)
    elif isinstance(value, list):
        for v in value:
            _numbers_in(v, out)
    elif _is_number(value) and not isinstance(value, bool):
        out.add(round(float(value), 1))
    return out


def _enforce(result, rules, plain, context, text=""):
    """Mô hình chỉ đề xuất thao tác; backend quyết định có được làm không. Không đạt thì dùng bộ luật."""
    ctx = _dialog_context(context)
    action, asked = result["action"], ctx["awaiting"]
    # Mô hình từ chối nhầm chức năng Cài đặt có thật trong app (giao diện, ngôn ngữ, máy chủ): dùng bộ luật mở Cài đặt.
    if action == "answer" and rules["action"] == "open_tab" and rules["tab"] == "settings" \
            and re.search(r"\b(chi dieu khien duoc|ngoai pham vi|only control|outside what i can)\b",
                          _plain(result["reply"])):
        return None
    allowed = True
    if action == "nav_start":
        allowed = bool(ctx["route"]) and not ctx["nav"] and (asked == "confirm_nav" or re.search(_NAV_START, plain))
    elif action == "nav_stop":
        allowed = bool(ctx["nav"])
    elif action == "reroute":
        allowed = bool(ctx["nav"] or ctx["route"])
    elif action == "open_tab":
        allowed = result["tab"] != "none" and bool(_TAB_WORDS.search(plain))
    elif action == "locate_me":
        allowed = bool(_LOCATE_WORDS.search(plain))
    elif action == "rain_route":
        allowed = bool(result["destination"]) and _plain(result["destination"]) != _plain(result["origin"]) \
            and (bool(asked) or bool(_STATES_INTENT.search(plain)))
    elif action == "weather_at":
        allowed = bool(asked) or bool(_STATES_INTENT.search(plain))
    if not allowed:
        return None
    # Hỏi lại nơi đến ("Bạn muốn đi đến đâu?"): chưa có nơi đến, xóa slot thừa để không làm lệch last_place.
    if result["awaiting"] == "destination":
        result["origin"] = ""
        result["destination"] = ""
    # Câu hỏi lại phải nhớ được nơi đang hỏi; hỏi bắt đầu dẫn đường phải có tuyến.
    if result["awaiting"] in ("intent", "confirm_route", "plan_time", "confirm_origin", "departure", "origin") \
            and not result["destination"]:
        result["awaiting"] = ""
    if result["awaiting"] == "confirm_nav" and not ctx["route"]:
        result["awaiting"] = ""
    # Không đọc mã thiết bị, không nhắc trạm không có, không bịa số đo, không đổi sai ngôn ngữ người dùng nói.
    reply = re.sub(r"ESP32[\s_-]*0*(\d+)", lambda m: f"trạm {m.group(1).zfill(2)}", result["reply"], flags=re.I)
    reply = re.sub(r"\b([Tt])hối tiết\b", r"\1hời tiết", reply)  # mô hình đôi khi gõ nhầm, đọc lên rất khó nghe
    if reply:
        user_english = _is_english(plain, str(text or ""))
        if not user_english and _is_english(_plain(reply), reply):
            return None
        if user_english and _VI_DIACRITICS.search(reply):
            return None
    stations = [st for st in (context or {}).get("stations") or [] if isinstance(st, dict)] \
        if isinstance(context, dict) else []
    known = {int(station_number(str(st.get("id")))) for st in stations
             if station_number(str(st.get("id"))).isdigit()}
    facts = context.get("weather_facts") if isinstance(context, dict) else None
    if isinstance(facts, dict):  # trạm máy chủ lấy số liệu (so_lieu_thoi_tiet) cũng được nhắc tới
        known |= {int(n) for n in _SAID_STATION.findall(str(facts.get("ten_tram") or ""))}
    if any(int(n) not in known for n in _SAID_STATION.findall(reply)):
        return None
    # Soát số đo bịa chỉ khi câu trả lời nói về thời tiết/trạm ("nước sôi ở 100 độ" không phải số đo).
    weather_talk = _REPLY_ABOUT_WEATHER.search(_plain(reply)) or _WEATHER_TALK.search(plain)
    numbers = _numbers_in(json.loads(_context_text(context)), set()) | _KNOWN_NUMBERS
    for said in _SAID_READING.findall(reply) if weather_talk else ():
        if round(float(said.replace(",", ".")), 1) not in numbers:
            return None
    result["reply"] = reply
    return result


def _examples_text():
    """Câu mẫu nghiệp vụ (assistant_examples.py) viết thành ví dụ cho Claude, đúng dạng Claude nhận."""
    now = datetime(*EXAMPLE_TIME, tzinfo=VIETNAM_TZ)
    lines = ["", "", f"Ví dụ (giờ hiện tại {now:%H:%M}). Kết quả chỉ ghi các trường có giá trị; trường còn lại "
             "để \"\" (\"tab\" để \"none\", \"depart_minutes\" để 0):"]
    group = None
    for name, text, context, want in EXAMPLES:
        if name != group:
            lines.append(f"# {name}")
            group = name
        lines.append(f"Câu nói: {text}")
        ctx = json.loads(_context_text(context, now))
        ctx.pop("gio_hien_tai", None)
        if ctx:
            lines.append(f"Ngữ cảnh: {json.dumps(ctx, ensure_ascii=False)}")
        lines.append(f"Kết quả: {json.dumps(want, ensure_ascii=False)}")
    return "\n".join(lines)


SYSTEM_PROMPT += _examples_text()


# Nhờ bật/nhận cảnh báo qua Zalo/Telegram: việc này cần tài khoản (NGHIEP_VU_TRO_LY.md), trợ lý
# không tự kết nối mà mở Cài đặt; chưa đăng nhập thì nói rõ cần đăng nhập. App gửi context.signed_in.
_NOTIFY_CHANNEL = re.compile(
    r"\b(canh bao|thong bao|nhan tin|alerts?|notifications?|warnings?)\b.*\b(zalo|telegram)\b|"
    r"\b(zalo|telegram)\b.*\b(canh bao|thong bao|alerts?|notifications?|warnings?)\b")


def _notify_request(plain, text, context):
    match = _NOTIFY_CHANNEL.search(plain)
    if not match:
        return None
    channel = "Telegram" if "telegram" in match.group(0) else "Zalo"
    english = _is_english(plain, text)
    signed_in = isinstance(context, dict) and context.get("signed_in") is True
    if signed_in:
        reply = _say(f"Opening Settings. Tap Connect {channel} in the Zalo / Telegram alerts card.",
                     f"Mình mở Cài đặt. Bạn bấm Kết nối {channel} ở thẻ Cảnh báo qua Zalo / Telegram nhé.", english)
    else:
        reply = _say(f"Getting alerts on {channel} requires a HeatWatch account. Opening Settings: sign in or "
                     f"register with your phone number, then tap Connect {channel}.",
                     f"Nhận cảnh báo qua {channel} cần đăng nhập tài khoản HeatWatch. Mình mở Cài đặt: bạn đăng "
                     f"nhập hoặc đăng ký bằng số điện thoại, rồi bấm Kết nối {channel} nhé.", english)
    result = _action("open_tab", reply, tab="settings")
    result["source"] = "rules"
    return result


def interpret(text, context=None, now=None, session_id=None):
    """Hiểu một câu nói. [session_id]: mã phiên chat của cuộc trò chuyện (app tạo một lần, gửi kèm mỗi câu)."""
    plain = _plain(unicodedata.normalize("NFKC", str(text or "")))
    context = dict(context) if isinstance(context, dict) else {}
    context.pop("weather_facts", None)  # chỉ máy chủ được đặt số liệu này
    facts = _weather_facts(plain, context)
    if facts is not None:
        context["weather_facts"] = facts
    session = chat_session(session_id, context.get("history")) \
        if isinstance(session_id, str) and SESSION_RE.match(session_id) else None
    prior = list(session.turns) if session else None
    result = _interpret(text, plain, context, now, prior)
    if session:
        session.add(" ".join(str(text or "").split())[:MAX_TEXT], result)
    return result


def _interpret(text, plain, context, now, prior):
    # Chỉ câu gây hại (mức 3) bị bộ luật từ chối ngay; câu đời thường để mô hình trả lời.
    notify = _notify_request(plain, text, context)
    if notify:
        return notify
    clock = _time_date_answer(plain, _is_english(plain, text), _vn_now(now))
    if clock:
        clock["source"] = "rules"
        return clock
    awaiting = context.get("awaiting") if isinstance(context, dict) else None
    # Chỉ chặn trước mô hình nhóm gây hại (mức 3). Câu đời thường, kiến thức chung để Gemini trả lời tự nhiên.
    refusal = _harmful(plain, text, _is_english(plain, text))
    if refusal:
        refusal["source"] = "rules"
        return refusal
    rules = parse_rules(text, context, now=now)
    rules["source"] = "rules"
    if not re.search(r"[^\W\d_]", str(text or "")):
        return rules  # chỉ ký hiệu, emoji hoặc số: hỏi nói lại ngay, không tốn lượt gọi mô hình
    if rules["awaiting"] in _ASK_BACK and not _CHATTY.search(plain):
        return rules  # chỉ có tên nơi, chưa rõ ý: hỏi lại, không để mô hình đoán
    if awaiting in _ASK_BACK and (rules["action"] in ("rain_route", "weather_at") or _DECLINE.fullmatch(plain)):
        return rules  # trả lời đúng câu trợ lý vừa hỏi lại
    provider = ai_provider()
    if provider == "gemini":
        result = parse_gemini(text, context, now, prior)
    elif provider == "claude":
        result = parse_claude(text, context)
    else:
        result = None
    if result is not None:
        checked = _enforce(result, rules, plain, context, text=text)
        if checked is None:
            # Mô hình đề xuất việc không đủ điều kiện (đoán từ tên nơi, dẫn đường khi chưa có tuyến, nhắc trạm
            # hay số đo không có...): không làm, dùng bộ luật.
            _log.info("Trợ lý: bỏ đề xuất %s của %s, dùng bộ luật.", result["action"], provider)
            return rules
        checked["source"] = provider
        return checked
    return rules


@bp.post("/api/assistant")
def assistant():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    raw = body.get("text")
    if raw is not None and not isinstance(raw, str):
        return jsonify({"error": "Câu nói phải là chữ."}), 400
    text = " ".join(unicodedata.normalize("NFKC", raw or "").split())
    if not text:
        return jsonify({"error": "Chưa nghe thấy câu nói."}), 400
    if len(text) > MAX_TEXT:
        return jsonify({"error": "Câu nói quá dài."}), 400
    if _rate_limited(request.remote_addr or "?"):
        return jsonify({"error": "Bạn hỏi nhanh quá, đợi một chút rồi thử lại."}), 429
    session = body.get("session")
    return jsonify(interpret(text, body.get("context"), session_id=session if isinstance(session, str) else None))


@bp.get("/api/assistant/status")
def assistant_status():
    provider = ai_provider()
    return jsonify({"ai": provider is not None, "provider": provider or "rules"})
