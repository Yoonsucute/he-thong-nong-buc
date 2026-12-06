"""Trợ lý giọng nói: đổi một câu nói tiếng Việt thành một thao tác của app.

App gửi câu đã nhận dạng tới POST /api/assistant; máy chủ trả về một thao tác
(tìm đường tránh mưa, xem thời tiết một nơi, mở tab, định vị) kèm câu trả lời
ngắn để app đọc lên. Có khóa Claude API thì dùng Claude để hiểu câu nói tự do
và trả lời câu hỏi; không có khóa hoặc Claude lỗi thì dùng bộ luật tiếng Việt
bên dưới nên tính năng vẫn chạy.
"""
from collections import defaultdict, deque
import json
import math
import os
import re
import threading
import time
import unicodedata

from flask import Blueprint, current_app, jsonify, request

try:
    import anthropic
except ImportError:  # SDK chưa cài: chỉ dùng bộ luật.
    anthropic = None

bp = Blueprint("voice_assistant", __name__)

ACTIONS = ("rain_route", "weather_at", "open_tab", "locate_me", "answer")
TABS = ("weather", "map", "alerts", "settings", "none")
MAX_TEXT = 300
# Model mặc định theo khuyến nghị; đặt ASSISTANT_MODEL=claude-haiku-5-5 nếu muốn nhanh, rẻ hơn.
DEFAULT_MODEL = "claude-opus-5-5"
# Các model nhận tham số fallbacks="default" (tự chuyển model khi bị từ chối).
FALLBACK_MODELS = ("claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-fable-5-2", "claude-sonnet-5-5")

SYSTEM_PROMPT = """Bạn là trợ lý giọng nói của HeatWatch, app theo dõi nóng bức ở Việt Nam \
(trạm đo nhiệt độ, độ ẩm, chỉ số nóng bức, UV, mưa; bản đồ trạm; tìm đường tránh mưa và nắng nóng).
Người dùng nói một câu; bạn chọn đúng MỘT thao tác để app tự làm, và viết một câu trả lời ngắn để app đọc lên.

Thao tác (trường "action"):
- "rain_route": tìm đường tránh mưa/nóng. "destination" = nơi đến, giữ nguyên tên địa điểm người dùng nói \
(thêm tỉnh/thành nếu họ nói). "origin" = nơi đi; để "" nếu là vị trí hiện tại ("từ đây", "từ chỗ tôi", hoặc không nói).
- "weather_at": xem thời tiết, nhiệt độ, UV, mưa ở một nơi. "place" = tên nơi đó; để "" nếu là chỗ người dùng đang đứng.
- "open_tab": mở tab "weather", "map", "alerts" (cảnh báo) hoặc "settings" (cài đặt) qua trường "tab".
- "locate_me": định vị người dùng trên bản đồ.
- "answer": câu hỏi hoặc trò chuyện không cần thao tác. Trả lời ngắn trong "reply", dựa vào số đo trong ngữ cảnh nếu có; \
không bịa số đo.

Quy tắc:
- "reply" bằng tiếng Việt, tối đa 2 câu, tự nhiên để đọc thành tiếng, không dùng ký hiệu markdown.
- Trường không dùng thì để "" (với "tab" thì để "none").
- Nếu câu nói không rõ nơi đến khi tìm đường, chọn "answer" và hỏi lại nơi đến."""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": list(ACTIONS)},
        "origin": {"type": "string"},
        "destination": {"type": "string"},
        "place": {"type": "string"},
        "tab": {"type": "string", "enum": list(TABS)},
        "reply": {"type": "string"},
    },
    "required": ["action", "origin", "destination", "place", "tab", "reply"],
    "additionalProperties": False,
}

_client = None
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
_LEAD_ACCENTED = r"^(?:(?:ờ|ừ|ừm|à|ê|ơi|ồ|này|nè|dạ|vâng|ừ thì)[\s,]+)+"

# Đuôi câu không thuộc tên địa điểm (dò trên chữ không dấu).
_TAILS = [
    r"\s+(thi\s+)?(nen\s+)?(di\s+)?(duong|loi|huong|tuyen)\s+nao\b.*$",
    r"\s+(co\s+)?(bi\s+)?(mua|nang|nong|ket xe|tac duong|ngap|ngap nuoc)\s+(khong|ko|k|chua|ha)\b.*$",
    r"\s+((ma|nhung|de|va)\s+)?(it|khong|bot|tranh|ne)\s+(mua|nang|nong)\b.*$",
    r"\s+(roi|sau do|xong roi|xong)\s+(ve|di|den|toi|quay)\b.*$",
    r"\s+(va\s+)?(muon|can|dinh|se|phai|chuan bi|sap)(\s+(di|den|toi|ve|qua|sang))?$",
    r"\s+(mat|het|di)\s+bao\s+(lau|xa)\b.*$",
    r"\s+bao\s+(xa|lau)\b.*$",
    r"\s+(co\s+)?(xa|gan)\s+(khong|ko|k)\b.*$",
    r"\s+(luc|vao luc|vao|khoang)\s+\d.*$",
    r"\s+\d{1,2}\s*(gio|h|g)(\s*\d{1,2})?(\s+(sang|trua|chieu|toi|dem))?\b.*$",
    r"\s+(ngay\s+)?(bay gio|luc nay|hom nay|ngay mai|chieu nay|toi nay|sang nay|sang mai|"
    r"chieu mai|toi mai|trua nay|trua mai|ngay)$",
    r"\s+(bang|di bang|di|voi|tren)\s+(xe may|xe hon da|xe hoi|xe o to|o to|oto|xe dap|xe buyt|xe bus|"
    r"di bo|taxi|grab|xe)\b.*$",
    r"\s+(giup|cho|ho)\s+(toi|minh|em|anh|chi|tui|tao)(\s+voi)?(\s+nhe| nha)?$",
    r"\s+(nhe|nha|nhe ban|di|voi|ha|nhi|nghe|duoc khong|dc khong|duoc ko|dc ko|thi sao|the nao|ra sao|"
    r"nao|khong|ko|giup|giup voi|please|now|today)$",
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
        for tail in _TAILS:
            text = _strip(_sub_plain(text, tail))
        if text == before:
            break
    return text[:_MAX_FIELD]


def _action(action, reply, *, origin="", destination="", place="", tab="none"):
    return {
        "action": action, "origin": origin[:_MAX_FIELD], "destination": destination[:_MAX_FIELD],
        "place": place[:_MAX_FIELD], "tab": tab, "reply": reply,
    }


def _is_english(plain, original):
    if not original.isascii():
        return False
    return bool(re.search(
        r"\b(the|to|in|at|is|it|what|whats|where|how|show|open|find|route|directions?|navigate|"
        r"weather|hello|thanks?|thank you|map|alerts?|settings?|raining|temperature|from|me|my)\b",
        plain,
    ))


def _say(en, vi, english):
    return en if english else vi


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _num(value):
    return f"{value:.1f}".replace(".", ",") if _is_number(value) else "?"


def _station_answer(plain, context, english):
    """Trả lời câu hỏi về trạm đo bằng số đo app gửi kèm; None nếu không phải câu hỏi trạm."""
    hottest = re.search(r"\b(tram|cho|noi|khu vuc|diem|dau|where)\s*(nao|is)?\s*(nong|hot)\s*(nhat|test)\b", plain) \
        or re.search(r"\bhottest\b", plain)
    count = re.search(r"\b(bao nhieu|may|how many)\s+(tram|thiet bi|diem do|stations?)\b", plain)
    one = re.search(r"\b(tram|thiet bi|station)\s+(esp32[\s_-]?\d+|[a-z]+[_-]\d+)\b", plain)
    if not (hottest or count or one):
        return None
    stations = []
    if isinstance(context, dict) and isinstance(context.get("stations"), list):
        stations = [s for s in context["stations"][:50] if isinstance(s, dict) and s.get("id")]
    if not stations:
        return _action("answer", _say(
            "I don't have any station readings yet. Open the map to see the stations.",
            "Mình chưa có số đo trạm nào. Bạn mở bản đồ để xem các trạm nhé.", english))
    if count:
        online = sum(1 for s in stations if s.get("online"))
        return _action("answer", _say(
            f"{online} of {len(stations)} stations are online.",
            f"Có {online} trên {len(stations)} trạm đang kết nối.", english))
    if one:
        wanted = re.sub(r"[\s-]", "_", one.group(2)).upper()
        match = next((s for s in stations if str(s["id"]).upper() == wanted), None)
        if match is None:
            return _action("answer", _say(f"I can't find station {wanted}.",
                                          f"Mình không thấy trạm {wanted}.", english))
        return _action("answer", _say(
            f"{match['id']}: {_num(match.get('temperature'))}°C, humidity {_num(match.get('humidity'))}%, "
            f"heat index {_num(match.get('heat_index'))}°C.",
            f"Trạm {match['id']}: nhiệt độ {_num(match.get('temperature'))} độ, độ ẩm "
            f"{_num(match.get('humidity'))} phần trăm, chỉ số nóng bức {_num(match.get('heat_index'))} độ.",
            english))
    ranked = [s for s in stations if _is_number(s.get("heat_index"))]
    if not ranked:
        return _action("answer", _say("No station has a heat index reading yet.",
                                      "Chưa trạm nào có chỉ số nóng bức.", english))
    top = max(ranked, key=lambda s: s["heat_index"])
    return _action("answer", _say(
        f"The hottest station is {str(top['id'])[:40]}, heat index {_num(top['heat_index'])}°C.",
        f"Nóng nhất là trạm {str(top['id'])[:40]}, chỉ số nóng bức {_num(top['heat_index'])} độ.", english))


_ROUTE_INTENT = [
    r"\b(tim|chi|dan|xem|tra|kiem)\s+(duong|lo trinh|tuyen|huong)\b",
    r"\bduong\s+(di|den|toi|ve|ra|sang|qua|tu)\b",
    r"\b(tranh|ne)\s+(mua|nang|nong)\b",
    r"\b(muon|can|phai|se|dinh|sap|chuan bi)\s+(di|den|toi|ve|ra|sang|qua)\b",
    r"\b(duong|loi|tuyen)\s+nao\b.*\s(den|toi|ve|ra|sang|qua)\s+\S",
    r"\b(tu|from)\s+\S.*\s(den|toi|ve|sang|qua|di|ra|to)\s+\S",
    r"\b(route|directions?|navigate|way|take me|get me|go)\b.*\bto\b",
]
_KEYWORD_STRONG = r"(?<!\S)(đến|tới|den|đén)(?=\s+\S)"
_KEYWORD_WEAK = r"(?<!\S)(về|sang|ra|qua|đi|ve|di)(?=\s+\S)"


def _route(original, plain, english):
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
        strong, weak, src_pattern = r"(?<!\S)(to)(?=\s+\S)", r"(?!)", r"(?<!\S)(from)(?=\s+\S)"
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

    dest_plain = _plain(destination)
    if not destination or not re.search(r"\w", destination) or _GENERIC_PLACES.match(dest_plain) \
            or _HERE.match(dest_plain):
        if destination and _GENERIC_PLACES.match(dest_plain) and not re.match(r"^(dau|dau do|do|there)$", dest_plain):
            named = {"lam": "nơi làm việc", "hoc": "trường"}.get(dest_plain, destination)
            return _action("answer", _say(
                f"Which address is {destination}? For example: route to 123 Nguyen Hue, District 1.",
                f"Bạn cho mình địa chỉ cụ thể của {named} nhé, ví dụ: tìm đường đến 123 Nguyễn Huệ, Quận 1.",
                english))
        return _action("answer", _say(
            "Where do you want to go? For example: find a route to Ben Thanh Market.",
            "Bạn muốn đi đến đâu? Ví dụ: tìm đường tránh mưa đến chợ Bến Thành.", english))
    start = origin or _say("your location", "vị trí của bạn", english)
    return _action("rain_route", _say(
        f"Finding a rain-free route from {start} to {destination}.",
        f"Đang tìm đường tránh mưa từ {start} đến {destination}.", english),
        origin=origin, destination=destination)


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
""".split())
# Từ dừng trùng chữ không dấu với địa danh ("Nẵng", "Hà"): khi câu có dấu, chỉ bỏ đúng chữ có dấu này.
_STOP_ACCENTED = {
    "nang": {"nắng"}, "ha": {"hả", "há"}, "mat": {"mát", "mất"}, "lanh": {"lạnh"}, "am": {"ẩm"},
    "gio": {"giờ", "gió"}, "toi": {"tối", "tôi", "tới"}, "lon": {"lớn"}, "nhu": {"như"},
    "do": {"độ", "đó"}, "day": {"đây"}, "het": {"hết"}, "nao": {"nào"}, "khi": {"khi"},
    "tram": {"trạm"}, "gan": {"gần"}, "duong": {"đường"}, "co": {"có"}, "mua": {"mưa", "mua"},
}


def _weather_place(original, plain, english):
    lower = original.lower()
    at = re.search(r"(?:^|\s)(ở|tại|o|tai|in|at)\s+(?=\S)", lower if not original.isascii() else plain)
    if at and (original.isascii() or at.group(1) in ("ở", "tại")):
        rest = original[at.end():]
        cut = re.search(
            r"\s(troi|co\s|thoi tiet|nhiet do|bao nhieu|hom nay|ngay mai|bay gio|luc nay|the nao|ra sao|"
            r"mua|nang|nong|lanh|khong|ko|today|tomorrow|now|right now)\b",
            " " + _plain(rest),
        )
        place = _clean_place(rest[: cut.start()] if cut else rest)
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


def parse_rules(text, context=None):
    """Hiểu các câu lệnh thường gặp mà không cần mạng."""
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

    if not re.search(r"[^\W\d_]", original):  # rỗng, chỉ số, chỉ ký hiệu
        return _action("answer", _say(
            "I didn't catch that. Please say it again.",
            "Mình chưa nghe rõ, bạn nói lại nhé.", english))
    if re.fullmatch(r"(thoi|thoi khoi|khoi|khoi can|huy|huy bo|dung|dung lai|tat|tat di|bo qua|"
                    r"khong can( nua| dau)?|thoi khong can( nua)?|cancel|stop|never mind)"
                    r"( di| nhe| nha| a| thoi)?", plain):
        return _action("answer", _say("Okay, cancelled.", "Được rồi, mình dừng nhé.", english))
    if re.fullmatch(r"(ok|okay|oke|oki|u|um|uh|da|vang|duoc|duoc roi|roi|biet roi|hieu roi|yes|yeah|sure|got it)"
                    r"( nhe| nha| a| roi)?", plain):
        return _action("answer", _say("Okay. Tell me whenever you need something.",
                                      "Vâng, bạn cần gì cứ nói nhé.", english))
    if re.search(r"\b(cam on|thank)", plain):
        return _action("answer", _say("You're welcome!", "Không có gì, bạn cần gì cứ nói nhé.", english))
    help_text = _say(
        "You can say: find a route to Ben Thanh Market, weather in Da Lat, open alerts, or where am I.",
        "Bạn có thể nói: tìm đường tránh mưa đến chợ Bến Thành, thời tiết ở Đà Lạt, "
        "mở cảnh báo, hoặc tôi đang ở đâu.", english)
    if re.fullmatch(r"(xin chao|chao|chao ban|chao em|chao tro ly|hello|hi|hey|good (morning|afternoon|evening))"
                    r"( ban| em| nhe| nha)?", plain):
        return _action("answer", _say("Hi! ", "Chào bạn! ", english) + help_text)
    if re.search(r"\b(lam (duoc )?gi|giup (duoc )?gi|biet lam gi|huong dan|ban la ai|la ai|help|what can you do|"
                 r"who are you|tro giup)\b", plain) or plain in ("giup", "giup toi", "giup minh"):
        return _action("answer", _say("I'm the HeatWatch voice assistant. ", "Mình là trợ lý HeatWatch. ", english)
                       + help_text)

    station = _station_answer(plain, context, english)
    if station:
        return station
    route = _route(original, plain, english)
    if route:
        return route

    if re.search(r"\b(toi|minh|em|tui|ta)\s+(dang\s+)?o\s+dau\b|\bvi tri\s+(cua\s+)?(toi|minh|em|tui)\b|"
                 r"\bdinh vi\b|\bvi tri hien tai\b|\bwhere am i\b|\bmy location\b|\blocate me\b", plain):
        return _action("locate_me", _say("Finding you on the map.", "Đang định vị bạn trên bản đồ.", english))
    if re.search(r"\b(cai dat|thiet lap|giao dien|che do (sang|toi)|ngon ngu|tieng anh|tieng viet|may chu|"
                 r"settings?|dark mode|light mode|language|server)\b", plain):
        return _action("open_tab", _say("Opening settings.", "Mở cài đặt.", english), tab="settings")
    if re.search(r"\b(canh bao|thong bao|alerts?|notifications?|warnings?)\b", plain):
        return _action("open_tab", _say("Opening alerts.", "Mở danh sách cảnh báo.", english), tab="alerts")
    if any(re.search(p, plain) for p in _WEATHER_INTENT):
        place = _weather_place(original, plain, english)
        if place:
            return _action("weather_at", _say(f"Checking the weather in {place}.",
                                              f"Đang xem thời tiết ở {place}.", english), place=place)
        return _action("weather_at", _say("Checking the weather where you are.",
                                          "Đang xem thời tiết ở chỗ bạn.", english))
    if re.search(r"\b(ban do|tram|tram do|diem do|thiet bi|map|stations?|devices?)\b", plain):
        return _action("open_tab", _say("Opening the station map.", "Mở bản đồ trạm đo.", english), tab="map")
    if re.search(r"\b(trang chu|man hinh chinh|home|trang dau)\b", plain):
        return _action("open_tab", _say("Back to the home screen.", "Về màn hình chính.", english), tab="weather")
    return _action("answer", _say("Sorry, I didn't understand. ", "Mình chưa hiểu. ", english) + help_text)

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


def _context_text(context):
    if not isinstance(context, dict):
        return ""
    safe = {}
    if isinstance(context.get("tab"), str):
        safe["tab_dang_mo"] = context["tab"][:20]
    if isinstance(context.get("location"), str):
        safe["vi_tri_nguoi_dung"] = context["location"][:80]
    stations = context.get("stations")
    if isinstance(stations, list):
        rows = []
        for st in stations[:12]:
            if isinstance(st, dict):
                rows.append({k: st.get(k) for k in ("id", "temperature", "humidity", "heat_index", "online") if k in st})
        safe["tram_do"] = rows
    return json.dumps(safe, ensure_ascii=False) if safe else ""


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
        system=SYSTEM_PROMPT,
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
        current_app.logger.warning("Trợ lý: khóa Claude API không hợp lệ, dùng bộ luật.")
        return None
    except anthropic.RateLimitError:
        current_app.logger.warning("Trợ lý: Claude API đang giới hạn tần suất, dùng bộ luật.")
        return None
    except anthropic.APIStatusError as error:
        current_app.logger.warning("Trợ lý: Claude API lỗi %s, dùng bộ luật.", error.status_code)
        return None
    except anthropic.APIConnectionError:
        current_app.logger.warning("Trợ lý: không kết nối được Claude API, dùng bộ luật.")
        return None
    if response.stop_reason != "end_turn":
        return None
    raw = next((b.text for b in response.content if b.type == "text"), "")
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    return _validated(data)


def _validated(data):
    if not isinstance(data, dict) or data.get("action") not in ACTIONS:
        return None
    result = _action(
        data["action"], str(data.get("reply") or "").strip()[:400],
        origin=str(data.get("origin") or "").strip()[:120],
        destination=str(data.get("destination") or "").strip()[:120],
        place=str(data.get("place") or "").strip()[:120],
        tab=data.get("tab") if data.get("tab") in TABS else "none",
    )
    if result["action"] == "rain_route" and not result["destination"]:
        return None
    if result["action"] == "open_tab" and result["tab"] == "none":
        return None
    return result


def _rate_limited(key, limit=20, window=60.0):
    now = time.monotonic()
    with _hits_lock:
        hits = _hits[key]
        while hits and now - hits[0] > window:
            hits.popleft()
        if len(hits) >= limit:
            return True
        hits.append(now)
        return False


def interpret(text, context=None):
    result = parse_claude(text, context) if claude_enabled() else None
    if result is not None:
        result["source"] = "claude"
        return result
    result = parse_rules(text, context)
    result["source"] = "rules"
    return result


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
    return jsonify(interpret(text, body.get("context")))


@bp.get("/api/assistant/status")
def assistant_status():
    return jsonify({"ai": claude_enabled()})
