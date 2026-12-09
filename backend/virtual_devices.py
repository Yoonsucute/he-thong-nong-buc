"""Thiết bị ảo đặt quanh thiết bị thật, gửi bản tin giống hệt firmware ESP32.

Dùng để thử bản đồ, cảnh báo và chỉ đường khi mới có 1 trạm thật. 8 trạm ảo
rải không đều quanh trạm thật, cách từ ~450 m tới 1,2 km (mặc định trạm thật
được cập nhật gần nhất, ví dụ ESP32_01), và đi theo khi trạm thật đổi vị trí.
Khi trạm thật đang bật (có số đo trong 2 phút), nhiệt độ và độ ẩm của trạm ảo
bám theo trạm thật, chỉ lệch nhẹ. Khi trạm thật tắt thì lấy Open-Meteo tại vị
trí từng trạm ảo (cache 10 phút). UV và mưa: lấy của trạm thật nếu cảm biến
đó hoạt động, không thì lấy Open-Meteo.

Hai cách chạy:
- Cùng máy chủ Flask: đặt VIRTUAL_DEVICES=1 trong backend/.env.
- Riêng: python tool/virtual_devices.py (xem --help).

Module không import backend.app; hàm nhận module `api` (backend.app) làm tham số.
"""
from datetime import datetime
import json
import math
import random
from types import SimpleNamespace

try:
    from .rain_routes import RouteError, http_json
except ImportError:
    from rain_routes import RouteError, http_json

# Mã giống thiết bị thật nhưng chừa ESP32_02..10 cho mạch thật làm thêm sau này.
VIRTUAL_IDS = tuple(f"ESP32_{number}" for number in range(11, 19))
LEGACY_PREFIX = "VIRTUAL_"  # trạm ảo đời đầu đặt rải khắp TP.HCM
DEFAULT_RADIUS_M = 1200.0  # khoảng cách xa nhất tới trạm thật
DEFAULT_INTERVAL_S = 30
EARTH_M_PER_DEG = 111_320.0

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_TTL_S = 600  # Open-Meteo cập nhật 15 phút/lần; không gọi lại mỗi 30 giây
REAL_DEVICE_MAX_AGE_S = 120  # trạm thật coi là "đang bật" nếu có số đo trong 2 phút
# Chênh lệch nhỏ cố định từng trạm so với trạm thật (°C, %): chỗ nắng hơn, chỗ râm hơn.
OFFSETS = [(-0.4, 1.5), (0.3, -1.0), (0.5, -2.0), (-0.2, 0.5),
           (0.4, -0.5), (-0.5, 2.0), (0.2, 0.0), (0.6, -2.5)]


def is_virtual(device_id):
    return device_id in VIRTUAL_IDS or str(device_id).startswith(LEGACY_PREFIX)


# (hướng độ, tỉ lệ so với khoảng cách xa nhất): rải lộn xộn như trạm đặt thật trong
# khu dân cư, có phía dày có phía thưa; hai trạm gần nhau nhất vẫn cách hơn 500 m
# với mặc định 1,2 km.
PLACEMENTS = [(8, 0.42), (33, 0.95), (70, 0.55), (118, 0.78),
              (141, 0.36), (196, 1.00), (232, 0.62), (318, 0.84)]


def station_position(lat, lon, index, radius_m=DEFAULT_RADIUS_M):
    """Vị trí trạm ảo thứ `index` quanh (lat, lon); xa nhất bằng radius_m."""
    bearing_deg, fraction = PLACEMENTS[index % len(PLACEMENTS)]
    bearing = math.radians(bearing_deg)
    radius_m = radius_m * fraction
    dlat = radius_m * math.cos(bearing) / EARTH_M_PER_DEG
    dlon = radius_m * math.sin(bearing) / (EARTH_M_PER_DEG * math.cos(math.radians(lat)))
    return lat + dlat, lon + dlon


def find_anchor(api, anchor_id=None, prefer=None):
    """Trạm thật làm tâm: (device_id, lat, lon) hoặc None nếu chưa có vị trí.

    anchor_id: trạm cố định (bỏ qua nếu là trạm ảo, tránh trạm ảo tự trôi theo chính nó).
    prefer: trạm đã dùng ở lượt trước; giữ nguyên nếu vẫn bật, có vị trí và còn cập nhật
    trong 10 phút, để khi có nhiều trạm thật thì trạm ảo không nhảy qua lại giữa chúng.
    """
    if anchor_id and is_virtual(anchor_id):
        anchor_id = None
    with api.database() as connection, connection.cursor() as cursor:
        rows = []
        if anchor_id:
            cursor.execute("SELECT device_id, latitude, longitude FROM devices WHERE device_id=%s", (anchor_id,))
            rows = cursor.fetchall()
        elif prefer and not is_virtual(prefer):
            cursor.execute(
                """SELECT device_id, latitude, longitude FROM devices WHERE device_id=%s AND enabled=1
                AND latitude IS NOT NULL AND longitude IS NOT NULL
                AND updated_at >= NOW() - INTERVAL 10 MINUTE""", (prefer,))
            rows = cursor.fetchall()
        if not anchor_id and not rows:
            placeholders = ",".join(["%s"] * len(VIRTUAL_IDS))
            cursor.execute(
                f"""SELECT device_id, latitude, longitude FROM devices
                WHERE enabled=1 AND latitude IS NOT NULL AND longitude IS NOT NULL
                AND device_id NOT IN ({placeholders}) AND device_id NOT LIKE %s
                ORDER BY updated_at DESC LIMIT 1""",
                (*VIRTUAL_IDS, LEGACY_PREFIX.replace("_", r"\_") + "%"))
            rows = cursor.fetchall()
    row = rows[0] if rows else None
    if not row or row["latitude"] is None or row["longitude"] is None:
        return None
    return row["device_id"], float(row["latitude"]), float(row["longitude"])


def latest_conditions(api, device_id, max_age_s=REAL_DEVICE_MAX_AGE_S):
    """Số đo mới nhất của trạm thật nếu không cũ hơn max_age_s, ngược lại None.

    Trả về {"temperature", "humidity", "raining", "uv"}; raining/uv là None khi
    cảm biến đó không báo (hỏng hoặc firmware cũ).
    """
    if not device_id:
        return None
    with api.database() as connection, connection.cursor() as cursor:
        cursor.execute("""SELECT temperature, humidity, rain_detected, uv_index, created_at FROM sensor_logs
            WHERE device_id=%s ORDER BY id DESC LIMIT 1""", (device_id,))
        row = cursor.fetchone()
    if not row or not row.get("created_at") or row.get("temperature") is None or row.get("humidity") is None:
        return None
    if not 0 <= (datetime.now() - row["created_at"]).total_seconds() <= max_age_s:
        return None
    rain, uv = row.get("rain_detected"), row.get("uv_index")
    return {
        "temperature": float(row["temperature"]),
        "humidity": float(row["humidity"]),
        "raining": None if rain is None else bool(rain),
        "uv": None if uv is None else float(uv),
    }


def open_meteo_conditions(api, points):
    """Số đo Open-Meteo hiện tại cho từng điểm (1 lần gọi cho mọi điểm), hoặc None nếu lỗi.

    Mỗi phần tử: {"temperature", "humidity", "uv", "raining"}.
    """
    if not points:
        return []
    params = {
        "latitude": ",".join(f"{lat:.3f}" for lat, _ in points),
        "longitude": ",".join(f"{lon:.3f}" for _, lon in points),
        "current": "temperature_2m,relative_humidity_2m,uv_index,precipitation",
        "timezone": "auto",
    }
    try:
        with api.app.app_context():
            url = api.app.config.get("OPEN_METEO_URL", OPEN_METEO_URL)
            data = http_json(url, params=params, provider="conditions", ttl=OPEN_METEO_TTL_S)
        rows = data if isinstance(data, list) else [data]
        if len(rows) != len(points):
            return None
        result = []
        for row in rows:
            current = row["current"]
            temperature = float(current["temperature_2m"])
            humidity = float(current["relative_humidity_2m"])
            if not (-40 <= temperature <= 60 and 0 <= humidity <= 100):
                return None
            uv = current.get("uv_index")
            result.append({
                "temperature": temperature,
                "humidity": humidity,
                "uv": max(0.0, float(uv)) if uv is not None else None,
                "raining": float(current.get("precipitation") or 0) > 0.1,
            })
        return result
    except (RouteError, KeyError, TypeError, ValueError, AttributeError):
        return None


SENDER_LOCK_NAME = "heatwatch_virtual_devices"


def connect_mysql(api):
    import pymysql
    return pymysql.connect(**api.DB_CONFIG)


class SenderLock:
    """Khóa MySQL GET_LOCK giữ trên 1 kết nối riêng: chỉ 1 nơi (Flask hoặc tool) được gửi trạm ảo.

    Nơi giữ khóa bị tắt/treo thì MySQL tự nhả khóa khi kết nối đóng, nơi còn lại gửi tiếp.
    """

    def __init__(self):
        self.connection = None

    def held(self, api):
        if self.connection is not None:
            try:
                self.connection.ping(reconnect=False)
                return True
            except Exception:  # noqa: BLE001 - MySQL khởi động lại: khóa đã mất, xin lại
                self.release()
        try:
            connection = connect_mysql(api)
        except Exception:  # noqa: BLE001 - MySQL tắt: không kiểm được, bước gửi sẽ báo lỗi
            return True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT GET_LOCK(%s, 0) AS ok", (SENDER_LOCK_NAME,))
                row = cursor.fetchone()
            ok = (row.get("ok") if isinstance(row, dict) else row[0]) == 1
        except Exception:  # noqa: BLE001
            connection.close()
            return True
        if ok:
            self.connection = connection
            return True
        connection.close()
        return False

    def release(self):
        if self.connection is not None:
            try:
                self.connection.close()
            except Exception:  # noqa: BLE001
                pass
            self.connection = None


def daylight_uv(now=None):
    """UV theo giờ trong ngày ở TP.HCM: 0 ban đêm, cao nhất ~10 lúc 12 giờ trưa."""
    now = now or datetime.now()
    hour = now.hour + now.minute / 60
    if not 6 <= hour <= 18:
        return 0.0
    return 10.5 * math.sin(math.pi * (hour - 6) / 12)


class VirtualFleet:
    """Giữ trạng thái (uptime, bụi...) để bản tin liên tiếp trông liền mạch."""

    def __init__(self, radius_m=DEFAULT_RADIUS_M, anchor_id=None, center=None, rng=None):
        self.radius_m = radius_m
        self.anchor_id = anchor_id
        self.center = center  # (lat, lon) cố định, bỏ qua trạm thật
        self.rng = rng or random.Random()
        self.state = {
            device_id: {
                "uptime": self.rng.randint(1_800, 86_400),
                "dust": self.rng.uniform(18, 40),
                "heap": self.rng.randint(305_000, 318_000),
            }
            for device_id in VIRTUAL_IDS
        }
        self.last_round = None
        self.lock = SenderLock()
        # "real_device", "open_meteo", "default" của lượt gửi gần nhất, hoặc "duplicate"
        # khi bỏ lượt vì nơi khác (Flask khác / tool) đang gửi trạm ảo.
        self.source = None

    def payload(self, device_id, lat, lon, conditions, interval):
        """conditions: {"temperature", "humidity", "raining", "uv" (None = theo giờ trong ngày)}."""
        rng, st = self.rng, self.state[device_id]
        st["uptime"] += interval
        st["dust"] = min(90, max(8, st["dust"] + rng.uniform(-3, 3)))
        raining = bool(conditions["raining"])
        # Dao động nhỏ như cảm biến thật quanh giá trị nguồn.
        temperature = round(conditions["temperature"] + rng.uniform(-0.2, 0.2), 1)
        humidity = round(min(100, max(0, conditions["humidity"] + rng.uniform(-1, 1))), 1)
        heat_index = round(self.heat_index(temperature, humidity), 1)
        uv = conditions.get("uv")
        if uv is None:
            uv = daylight_uv() * (0.35 if raining else 1.0)
        uv = round(max(0, uv + rng.uniform(-0.2, 0.2)) if uv > 0 else 0.0, 1)
        uv_mv = int(round(uv * 100 + rng.uniform(0, 8)))
        rain_ao = rng.randint(900, 1400) if raining else rng.randint(3900, 4095)
        dust = round(st["dust"], 1)
        voltage = (dust / 1000 + 0.1) / 0.17  # GP2Y1010: mg/m³ = 0.17·V − 0.1
        dust_raw = int(round(voltage * 0.6 * 1000))  # mV ở chân ADC sau cầu chia 0.6
        satellites = rng.randint(12, 22)
        jitter_lat = rng.uniform(-1.5, 1.5) / EARTH_M_PER_DEG  # GPS dao động ±1.5 m
        jitter_lon = rng.uniform(-1.5, 1.5) / EARTH_M_PER_DEG
        return {
            "device_id": device_id,
            "temperature": temperature,
            "humidity": humidity,
            "heat_index": heat_index,
            "uv_index": uv,
            "uv_mv": uv_mv,
            "rain_detected": raining,
            "rain_ao": rain_ao,
            "dust_raw": dust_raw,
            "dust_voltage": round(voltage, 3),
            "dust_ug_m3_estimate": dust,
            "lte": "ONLINE",
            "gps_valid": True,
            "satellites": satellites,
            "location_source": "gps",
            "latitude": round(lat + jitter_lat, 6),
            "longitude": round(lon + jitter_lon, 6),
            "location_age_s": rng.randint(0, 2),
            "uptime_s": st["uptime"],
            "free_heap": st["heap"] + rng.randint(-1_500, 1_500),
            "hw": {
                "sht31": {"ok": True, "temp": temperature, "hum": humidity},
                "oled": {"ok": True},
                "sim4g": {"ok": True, "sim_ready": True, "sim_status": "READY", "lte": True, "mqtt": True,
                          "csq": rng.randint(16, 28), "model": "A7680C-LANS"},
                "gps": {"ok": True, "receiving": True, "fix": True, "sats": satellites,
                        "hdop": round(rng.uniform(0.6, 1.3), 1), "rx_bytes": st["uptime"] * 920},
                "uv": {"ok": True, "index": uv, "mv": uv_mv, "spread_mv": rng.randint(4, 30)},
                "rain": {"ok": True, "raining": raining, "ao": rain_ao, "do_low": raining,
                         "spread": rng.randint(5, 60)},
                "dust": {"ok": True, "raw": dust_raw, "spread": rng.randint(20, 70),
                         "voltage": round(voltage, 3), "ug_m3": dust},
            },
        }

    def conditions(self, api, anchor_id, points):
        """Số đo nguồn cho từng trạm ảo; ghi nguồn đã dùng vào self.source."""
        real = latest_conditions(api, anchor_id)
        weather = open_meteo_conditions(api, points)
        if real is not None:
            # Trạm thật đang bật: bám theo trạm thật, lệch nhẹ từng trạm.
            self.source = "real_device"
            result = []
            for index in range(len(points)):
                dt, dh = OFFSETS[index % len(OFFSETS)]
                fallback = weather[index] if weather else {}
                result.append({
                    "temperature": real["temperature"] + dt,
                    "humidity": real["humidity"] + dh,
                    "raining": real["raining"] if real["raining"] is not None else fallback.get("raining", False),
                    "uv": real["uv"] if real["uv"] is not None else fallback.get("uv"),
                })
            return result
        if weather is not None:
            self.source = "open_meteo"
            return weather
        # Không có trạm thật đang bật và Open-Meteo lỗi: giá trị mặc định để trạm không offline.
        self.source = "default"
        return [{"temperature": 31.0 + dt, "humidity": 70.0 + dh, "raining": False, "uv": None}
                for dt, dh in (OFFSETS[index % len(OFFSETS)] for index in range(len(points)))]

    @staticmethod
    def heat_index(temperature, humidity):
        try:
            from .ml.ml_service import calculate_heat_index
        except ImportError:
            from ml.ml_service import calculate_heat_index
        return calculate_heat_index(temperature, humidity)

    def send_round(self, api, interval=DEFAULT_INTERVAL_S):
        """Gửi 1 lượt qua api.on_message. Trả về (mã trạm thật, lat, lon) hoặc None."""
        if not self.lock.held(api):
            self.source = "duplicate"
            return None
        if self.center:
            anchor = (None, *self.center)
        else:
            previous = self.last_round[0] if self.last_round else None
            anchor = find_anchor(api, self.anchor_id, prefer=previous)
            if anchor is None:
                self.last_round = None
                return None
        anchor_id, lat, lon = anchor
        points = [station_position(lat, lon, index, self.radius_m) for index in range(len(VIRTUAL_IDS))]
        conditions = self.conditions(api, anchor_id, points)
        for device_id, (point_lat, point_lon), condition in zip(VIRTUAL_IDS, points, conditions):
            message = self.payload(device_id, point_lat, point_lon, condition, interval)
            api.on_message(None, None, SimpleNamespace(payload=json.dumps(message).encode("utf-8")))
        self.last_round = anchor
        return anchor


def set_enabled(api, enabled, device_ids=VIRTUAL_IDS):
    with api.database() as connection, connection.cursor() as cursor:
        for device_id in device_ids:
            cursor.execute("UPDATE devices SET enabled=%s WHERE device_id=%s", (enabled, device_id))
        connection.commit()


def hide_legacy(api):
    """Ẩn trạm ảo đời đầu (VIRTUAL_01..08) khỏi bản đồ; giữ nguyên lịch sử."""
    with api.database() as connection, connection.cursor() as cursor:
        cursor.execute("UPDATE devices SET enabled=0 WHERE device_id LIKE %s AND enabled=1",
                       (LEGACY_PREFIX.replace("_", r"\_") + "%",))
        hidden = cursor.rowcount
        connection.commit()
    return hidden


def purge(api):
    """Xóa hẳn mọi trạm ảo (cả đời đầu) và số đo của chúng."""
    placeholders = ",".join(["%s"] * len(VIRTUAL_IDS))
    legacy = LEGACY_PREFIX.replace("_", r"\_") + "%"
    counts = {}
    with api.database() as connection, connection.cursor() as cursor:
        for table in ("sensor_logs", "device_diagnostics", "devices"):
            cursor.execute(f"DELETE FROM {table} WHERE device_id IN ({placeholders}) OR device_id LIKE %s",
                           (*VIRTUAL_IDS, legacy))
            counts[table] = cursor.rowcount
        connection.commit()
    return counts


def run_forever(api, stop_event, interval=DEFAULT_INTERVAL_S, radius_m=DEFAULT_RADIUS_M,
                anchor_id=None, center=None, logger=None):
    """Vòng lặp chạy trong luồng nền của Flask cho tới khi stop_event được bật."""
    fleet = VirtualFleet(radius_m=radius_m, anchor_id=anchor_id, center=center)
    warned = None  # cảnh báo đang treo: "no_anchor" / "duplicate", chỉ ghi log 1 lần
    error_since = None  # lúc bắt đầu chuỗi lỗi liên tiếp (vd. MySQL tắt)
    last_error_log = None
    legacy_hidden = False
    while not stop_event.is_set():
        try:
            if not legacy_hidden:
                hide_legacy(api)
                legacy_hidden = True
            anchor = fleet.send_round(api, interval)
            state = "duplicate" if fleet.source == "duplicate" else ("no_anchor" if anchor is None else None)
            if state != warned and logger:
                if state == "duplicate":
                    logger.warning("Thiết bị ảo: nơi khác đang gửi trạm ảo (Flask khác hoặc tool/virtual_devices.py); "
                                   "tạm dừng để không ghi trùng số đo.")
                elif state == "no_anchor":
                    logger.warning("Thiết bị ảo: chưa có trạm thật nào có vị trí GPS để đặt trạm ảo xung quanh.")
                elif warned == "duplicate":
                    logger.info("Thiết bị ảo: nơi khác đã dừng, tiếp tục gửi.")
            warned = state
            if error_since is not None and logger:
                logger.info("Thiết bị ảo: đã hoạt động lại sau lỗi từ %s.", error_since.strftime("%H:%M:%S"))
            error_since = None
        except Exception as exc:  # noqa: BLE001 - luồng nền không được chết vì 1 lỗi
            now = datetime.now()
            if logger:
                if error_since is None:
                    logger.exception("Thiết bị ảo: lỗi khi gửi số đo (sẽ tự thử lại)")
                    last_error_log = now
                elif (now - last_error_log).total_seconds() >= 600:
                    logger.warning("Thiết bị ảo: vẫn lỗi từ %s: %s", error_since.strftime("%H:%M:%S"), exc)
                    last_error_log = now
            if error_since is None:
                error_since = now
        stop_event.wait(interval)
    fleet.lock.release()  # nhả khóa để nơi khác gửi tiếp ngay
