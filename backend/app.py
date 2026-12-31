"""REST API dùng chung cho website quản trị và ứng dụng Flutter."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import math
import os
import queue
import re
import threading
from pathlib import Path
from flask import Flask, Response, jsonify, render_template, request, stream_with_context
from flask_cors import CORS
import pymysql
try:
    from .cloud_voice import bp as voice_api, start_warm_up as start_voice_warm_up
    from . import accounts
    from . import support
    from .admin_auth import admin_required, init_admin_auth
    from .alerts_notifier import dispatch_alert_async, dust_calibrated, health_advisory
    from .env_file import load_env_file
    from . import heat_levels
    from .notify_links import bp as notify_api, init_admin_routes as init_notify_admin_routes, start_bots as start_notify_bots
    from .rain_routes import http_json, init_rain_routes
    from .virtual_devices import is_virtual
    from .station_names import display_name as station_display_name
    from .voice_assistant import bp as assistant_api
    from .weather import weather_api
    from . import app_updates
    from .live_transcription import init_live_transcription
except ImportError:
    from cloud_voice import bp as voice_api, start_warm_up as start_voice_warm_up
    import accounts
    import support
    from admin_auth import admin_required, init_admin_auth
    from alerts_notifier import dispatch_alert_async, dust_calibrated, health_advisory
    from env_file import load_env_file
    import heat_levels
    from notify_links import bp as notify_api, init_admin_routes as init_notify_admin_routes, start_bots as start_notify_bots
    from rain_routes import http_json, init_rain_routes
    from virtual_devices import is_virtual
    from station_names import display_name as station_display_name
    from voice_assistant import bp as assistant_api
    from weather import weather_api
    import app_updates
    from live_transcription import init_live_transcription
load_env_file()
try:
    from .ml.ml_service import calculate_heat_index, run_lstm_forecast, ForecastUnavailable
    from .ml.real_data import real_device_filter, status_report as real_data_status_report
    from .virtual_devices import LEGACY_PREFIX, VIRTUAL_IDS
except ImportError:
    from ml.ml_service import calculate_heat_index, run_lstm_forecast, ForecastUnavailable
    from ml.real_data import real_device_filter, status_report as real_data_status_report
    from virtual_devices import LEGACY_PREFIX, VIRTUAL_IDS

app = Flask(__name__, instance_path=str(Path(__file__).resolve().parent / "instance"))
app.config["TEMPLATES_AUTO_RELOAD"] = True
init_admin_auth(app)
app.register_blueprint(weather_api)
app.register_blueprint(assistant_api)
app.register_blueprint(voice_api)
init_live_transcription(app)
app.register_blueprint(notify_api)
# Tài khoản người dùng app (số điện thoại + mật khẩu); lưu MySQL, xem backend/accounts.py.
app.register_blueprint(accounts.bp)
accounts.init_admin_routes(app, admin_required)
init_notify_admin_routes(app, admin_required)
app.register_blueprint(support.bp)
support.init_admin_routes(app, admin_required)
app.register_blueprint(app_updates.bp)
app_updates.init_admin_routes(app, admin_required)
app.logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))
app.json.ensure_ascii = False
if os.getenv("TRUST_PROXY", "0").lower() in ("1", "true", "yes"):
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
_cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]
_cors_wildcard = not _cors_origins or _cors_origins == ["*"]
CORS(
    app,
    resources={r"/api/*": {"origins": "*" if _cors_wildcard else _cors_origins}},
    supports_credentials=not _cors_wildcard,
    allow_headers=["Content-Type", "Authorization", "X-CSRF-Token", "ngrok-skip-browser-warning"],
)
LOCAL_TZ = timezone(timedelta(hours=7))
DB_CONFIG = {
    # Local Laragon uses 3307; the separate MySQL 8.0 service keeps 3306.
    "host": os.getenv("DB_HOST", "127.0.0.1"), "port": int(os.getenv("DB_PORT", "3307")),
    "user": os.getenv("DB_USER", "root"), "password": os.getenv("DB_PASSWORD", "root"),
    "database": os.getenv("DB_NAME", "iot_db"), "charset": "utf8mb4",
    "cursorclass": pymysql.cursors.DictCursor, "connect_timeout": 5, "read_timeout": 10, "write_timeout": 10,
}
MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.emqx.io")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "iot/heatindex/tien01/data")
# Broker riêng có tài khoản (tùy chọn). MQTT_TLS=1 thì mã hóa (thường cổng 8883); MQTT_CA_CERTS = tệp CA nếu tự cấp.
MQTT_USERNAME = os.getenv("MQTT_USERNAME", "").strip()
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")
MQTT_TLS = os.getenv("MQTT_TLS", "0").lower() in ("1", "true", "yes")
MQTT_CA_CERTS = os.getenv("MQTT_CA_CERTS", "").strip() or None
ONLINE_SECONDS = int(os.getenv("DEVICE_ONLINE_SECONDS", "120"))
LOCATION_MAX_AGE_SECONDS = 600
LOCATION_SOURCES = ("manual", "lbs", "gnss", "gps", "unknown")
GPS_SOURCES = ("gps", "atgm336h", "gps_atgm336h", "atgm336h_gps")
GPS_METADATA = {"gps_valid": "BOOLEAN NULL", "satellites": "TINYINT UNSIGNED NULL"}
# Số đo môi trường thật từ cảm biến mưa LM393 và bụi Sharp GP2Y1010.
# (Cảm biến UV đã hỏng và bị bỏ: cột uv_index cũ trong MySQL, nếu còn, không được đọc hay ghi nữa.)
ENV_SENSOR_COLUMNS = {"rain_detected": "BOOLEAN NULL", "dust_ug_m3": "DOUBLE NULL"}
_schema_ready = False
_schema_lock = threading.Lock()
_alert_subscribers = set()
_alert_lock = threading.Lock()
mqtt_client = None


def publish_realtime_alert(payload):
    """Đẩy cảnh báo vượt ngưỡng tức thời tới tất cả client đang mở SSE."""
    publish_realtime_event("alert", payload)


def publish_realtime_event(event, payload):
    """Đẩy một sự kiện SSE (alert / reading) tới tất cả client đang mở luồng."""
    payload = (event, payload)
    with _alert_lock:
        subscribers = list(_alert_subscribers)
    for subscriber in subscribers:
        try:
            subscriber.put_nowait(payload)
        except queue.Full:
            try:
                subscriber.get_nowait()
            except queue.Empty:
                pass
            try:
                subscriber.put_nowait(payload)
            except queue.Full:
                pass

class ApiError(Exception):
    def __init__(self, message, status=400, code="invalid_request"):
        self.message, self.status, self.code = message, status, code

@app.errorhandler(ApiError)
def api_error(error):
    return jsonify(error=error.message, code=error.code), error.status

@app.errorhandler(pymysql.MySQLError)
def database_error(error):
    app.logger.error("MySQL unavailable: %s", type(error).__name__)
    return jsonify(error="Không kết nối được MySQL. Kiểm tra máy chủ và cấu hình DB.", code="database_unavailable"), 503

def ensure_schema(connection):
    """Thêm bảng thiết bị và nhập thiết bị cũ, không xóa dữ liệu sensor_logs."""
    global _schema_ready
    if _schema_ready:
        return
    with _schema_lock:
        if _schema_ready:
            return
        with connection.cursor() as cursor:
            cursor.execute("""CREATE TABLE IF NOT EXISTS sensor_logs (
                id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, device_id VARCHAR(100) NOT NULL,
                temperature DOUBLE NOT NULL, humidity DOUBLE NOT NULL, heat_index DOUBLE NULL,
                latitude DOUBLE NULL, longitude DOUBLE NULL,
                location_source VARCHAR(16) NULL DEFAULT 'unknown', location_updated_at DATETIME NULL,
                gps_valid BOOLEAN NULL, satellites TINYINT UNSIGNED NULL,
                rain_detected BOOLEAN NULL, dust_ug_m3 DOUBLE NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_sensor_device_time (device_id, created_at, id)) CHARACTER SET utf8mb4""")
            cursor.execute("""CREATE TABLE IF NOT EXISTS devices (
                device_id VARCHAR(100) PRIMARY KEY, name VARCHAR(150) NOT NULL,
                latitude DOUBLE NULL, longitude DOUBLE NULL, enabled BOOLEAN NOT NULL DEFAULT TRUE,
                location_source VARCHAR(16) NULL DEFAULT 'unknown', location_updated_at DATETIME NULL,
                location_pending BOOLEAN NOT NULL DEFAULT TRUE,
                gps_valid BOOLEAN NULL, satellites TINYINT UNSIGNED NULL, gps_reported_at DATETIME NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                ) CHARACTER SET utf8mb4""")
            cursor.execute("""CREATE TABLE IF NOT EXISTS device_diagnostics (
                device_id VARCHAR(100) PRIMARY KEY,
                payload TEXT NOT NULL,
                updated_at DATETIME NOT NULL
                ) CHARACTER SET utf8mb4""")
            # Tài khoản người dùng app; bảng cũ app_users/app_sessions để nguyên, không dùng.
            for statement in accounts.SCHEMA_SQL + support.SCHEMA_SQL:
                cursor.execute(statement)
            accounts.ensure_schema(cursor)
            # Add only missing columns, including on installations with old tables.
            cursor.execute("SHOW COLUMNS FROM devices LIKE 'location_pending'")
            if not cursor.fetchone():
                cursor.execute("ALTER TABLE devices ADD COLUMN location_pending BOOLEAN NOT NULL DEFAULT TRUE")
            # Old coordinates stay unknown/NULL until a real fix or manual edit.
            for table in ("devices", "sensor_logs"):
                cursor.execute(f"SHOW COLUMNS FROM {table}")
                fields = {column["Field"] for column in cursor.fetchall()}
                if "location_source" not in fields:
                    cursor.execute(f"ALTER TABLE {table} ADD COLUMN location_source VARCHAR(16) NULL DEFAULT 'unknown'")
                if "location_updated_at" not in fields:
                    cursor.execute(f"ALTER TABLE {table} ADD COLUMN location_updated_at DATETIME NULL")
                metadata = GPS_METADATA | ({"gps_reported_at": "DATETIME NULL"} if table == "devices" else {})
                if table == "sensor_logs":
                    metadata = metadata | ENV_SENSOR_COLUMNS
                for column, definition in metadata.items():
                    if column not in fields:
                        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            # Đảm bảo các chỉ mục đọc nhanh cho bảng sensor_logs (kể cả DB tạo trước đó).
            cursor.execute("SHOW INDEX FROM sensor_logs")
            existing_indexes = {row["Key_name"] for row in cursor.fetchall()}
            for index_name, columns in (
                ("idx_sensor_device_id", "(device_id, id)"),
                ("idx_sensor_device_time", "(device_id, created_at, id)"),
                ("idx_sensor_created_id", "(created_at, id)"),
            ):
                if index_name not in existing_indexes:
                    cursor.execute(f"ALTER TABLE sensor_logs ADD INDEX {index_name} {columns}")
            cursor.execute("""INSERT IGNORE INTO devices (device_id, name, latitude, longitude, location_source, location_updated_at)
                SELECT s.device_id, s.device_id, s.latitude, s.longitude,
                       COALESCE(s.location_source, 'unknown'), s.location_updated_at FROM sensor_logs s
                INNER JOIN (SELECT device_id, MAX(id) id FROM sensor_logs GROUP BY device_id) latest ON s.id=latest.id""")
        connection.commit()
        _schema_ready = True

def get_db_connection():
    connection = pymysql.connect(**DB_CONFIG)
    try:
        ensure_schema(connection)
        return connection
    except Exception:
        connection.close()
        raise

@contextmanager
def database():
    connection = get_db_connection()
    try:
        yield connection
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

accounts.set_store(accounts.MySQLAccountStore(database))
support.set_store(support.MySQLSupportStore(database))

def local_datetime(value):
    if value in (None, ""):
        return None
    try:
        stamp = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return stamp.replace(tzinfo=LOCAL_TZ) if stamp.tzinfo is None else stamp.astimezone(LOCAL_TZ)
    except (ValueError, TypeError):
        return None

def iso_datetime(value):
    stamp = local_datetime(value)
    return stamp.isoformat(timespec="seconds") if stamp else None


def current_time():
    return datetime.now(LOCAL_TZ).replace(microsecond=0)


def location_source(value):
    return value if isinstance(value, str) and value in LOCATION_SOURCES else "unknown"


def location_json(values, now=None):
    """Expose only attributed fixes, never legacy default coordinates as a pin."""
    source = location_source(values.get("location_source"))
    stamp = local_datetime(values.get("location_updated_at"))
    position = coordinate_pair(values)
    now = now or current_time()
    age = (now-stamp).total_seconds() if stamp is not None else None
    if (source == "unknown" or position is None or
            stamp is None or age < -30):
        return {"latitude": None, "longitude": None, "location_source": source,
                "location_updated_at": None, "location_status": "unavailable"}
    if source == "manual":
        status = "manual"
    elif values.get("location_pending") or source == "gps" and values.get("gps_valid") in (0, False):
        status = "last_known"
    elif source == "lbs":
        status = "estimated" if age <= LOCATION_MAX_AGE_SECONDS else "last_known"
    else:
        status = "current" if age <= 120 else "last_known"
    return {"latitude": position[0], "longitude": position[1], "location_source": source,
            "location_updated_at": iso_datetime(stamp), "location_status": status}

def gps_json(values):
    valid = values.get("gps_valid")
    satellites = values.get("satellites")
    return {"gps_valid": bool(valid) if type(valid) in (bool, int) else None,
            "satellites": satellites if type(satellites) is int else None}

def warning_for(value):
    """Mức cảnh báo theo thang NOAA trong heat_levels.py: (mã, nhãn viết hoa)."""
    level = heat_levels.level_for(value)
    return level["code"], level["label"].upper()

def reading_json(row):
    result = {key: float(value) if isinstance(value, Decimal) else value for key, value in row.items()}
    result.pop("uv_index", None)  # cột cũ của cảm biến UV đã bỏ
    for key in ("temperature", "humidity", "heat_index"):
        result[key] = float(result[key]) if result.get(key) is not None else None
    if result["heat_index"] is None and result["temperature"] is not None and result["humidity"] is not None:
        result["heat_index"] = calculate_heat_index(result["temperature"], result["humidity"])
    if result.get("rain_detected") is not None:
        result["rain_detected"] = bool(result["rain_detected"])
    if result.get("dust_ug_m3") is not None:
        # Web/app hiện nhãn "chưa hiệu chuẩn" khi cờ này là false.
        result["dust_calibrated"] = dust_calibrated()
    result["created_at"] = iso_datetime(row.get("created_at"))
    result.update(location_json(row))
    result.update(gps_json(row))
    if result["heat_index"] is not None:
        result["warning_level"], result["warning_status"] = warning_for(result["heat_index"])
    else:
        result["warning_level"], result["warning_status"] = "unknown", "CHƯA CÓ DỮ LIỆU"
    return result

def valid_device_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}", value):
        raise ApiError("Mã thiết bị gồm 1–100 ký tự chữ, số hoặc _ . : -.")
    return value

def finite_number(value, name, minimum, maximum):
    try:
        if isinstance(value, bool):
            raise ValueError()
        result = float(value)
    except (ValueError, TypeError):
        raise ApiError(f"{name} phải là số.") from None
    if not math.isfinite(result) or not minimum <= result <= maximum:
        raise ApiError(f"{name} phải nằm trong khoảng {minimum} đến {maximum}.")
    return result

def request_limit(default=100):
    try:
        result = int(request.args.get("limit", default))
    except (ValueError, TypeError):
        raise ApiError("limit phải là số nguyên từ 1 đến 1000.") from None
    if not 1 <= result <= 1000:
        raise ApiError("limit phải là số nguyên từ 1 đến 1000.")
    return result

def filter_arguments():
    conditions, parameters, times = [], [], {}
    device_id = request.args.get("device_id")
    if device_id:
        conditions.append("device_id = %s")
        parameters.append(valid_device_id(device_id))
    for name, comparison in (("start", ">="), ("end", "<=")):
        value = request.args.get(name)
        if value:
            stamp = local_datetime(value)
            if stamp is None:
                raise ApiError(f"{name} phải là ngày giờ ISO 8601.")
            times[name] = stamp
            conditions.append(f"created_at {comparison} %s")
            parameters.append(stamp.replace(tzinfo=None))
    if "start" in times and "end" in times and times["start"] > times["end"]:
        raise ApiError("Thời gian bắt đầu phải trước thời gian kết thúc.")
    return (" WHERE " + " AND ".join(conditions) if conditions else ""), parameters

@app.context_processor
def inject_heat_scale():
    # Web đọc thang NOAA từ đây (window.HEATWATCH_SCALE), không tự đặt ngưỡng.
    return {"heat_scale": heat_levels.scale_json()}

@app.get("/api/heat-levels")
def heat_level_scale():
    return jsonify(heat_levels.scale_json() | {"push_min": heat_levels.push_threshold()})

@app.get("/")
def website():
    return render_template("index.html", admin_view=False)

@app.get("/api/health")
def health():
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return jsonify(status="ok", server_time=datetime.now(LOCAL_TZ).isoformat(timespec="seconds"),
                   mqtt_connected=bool(mqtt_client and mqtt_client.is_connected()))

def _clean_number(value, minimum=-1e9, maximum=1e9):
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = float(value)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(parsed) or not (minimum <= parsed <= maximum):
        return None
    return parsed


def _clean_int(value, minimum=0, maximum=2_000_000_000):
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = int(value)
    except (ValueError, TypeError):
        return None
    return parsed if minimum <= parsed <= maximum else None


def _clean_bool(value):
    return value if isinstance(value, bool) else None


def _clean_text(value, max_len=64):
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text[:max_len] if text else None


def extract_hardware_diagnostics(data):
    """Chuẩn hóa thông tin chẩn đoán phần cứng ESP32 từ bản tin MQTT."""
    if not isinstance(data, dict):
        return None
    diag_keys = ("hw", "rain_detected", "rain_ao", "lte", "uptime_s", "free_heap")
    if not any(key in data for key in diag_keys):
        return None

    raw_hw = data.get("hw") if isinstance(data.get("hw"), dict) else {}
    components = {}

    if isinstance(raw_hw.get("sht31"), dict):
        s = raw_hw["sht31"]
        components["sht31"] = {
            "ok": _clean_bool(s.get("ok")),
            "temp": _clean_number(s.get("temp"), -80, 100),
            "hum": _clean_number(s.get("hum"), 0, 100),
        }

    if isinstance(raw_hw.get("oled"), dict):
        o = raw_hw["oled"]
        components["oled"] = {"ok": _clean_bool(o.get("ok"))}

    if isinstance(raw_hw.get("sim4g"), dict):
        m = raw_hw["sim4g"]
        components["sim4g"] = {
            "ok": _clean_bool(m.get("ok")),
            "sim_ready": _clean_bool(m.get("sim_ready")),
            "sim_status": _clean_text(m.get("sim_status"), 32),
            "lte": _clean_bool(m.get("lte")),
            "mqtt": _clean_bool(m.get("mqtt")),
            "csq": _clean_int(m.get("csq"), 0, 99),
            "model": _clean_text(m.get("model"), 64),
        }

    if isinstance(raw_hw.get("gps"), dict):
        g = raw_hw["gps"]
        components["gps"] = {
            "ok": _clean_bool(g.get("ok")),
            "receiving": _clean_bool(g.get("receiving")),
            "fix": _clean_bool(g.get("fix")),
            "sats": _clean_int(g.get("sats"), 0, 99),
            "hdop": _clean_number(g.get("hdop"), 0, 100),
            "rx_bytes": _clean_int(g.get("rx_bytes"), 0, 2_000_000_000),
        }

    if isinstance(raw_hw.get("rain"), dict):
        r = raw_hw["rain"]
        components["rain"] = {
            "ok": _clean_bool(r.get("ok")),
            "raining": _clean_bool(r.get("raining")),
            "ao": _clean_int(r.get("ao"), 0, 4095),
            "do_low": _clean_bool(r.get("do_low")),
            "spread": _clean_int(r.get("spread"), 0, 4095),
        }

    if isinstance(raw_hw.get("dust"), dict):
        d = raw_hw["dust"]
        components["dust"] = {
            "ok": _clean_bool(d.get("ok")),
            "raw": _clean_int(d.get("raw"), 0, 4095),
            "spread": _clean_int(d.get("spread"), 0, 4095),
            "voltage": _clean_number(d.get("voltage"), 0, 10),
            "ug_m3": _clean_number(d.get("ug_m3"), 0, 5000),
        }

    return {
        "uptime_s": _clean_int(data.get("uptime_s"), 0, 2_000_000_000),
        "free_heap": _clean_int(data.get("free_heap"), 0, 16_000_000),
        "rain_detected": _clean_bool(data.get("rain_detected")),
        "rain_ao": _clean_int(data.get("rain_ao"), 0, 4095),
        "lte": _clean_text(data.get("lte"), 16),
        "components": components,
    }


def environment_readings(data):
    """Mưa, bụi từ ESP32; bỏ giá trị của cảm biến tự báo lỗi (hw.<tên>.ok = false)."""
    hw = data.get("hw") if isinstance(data.get("hw"), dict) else {}

    def healthy(name):
        part = hw.get(name)
        return not (isinstance(part, dict) and part.get("ok") is False)

    dust_part = hw.get("dust") if isinstance(hw.get("dust"), dict) else {}
    rain = _clean_bool(data.get("rain_detected")) if healthy("rain") else None
    raw_dust = data.get("dust_ug_m3_estimate", dust_part.get("ug_m3"))
    dust = _clean_number(raw_dust, 0, 5000) if healthy("dust") else None
    return rain, dust


def hardware_json(row):
    raw = row.get("diagnostics_json")
    if not raw:
        return None
    try:
        parsed = raw if isinstance(raw, dict) else json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(parsed, dict):
        return None
    return {
        "reported_at": iso_datetime(row.get("diagnostics_updated_at")),
        "uptime_s": parsed.get("uptime_s"),
        "free_heap": parsed.get("free_heap"),
        "rain_detected": parsed.get("rain_detected"),
        "rain_ao": parsed.get("rain_ao"),
        "lte": parsed.get("lte"),
        # Bỏ khối "uv" còn lưu từ trước khi bỏ cảm biến UV.
        "components": {name: value for name, value in parsed["components"].items() if name != "uv"}
        if isinstance(parsed.get("components"), dict) else {},
    }


def load_devices():
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("""SELECT d.*, diag.payload AS diagnostics_json, diag.updated_at AS diagnostics_updated_at
            FROM devices d
            LEFT JOIN device_diagnostics diag ON d.device_id = diag.device_id
            ORDER BY d.enabled DESC, d.name, d.device_id""")
        records = cursor.fetchall()
        cursor.execute("""SELECT s.* FROM sensor_logs s INNER JOIN
            (SELECT device_id, MAX(id) id FROM sensor_logs GROUP BY device_id) latest ON s.id=latest.id""")
        readings = {row["device_id"]: reading_json(row) for row in cursor.fetchall()}
    now, output = datetime.now(LOCAL_TZ), []
    for row in records:
        latest = readings.get(row["device_id"])
        seen = max(filter(None, (local_datetime(latest["created_at"]) if latest else None,
                                 local_datetime(row.get("gps_reported_at")),
                                 local_datetime(row.get("diagnostics_updated_at")))), default=None)
        output.append({"device_id": row["device_id"], "name": row["name"], "enabled": bool(row["enabled"]),
                       "is_virtual": is_virtual(row["device_id"]),
                       **location_json(row, now),
                       **gps_json(row),
                       "location_pending": bool(row.get("location_pending", False)),
                       "last_seen": iso_datetime(seen),
                       "is_online": bool(row["enabled"] and seen and 0 <= (now-seen).total_seconds() <= ONLINE_SECONDS),
                       "latest": latest,
                       "hardware": hardware_json(row)})
    return output


@app.get("/api/devices")
def devices():
    return jsonify(load_devices())

def device_payload(body, existing=None):
    if not isinstance(body, dict):
        raise ApiError("Nội dung phải là JSON object.")
    data = dict(existing or {})
    data.update(body)
    device_id = valid_device_id(data.get("device_id"))
    name = data.get("name", device_id)
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 150:
        raise ApiError("Tên thiết bị phải có từ 1 đến 150 ký tự.")
    enabled = data.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ApiError("enabled phải là true hoặc false.")
    coordinates_provided = "latitude" in body or "longitude" in body
    if existing is None or coordinates_provided:
        if "latitude" not in body or "longitude" not in body:
            raise ApiError("Cần cung cấp cùng lúc vĩ độ và kinh độ.")
        latitude = finite_number(body.get("latitude"), "Vĩ độ", -90, 90)
        longitude = finite_number(body.get("longitude"), "Kinh độ", -180, 180)
        if latitude == longitude == 0:
            raise ApiError("Tọa độ trạm (0, 0) không hợp lệ.")
        if (existing is not None and (latitude, longitude) == coordinate_pair(existing) and
                location_json(existing)["location_status"] != "unavailable"):
            # The admin form submits all fields even when only the name changed.
            source = location_source(existing.get("location_source"))
            updated_at = existing.get("location_updated_at")
        else:
            source, updated_at = "manual", current_time().replace(tzinfo=None)
    else:
        position = coordinate_pair(existing)
        latitude, longitude = position if position else (None, None)
        source = location_source(existing.get("location_source"))
        updated_at = existing.get("location_updated_at")
    return {"device_id": device_id, "name": name.strip(), "enabled": enabled,
            "latitude": latitude, "longitude": longitude,
            "location_source": source, "location_updated_at": updated_at}

@app.post("/api/devices")
@admin_required
def add_device():
    data = device_payload(request.get_json(silent=True))
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT device_id FROM devices WHERE device_id=%s", (data["device_id"],))
        if cursor.fetchone():
            raise ApiError("Mã thiết bị đã tồn tại.", 409, "device_exists")
        cursor.execute("INSERT INTO devices (device_id,name,latitude,longitude,enabled,location_source,location_updated_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                       tuple(data[key] for key in ("device_id", "name", "latitude", "longitude", "enabled", "location_source", "location_updated_at")))
        connection.commit()
    data.update(location_json(data))
    return jsonify(data), 201

@app.put("/api/devices/<device_id>")
@admin_required
def update_device(device_id):
    valid_device_id(device_id)
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiError("Nội dung phải là JSON object.")
    if body.get("device_id", device_id) != device_id:
        raise ApiError("Không thể thay đổi mã thiết bị.")
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT * FROM devices WHERE device_id=%s", (device_id,))
        existing = cursor.fetchone()
        if not existing:
            raise ApiError("Không tìm thấy thiết bị.", 404, "device_not_found")
        existing["enabled"] = bool(existing["enabled"])
        data = device_payload(body, existing)
        cursor.execute("UPDATE devices SET name=%s,latitude=%s,longitude=%s,enabled=%s,location_source=%s,location_updated_at=%s WHERE device_id=%s",
                       (data["name"], data["latitude"], data["longitude"], data["enabled"], data["location_source"], data["location_updated_at"], device_id))
        connection.commit()
    data.update(location_json(data))
    return jsonify(data)

@app.delete("/api/devices/<device_id>")
@admin_required
def archive_device(device_id):
    valid_device_id(device_id)
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT device_id FROM devices WHERE device_id=%s", (device_id,))
        if not cursor.fetchone():
            raise ApiError("Không tìm thấy thiết bị.", 404, "device_not_found")
        cursor.execute("UPDATE devices SET enabled=FALSE WHERE device_id=%s", (device_id,))
        connection.commit()
    return jsonify(device_id=device_id, enabled=False, message="Đã tạm ngưng thiết bị; lịch sử được giữ nguyên.")

@app.get("/api/sensor/latest")
def get_latest_data():
    where, parameters = filter_arguments()
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT * FROM sensor_logs"+where+" ORDER BY id DESC LIMIT 1", parameters)
        row = cursor.fetchone()
    if not row:
        raise ApiError("Chưa có dữ liệu đo cho điểm này.", 404, "no_data")
    return jsonify(reading_json(row))

@app.get("/api/sensor/history")
def get_history():
    where, parameters = filter_arguments()
    limit = request_limit()
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT * FROM sensor_logs"+where+" ORDER BY created_at DESC,id DESC LIMIT %s", parameters+[limit])
        rows = cursor.fetchall()
    return jsonify([reading_json(row) for row in reversed(rows)])

# Tab Cảnh báo/chuông/thông báo nền: từ mức "Rất thận trọng" (heat_levels.ALERT_LIST_MIN).
ALERT_LIST_HEAT_INDEX = heat_levels.ALERT_LIST_MIN
# Hai bản tin vượt ngưỡng của cùng một trạm cách nhau không quá 30 phút thuộc cùng một đợt nóng.
ALERT_EPISODE_GAP = timedelta(minutes=30)
ALERT_SCAN_ROWS = 5000


def alert_episodes(readings, limit):
    """Gộp bản tin vượt ngưỡng (mới nhất trước) thành từng đợt của mỗi trạm.

    Mỗi đợt giữ dạng một bản đo (để app/web cũ vẫn đọc được) lấy từ bản tin có chỉ số cao nhất,
    thêm started_at/ended_at/readings; created_at là thời điểm mới nhất của đợt.
    """
    episodes, current = [], {}
    for reading in readings:
        at = local_datetime(reading["created_at"])
        episode = current.get(reading["device_id"])
        if episode and at is not None and episode["_start"] - at <= ALERT_EPISODE_GAP:
            episode["_start"] = at
            episode["readings"] += 1
            if reading["heat_index"] > episode["peak"]["heat_index"]:
                episode["peak"] = reading
            continue
        episode = {"_start": at, "_end": at, "readings": 1, "peak": reading}
        current[reading["device_id"]] = episode
        episodes.append(episode)
    result = []
    for episode in episodes[:limit]:
        ended = iso_datetime(episode["_end"])
        result.append({**episode["peak"], "peak_at": episode["peak"]["created_at"], "created_at": ended,
                       "started_at": iso_datetime(episode["_start"]), "ended_at": ended,
                       "readings": episode["readings"]})
    return result


@app.get("/api/alerts")
def alerts():
    """Các đợt nóng (chỉ số từ mức "Rất thận trọng", 32 °C), mới nhất trước.

    Mặc định bỏ trạm mô phỏng để chúng không làm ngập danh sách; thêm include_simulated=1 để lấy cả,
    hoặc chỉ định device_id (xem cảnh báo của đúng một trạm).
    """
    where, parameters = filter_arguments()
    where += (" AND " if where else " WHERE ")+"(heat_index >= %s OR heat_index IS NULL)"
    parameters = list(parameters) + [ALERT_LIST_HEAT_INDEX]
    if not request.args.get("device_id") and request.args.get("include_simulated") != "1":
        real_where, real_params = real_device_filter(VIRTUAL_IDS, LEGACY_PREFIX)
        where += " AND " + real_where
        parameters += list(real_params)
    limit = request_limit()
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT * FROM sensor_logs"+where+" ORDER BY created_at DESC,id DESC LIMIT %s",
                       parameters+[min(ALERT_SCAN_ROWS, limit * 50)])
        rows = cursor.fetchall()
    readings = [reading_json(row) for row in rows]
    hot = [row for row in readings if row["heat_index"] is not None and row["heat_index"] >= ALERT_LIST_HEAT_INDEX]
    return jsonify(alert_episodes(hot, limit))


@app.get("/api/alerts/stream")
def alerts_stream():
    """Luồng Server-Sent Events (SSE) đẩy cảnh báo nóng bức theo thời gian thực."""
    device_id = request.args.get("device_id")
    if device_id:
        valid_device_id(device_id)
    subscriber = queue.Queue(maxsize=64)
    with _alert_lock:
        _alert_subscribers.add(subscriber)

    def generate():
        try:
            hello = json.dumps({"status": "live", "server_time": current_time().isoformat(timespec="seconds")}, ensure_ascii=False)
            yield f"event: connected\ndata: {hello}\n\n"
            while True:
                try:
                    payload = subscriber.get(timeout=20)
                except queue.Empty:
                    yield ": keepalive\n\n"
                    continue
                event, payload = payload
                if device_id and payload.get("device_id") != device_id:
                    continue
                yield f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        finally:
            with _alert_lock:
                _alert_subscribers.discard(subscriber)

    headers = {
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
        "Connection": "keep-alive",
    }
    return Response(stream_with_context(generate()), mimetype="text/event-stream", headers=headers)

def load_model_evaluation_report():
    metrics_file = Path(__file__).resolve().parent / "ml" / "evaluation_metrics.json"
    if not metrics_file.is_file():
        return None
    try:
        report = json.loads(metrics_file.read_text(encoding="utf-8"))
        if not isinstance(report, dict) or "metrics" not in report:
            return None
        return report
    except (OSError, ValueError):
        return None


def forecast_model_metadata():
    report = load_model_evaluation_report()
    if not report or report.get("source") == "synthetic":
        return (
            "experimental",
            "Mô hình hiện tại được huấn luyện bằng dữ liệu mô phỏng; cần đánh giá bằng dữ liệu thực tế.",
        )
    overall = (report.get("metrics") or {}).get("overall") or {}
    mae, rmse, r2 = overall.get("mae"), overall.get("rmse"), overall.get("r2")
    scores = (f"MAE {mae:.2f} °C · RMSE {rmse:.2f} °C · R² {r2:.2f}"
              if all(isinstance(v, (int, float)) for v in (mae, rmse, r2)) else "")
    if report.get("source") == "mysql":
        # train_model.py đọc MySQL đã bỏ trạm mô phỏng: chỉ số đo trên số đo cảm biến thật.
        note = "Mô hình LSTM huấn luyện và đánh giá trên số đo cảm biến thật (MySQL)"
        note += f" ({scores})." if scores else "."
    else:
        # Tệp CSV đi kèm (phu_hoa_tdm_45d.csv) là Open-Meteo + dao động mô phỏng, xem README.
        note = ("Mô hình LSTM huấn luyện nền trên dữ liệu khí tượng dài hạn, tinh chỉnh trên dữ liệu mô phỏng "
                "(Open-Meteo + dao động giả lập)")
        note += (f"; {scores} đo trên dữ liệu mô phỏng, chưa kiểm chứng trên cảm biến thật." if scores
                 else "; chưa kiểm chứng trên cảm biến thật.")
    return "trained", note


@app.get("/api/model/metrics")
def model_metrics():
    report = load_model_evaluation_report()
    if report is None:
        return jsonify(
            available=False,
            message="Chưa có báo cáo đánh giá. Chạy train_model.py để tạo chỉ số MAE, RMSE và R².",
        )
    return jsonify(available=True, **report)


@app.get("/api/model/real-data-status")
def model_real_data_status():
    """Trạm IoT thật đã có bao nhiêu giờ liên tục: đủ dự báo chưa, đủ đánh giá LSTM chưa (chỉ đọc)."""
    now = datetime.now(LOCAL_TZ).replace(tzinfo=None)
    with database() as connection, connection.cursor() as cursor:
        report = real_data_status_report(cursor, VIRTUAL_IDS, LEGACY_PREFIX, now)
    return jsonify(**report)


def impute_missing_hours(rows, latest):
    """Bù các giờ khuyết nhỏ trong chuỗi 12 giờ bằng nội suy tuyến tính thuần trên số đo cảm biến."""
    if not latest:
        return rows, 0
    seen = local_datetime(latest.get("created_at"))
    if not seen:
        return rows, 0
    end_hour = seen.replace(minute=0, second=0, microsecond=0)
    target_hours = [end_hour - timedelta(hours=i) for i in range(12)]

    by_hour = {}
    for row in rows or []:
        h = local_datetime(row.get("hour"))
        if h is not None:
            by_hour[h.replace(minute=0, second=0, microsecond=0)] = row

    if all(h in by_hour for h in target_hours):
        return [by_hour[h] for h in target_hours], 0

    filled = [by_hour.get(h) for h in target_hours]
    imputed_count = 0

    # Nội suy tuyến tính cho khoảng trống nhỏ còn sót lại nếu có hai đầu mút cảm biến thật
    for idx in range(len(filled)):
        if filled[idx] is not None:
            continue
        left = next((j for j in range(idx - 1, -1, -1) if filled[j] is not None), None)
        right = next((j for j in range(idx + 1, len(filled)) if filled[j] is not None), None)
        if left is not None and right is not None and (right - left) <= 3:
            ratio = (idx - left) / (right - left)
            l_hi = float(filled[left].get("heat_index") or calculate_heat_index(float(filled[left]["temperature"]), float(filled[left]["humidity"])))
            r_hi = float(filled[right].get("heat_index") or calculate_heat_index(float(filled[right]["temperature"]), float(filled[right]["humidity"])))
            interp_hi = round(l_hi + ratio * (r_hi - l_hi), 1)
            filled[idx] = {
                "hour": target_hours[idx].strftime("%Y-%m-%d %H:00:00"),
                "temperature": filled[left].get("temperature"),
                "humidity": filled[left].get("humidity"),
                "heat_index": interp_hi,
                "imputed": True,
            }
            imputed_count += 1

    if any(item is None for item in filled):
        return rows, 0
    return filled, imputed_count


@app.get("/api/sensor/forecast")
def get_ai_forecast():
    device_id = request.args.get("device_id")
    if device_id:
        valid_device_id(device_id)
    allow_imputation = (
        request.args.get("allow_imputation") == "1"
        or os.getenv("FORECAST_IMPUTATION", "0") == "1"
    )
    with database() as connection, connection.cursor() as cursor:
        if not device_id:
            # Không chỉ định trạm: ưu tiên trạm IoT thật gửi gần nhất, chỉ dùng trạm mô phỏng
            # khi chưa có trạm thật nào (trạm ảo gửi dày nên thường là bản ghi mới nhất).
            cursor.execute("""SELECT device_id FROM sensor_logs GROUP BY device_id
                ORDER BY MAX(id) DESC""")
            candidates = [row["device_id"] for row in cursor.fetchall()]
            if not candidates:
                raise ApiError("Chưa có dữ liệu để dự báo.", 422, "insufficient_data")
            device_id = next((item for item in candidates if not is_virtual(item)), candidates[0])
        cursor.execute("""SELECT DATE_FORMAT(created_at, '%%Y-%%m-%%d %%H:00:00') AS hour,
            AVG(temperature) AS temperature, AVG(humidity) AS humidity,
            AVG(heat_index) AS heat_index FROM sensor_logs
            WHERE device_id=%s GROUP BY hour ORDER BY hour DESC LIMIT 12""", (device_id,))
        rows = cursor.fetchall()
        cursor.execute("SELECT * FROM sensor_logs WHERE device_id=%s ORDER BY id DESC LIMIT 1", (device_id,))
        latest = cursor.fetchone()

    imputed_hours = 0
    if allow_imputation and latest:
        rows, imputed_hours = impute_missing_hours(rows, latest)

    hourly = forecast_hourly(rows, latest)
    predictions = [point["heat_index"] for point in hourly]
    level, warning = warning_for(max(predictions))
    model_status, model_note = forecast_model_metadata()
    payload = dict(
        device_id=device_id,
        current_heat_index=reading_json(latest)["heat_index"],
        forecast_next_5_hours=predictions,
        hourly=hourly,
        warning_status=warning,
        warning_level=level,
        generated_at=datetime.now(LOCAL_TZ).isoformat(timespec="seconds"),
        model_status=model_status,
        model_note=model_note,
        imputed_hours=imputed_hours,
        data_source="sensor+linear_imputation" if imputed_hours > 0 else "sensor",
        # Trạm mô phỏng: chuỗi đầu vào là số liệu giả lập, giao diện phải ghi rõ.
        simulated=is_virtual(device_id),
    )
    payload["advisory"] = health_advisory(heat_index=max(predictions))
    return jsonify(**payload)


def forecast_hourly(rows, latest):
    if len(rows) != 12 or not latest:
        raise ApiError("Cần đủ 12 giờ dữ liệu liên tiếp của điểm đo để dự báo 5 giờ tiếp theo.", 422, "insufficient_data")
    hours = [local_datetime(row["hour"]) for row in rows]
    if any(hour is None for hour in hours) or any(hours[index]-hours[index+1] != timedelta(hours=1) for index in range(11)):
        raise ApiError("Dữ liệu theo giờ bị thiếu. Cần 12 giờ liên tiếp để dự báo.", 422, "insufficient_data")
    seen = local_datetime(latest["created_at"])
    if not seen or datetime.now(LOCAL_TZ)-seen > timedelta(hours=2):
        raise ApiError("Dữ liệu gần nhất đã quá 2 giờ; chờ điểm đo cập nhật trước khi dự báo.", 422, "stale_data")
    try:
        predictions = run_lstm_forecast(rows)
    except ForecastUnavailable as error:
        raise ApiError(str(error), 503, "model_unavailable") from None
    return [{"time": iso_datetime(hours[0]+timedelta(hours=index+1)), "heat_index": value}
            for index, value in enumerate(predictions)]


def route_station_forecast(station):
    # Keep measurements from a previous site out of the forecast of a mobile station.
    lat, lon = station["latitude"], station["longitude"]
    with database() as connection, connection.cursor() as cursor:
        cursor.execute("""SELECT DATE_FORMAT(created_at, '%%Y-%%m-%%d %%H:00:00') AS hour,
            AVG(temperature) AS temperature, AVG(humidity) AS humidity,
            AVG(heat_index) AS heat_index FROM sensor_logs
            WHERE device_id=%s AND created_at >= %s AND created_at <= %s
            AND latitude BETWEEN %s AND %s AND longitude BETWEEN %s AND %s
            AND location_source IN ('gps','gnss') AND COALESCE(gps_valid, 1) = 1
            AND TIMESTAMPDIFF(SECOND, location_updated_at, created_at) BETWEEN 0 AND 120
            GROUP BY hour ORDER BY hour DESC LIMIT 12""",
            (station["device_id"], current_time().replace(tzinfo=None) - timedelta(hours=12),
             local_datetime(station["latest"]["created_at"]).replace(tzinfo=None),
             lat - .003, lat + .003, lon - .003, lon + .003))
        rows = cursor.fetchall()
    try:
        return forecast_hourly(rows, station["latest"])
    except ApiError:
        return []

def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        client.subscribe(MQTT_TOPIC)
        app.logger.info("MQTT connected")

def coordinate_pair(values):
    """Chỉ nhận một cặp vị trí đầy đủ; không ghép hai nguồn tọa độ."""
    try:
        position = (finite_number(values.get("latitude"), "Vĩ độ", -90, 90),
                    finite_number(values.get("longitude"), "Kinh độ", -180, 180))
        return position if position != (0, 0) else None
    except ApiError:
        return None


def incoming_location(values, received_at, is_gps):
    """Position and the time of its fix, rather than the time of telemetry."""
    position = coordinate_pair(values)
    if position is None:
        return None
    source = values.get("location_source")
    source = source.strip().lower() if isinstance(source, str) else None
    if is_gps:
        if values.get("gps_valid") is not True or source not in (*GPS_SOURCES, "gnss", None):
            return None
        source = "gps"
    elif source not in ("lbs", "gnss"):
        return None
    try:
        max_age = 120 if source != "lbs" else LOCATION_MAX_AGE_SECONDS
        age = finite_number(values.get("location_age_s", 0), "Tuổi vị trí", 0, max_age)
    except ApiError:
        return None
    fixed_at = (received_at-timedelta(seconds=age)).replace(tzinfo=None)
    return (*position, source, fixed_at)


def saved_location(device):
    saved = location_json(device or {})
    if saved["location_status"] == "unavailable":
        return None, None, "unknown", None
    stamp = local_datetime(saved["location_updated_at"])
    return (saved["latitude"], saved["longitude"], saved["location_source"],
            stamp.replace(tzinfo=None))


def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode("utf-8"))
        device_id = valid_device_id(data.get("device_id"))
        has_reading = "temperature" in data or "humidity" in data
        if has_reading:
            temperature = finite_number(data.get("temperature"), "Nhiệt độ", -80, 100)
            humidity = finite_number(data.get("humidity"), "Độ ẩm", 0, 100)
        pending = data.get("location_pending", False)
        if not isinstance(pending, bool):
            raise ApiError("location_pending phải là true hoặc false.")
        raw_source = data.get("location_source")
        is_gps = ("gps_valid" in data or
                  isinstance(raw_source, str) and raw_source.strip().lower() in GPS_SOURCES)
        satellites = data.get("satellites")
        if type(satellites) is not int or not 0 <= satellites <= 99:
            satellites = None
        with database() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT * FROM devices WHERE device_id=%s FOR UPDATE", (device_id,))
            device = cursor.fetchone()
            if device and not device["enabled"]:
                return
            received_at = current_time()
            incoming_position = incoming_location(data, received_at, is_gps)
            gps_valid = incoming_position is not None if is_gps else None
            previous = saved_location(device)
            coordinates_sent = any(key in data and (not is_gps or data[key] is not None)
                                   for key in ("latitude", "longitude"))
            if incoming_position is None and coordinates_sent:
                app.logger.warning("MQTT %s: vị trí/tuổi vị trí thiếu hoặc không hợp lệ; giữ vị trí đã lưu.", device_id)
            if incoming_position is not None and previous[3] is not None:
                lower_priority = (previous[2] == "gps" and incoming_position[2] != "gps" or
                                  previous[2] == "gnss" and incoming_position[2] == "lbs")
                older_same_source = incoming_position[2] == previous[2] and incoming_position[3] < previous[3]
                if lower_priority or older_same_source:
                    incoming_position = None
            pending = pending or incoming_position is None
            if not is_gps and previous[2] == "gps":
                pending = bool(device.get("location_pending", True))
            latitude, longitude, source, fixed_at = incoming_position or previous
            if not device:
                cursor.execute("INSERT INTO devices (device_id,name,latitude,longitude,location_source,location_updated_at) VALUES (%s,%s,%s,%s,%s,%s)",
                               (device_id, device_id, latitude, longitude, source, fixed_at))
            elif incoming_position is not None:
                cursor.execute("UPDATE devices SET latitude=%s,longitude=%s,location_source=%s,location_updated_at=%s WHERE device_id=%s",
                               (latitude, longitude, source, fixed_at, device_id))
            # Remember an unsuccessful/new positioning attempt independently of
            # sensor timestamps. Keep the last trusted pair and its original age.
            if not device or bool(device.get("location_pending", True)) != pending:
                cursor.execute("UPDATE devices SET location_pending=%s WHERE device_id=%s", (pending, device_id))
            received_at_db = received_at.replace(tzinfo=None)
            if is_gps:
                cursor.execute("UPDATE devices SET gps_valid=%s,satellites=%s,gps_reported_at=%s WHERE device_id=%s",
                               (gps_valid, satellites, received_at_db, device_id))
            diagnostics = extract_hardware_diagnostics(data)
            if diagnostics is not None:
                cursor.execute(
                    """INSERT INTO device_diagnostics (device_id, payload, updated_at)
                    VALUES (%s, %s, %s)
                    ON DUPLICATE KEY UPDATE payload=VALUES(payload), updated_at=VALUES(updated_at)""",
                    (device_id, json.dumps(diagnostics, ensure_ascii=False), received_at_db),
                )
            alert_event = None
            reading_event = None
            if has_reading:
                hi = calculate_heat_index(temperature, humidity)
                rain_detected, dust_ug_m3 = environment_readings(data)
                cursor.execute("""INSERT INTO sensor_logs
                (device_id,temperature,humidity,heat_index,latitude,longitude,created_at,location_source,location_updated_at,gps_valid,satellites,
                 rain_detected,dust_ug_m3)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                               (device_id, temperature, humidity, hi, latitude, longitude,
                                received_at_db, source, fixed_at, gps_valid, satellites if is_gps else None,
                                rain_detected, dust_ug_m3))
                reading_event = reading_json({
                    "id": cursor.lastrowid,
                    "device_id": device_id,
                    "device_name": station_display_name(device.get("name") if device else None, device_id),
                    "temperature": temperature,
                    "humidity": humidity,
                    "heat_index": hi,
                    "latitude": latitude,
                    "longitude": longitude,
                    "location_source": source,
                    "location_updated_at": fixed_at,
                    "gps_valid": gps_valid,
                    "satellites": satellites if is_gps else None,
                    "rain_detected": rain_detected,
                    "dust_ug_m3": dust_ug_m3,
                    "created_at": received_at_db,
                })
                if hi >= ALERT_LIST_HEAT_INDEX:
                    alert_event = reading_event
            connection.commit()
            if alert_event is not None:
                publish_realtime_alert(alert_event)
            else:
                # Mọi bản tin khác: báo cho giao diện tải lại số đo & chẩn đoán phần cứng ngay.
                publish_realtime_event("reading", {
                    "device_id": device_id,
                    "received_at": received_at.isoformat(timespec="seconds"),
                })
            if reading_event is not None and not is_virtual(device_id):
                # không gửi Telegram/Zalo cho trạm ảo; tự kiểm tra ngưỡng (heat_levels.push_threshold) bên trong.
                dispatch_alert_async(device_id, reading_event)
            app.logger.info("MQTT saved device=%s location=%s pending=%s received_at=%s",
                            device_id, source, pending, received_at.isoformat())
    except (ValueError, TypeError, AttributeError, ApiError, pymysql.MySQLError):
        app.logger.exception("Không thể nhận bản tin MQTT")

def start_mqtt():
    """Chỉ kết nối khi khởi chạy máy chủ, không có tác dụng phụ lúc import/test."""
    global mqtt_client
    if os.getenv("MQTT_ENABLED", "1").lower() in ("0", "false", "no"):
        return
    try:
        import paho.mqtt.client as mqtt
        mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        mqtt_client.on_connect = on_connect
        mqtt_client.on_message = on_message
        if MQTT_USERNAME:
            mqtt_client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD or None)
        if MQTT_TLS:
            mqtt_client.tls_set(ca_certs=MQTT_CA_CERTS)
        mqtt_client.connect_async(MQTT_BROKER, MQTT_PORT, 60)
        mqtt_client.loop_start()
    except (ImportError, OSError):
        app.logger.exception("MQTT chưa sẵn sàng; REST API vẫn hoạt động")

def start_virtual_devices():
    """VIRTUAL_DEVICES=1: chạy 8 trạm ảo rải quanh trạm thật (xa nhất 1,2 km) trong luồng nền."""
    if os.getenv("VIRTUAL_DEVICES", "0").lower() not in ("1", "true", "yes"):
        return None
    import sys
    try:
        from . import virtual_devices
    except ImportError:
        import virtual_devices
    api = sys.modules[__name__]

    def env_number(name, default, minimum, maximum, cast=float):
        # Giá trị sai trong .env không được làm Flask dừng; dùng mặc định và báo log.
        raw = os.getenv(name, "").strip()
        if not raw:
            return default
        try:
            value = cast(float(raw)) if cast is int else cast(raw)
            if not math.isfinite(value):
                raise ValueError
        except ValueError:
            app.logger.warning("%s=%r không hợp lệ, dùng mặc định %s.", name, raw, default)
            return default
        clamped = min(maximum, max(minimum, value))
        if clamped != value:
            app.logger.warning("%s=%s ngoài khoảng %s–%s, dùng %s.", name, raw, minimum, maximum, clamped)
        return clamped

    center = None
    if os.getenv("VIRTUAL_CENTER", "").strip():
        try:
            lat, lon = (float(part) for part in os.getenv("VIRTUAL_CENTER").split(","))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
            center = (lat, lon)
        except ValueError:
            app.logger.warning("VIRTUAL_CENTER=%r phải có dạng LAT,LON; bỏ qua, đặt quanh trạm thật.",
                               os.getenv("VIRTUAL_CENTER"))
    anchor_id = (os.getenv("VIRTUAL_AROUND") or "").strip() or None
    if anchor_id and virtual_devices.is_virtual(anchor_id):
        app.logger.warning("VIRTUAL_AROUND=%s là trạm ảo; bỏ qua, dùng trạm thật gần nhất.", anchor_id)
        anchor_id = None
    stop = threading.Event()
    thread = threading.Thread(
        target=virtual_devices.run_forever, name="virtual-devices", daemon=True,
        kwargs=dict(api=api, stop_event=stop,
                    interval=env_number("VIRTUAL_INTERVAL", 30, 5, 100, int),
                    radius_m=env_number("VIRTUAL_RADIUS_M", 1200.0, 100.0, 5000.0),
                    anchor_id=anchor_id,
                    center=center, logger=app.logger))
    thread.start()
    app.logger.info("Đã bật 8 trạm ảo quanh trạm thật (VIRTUAL_DEVICES=1)")
    return stop


init_rain_routes(app, load_devices, route_station_forecast)


if __name__ == "__main__":
    start_mqtt()
    start_virtual_devices()
    start_notify_bots(app.logger)
    start_voice_warm_up(app.logger)
    from ngrok_tunnel import start_ngrok
    start_ngrok(int(os.getenv("PORT", "5000")), app.logger)
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG", "0")=="1", use_reloader=False, threaded=True)
