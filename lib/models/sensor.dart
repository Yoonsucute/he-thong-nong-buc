double? number(Object? value) {
  final parsed = value is num ? value.toDouble() : double.tryParse('$value');
  return parsed != null && parsed.isFinite ? parsed : null;
}

DateTime? parseTime(Object? value) {
  if (value == null || '$value'.isEmpty) return null;
  return DateTime.tryParse('$value')?.toLocal();
}

String displayTime(DateTime? value, {bool date = true}) {
  if (value == null) return 'Chưa có thời gian cập nhật';
  String pad(int n) => n.toString().padLeft(2, '0');
  final time = '${pad(value.hour)}:${pad(value.minute)}';
  return date
      ? '$time · ${pad(value.day)}/${pad(value.month)}/${value.year}'
      : time;
}

String measurement(double? value, [String unit = '°C']) =>
    value == null ? '—' : '${value.toStringAsFixed(1)} $unit';

String relativeUpdate(DateTime? value, {DateTime? now}) {
  if (value == null) return 'Chưa có số đo';
  final seconds = (now ?? DateTime.now())
      .difference(value)
      .inSeconds
      .clamp(0, 999999999);
  if (seconds < 5) return 'Cập nhật vừa xong';
  if (seconds < 60) return 'Cập nhật $seconds giây trước';
  if (seconds < 3600) return 'Cập nhật ${seconds ~/ 60} phút trước';
  if (seconds < 86400) return 'Cập nhật ${seconds ~/ 3600} giờ trước';
  return 'Cập nhật ${seconds ~/ 86400} ngày trước';
}

// Ngưỡng thống nhất với cấu hình cảnh báo của máy chủ đồ án.
final _boardCode = RegExp(r'^ESP32[\s_-]*0*(\d+)$', caseSensitive: false);
final _virtualCode = RegExp(r'^VIRTUAL[\s_-]*0*(\d+)$', caseSensitive: false);

final _simulatedWords = RegExp(r'mô phỏng|simulated', caseSensitive: false);

/// Tên hiển thị của trạm đo: không hiện mã mạch "ESP32_01" mà ghi "Trạm 01".
/// Tên người quản trị đặt riêng thì giữ nguyên.
///
/// [simulated]: trạm ảo (máy chủ gắn cờ `is_virtual`, ví dụ ESP32_11..18)
/// sinh số liệu giả lập nên luôn ghi "Trạm mô phỏng 11", tên riêng thì thêm
/// "(mô phỏng)", để không ai nhầm với trạm IoT thật. "VIRTUAL_02" luôn là
/// trạm mô phỏng.
String stationLabel(String nameOrId, {bool simulated = false}) {
  final text = nameOrId.trim();
  final virtual = _virtualCode.firstMatch(text);
  if (virtual != null) {
    return 'Trạm mô phỏng ${virtual.group(1)!.padLeft(2, '0')}';
  }
  final board = _boardCode.firstMatch(text);
  if (board != null) {
    final number = board.group(1)!.padLeft(2, '0');
    return simulated ? 'Trạm mô phỏng $number' : 'Trạm $number';
  }
  if (simulated && text.isNotEmpty && !_simulatedWords.hasMatch(text)) {
    return '$text (mô phỏng)';
  }
  return text;
}

/// Thang chỉ số nóng bức NOAA / National Weather Service (°C). Phải khớp
/// backend/heat_levels.py (backend/test_heat_levels.py kiểm tra file này).
/// Mức: 0 An toàn, 1 Thận trọng, 2 Rất thận trọng, 3 Nguy hiểm,
/// 4 Cực kỳ nguy hiểm; -1 chưa có số.
const kHeatLevelThresholds = <double>[27, 32, 41, 54];

/// Từ mức này (Rất thận trọng, 32 °C) tính là cảnh báo: tab Cảnh báo, chuông,
/// thông báo nền.
const kAlertLevel = 2;

/// Từ mức này (Nguy hiểm, 41 °C) là nóng nguy hiểm.
const kDangerLevel = 3;

int warningLevel(double? heatIndex) => heatIndex == null
    ? -1
    : kHeatLevelThresholds.where((start) => heatIndex >= start).length;

bool isHeatAlert(double? heatIndex) => warningLevel(heatIndex) >= kAlertLevel;

String warningText(int level) => switch (level) {
  4 => 'Cực kỳ nguy hiểm',
  3 => 'Nguy hiểm',
  2 => 'Rất thận trọng',
  1 => 'Thận trọng',
  0 => 'An toàn',
  _ => 'Chưa có dữ liệu',
};

String describeLocation(String source) => switch (source) {
  'lbs' => 'Vị trí ước lượng qua mạng 4G',
  'gps' => 'GPS ATGM336H',
  'gnss' => 'Vị trí GPS/GNSS',
  'manual' => 'Vị trí lắp đặt',
  _ => 'Vị trí đã lưu',
};

class Reading {
  Reading.fromJson(Map<String, dynamic> json)
    : deviceId = '${json['device_id'] ?? ''}',
      temperature = number(json['temperature']),
      humidity = number(json['humidity']),
      heatIndex = number(json['heat_index']),
      latitude = number(json['latitude']),
      longitude = number(json['longitude']),
      createdAt = parseTime(json['created_at']),
      locationSource = '${json['location_source'] ?? 'unknown'}',
      locationUpdatedAt = parseTime(json['location_updated_at']),
      rainDetected = json['rain_detected'] is bool
          ? json['rain_detected'] as bool
          : null,
      dust = number(json['dust_ug_m3']),
      dustCalibrated = json['dust_calibrated'] == true,
      startedAt = parseTime(json['started_at']),
      endedAt = parseTime(json['ended_at']),
      alertReadings = (json['readings'] as num?)?.toInt();

  final String deviceId;
  final double? temperature, humidity, heatIndex, latitude, longitude;

  /// Số đo thật từ cảm biến mưa, bụi của ESP32 (null nếu chưa có/lỗi).
  final double? dust;

  /// Cảm biến bụi đã hiệu chuẩn chưa (máy chủ trả `dust_calibrated`). Chưa thì
  /// số bụi chỉ để tham khảo kỹ thuật, không dùng đánh giá chất lượng không khí.
  final bool dustCalibrated;
  final bool? rainDetected;
  bool get hasEnvironmentSensors => rainDetected != null || dust != null;
  final DateTime? createdAt;
  final String locationSource;
  final DateTime? locationUpdatedAt;

  /// Chỉ có ở /api/alerts: một phần tử là một đợt nóng của trạm (từ [startedAt]
  /// đến [endedAt], gồm [alertReadings] bản tin); [heatIndex] là chỉ số cao nhất.
  final DateTime? startedAt, endedAt;
  final int? alertReadings;
  bool get isAlertEpisode => startedAt != null && endedAt != null;
  int get level => warningLevel(heatIndex);
}

class Station {
  Station.fromJson(Map<String, dynamic> json)
    : id = '${json['device_id'] ?? ''}',
      name = stationLabel(
        '${json['name'] ?? json['device_id'] ?? 'Điểm đo'}',
        simulated: json['is_virtual'] == true,
      ),
      latitude = number(json['latitude']),
      longitude = number(json['longitude']),
      online = json['is_online'] == true,
      enabled = json['enabled'] != false && json['enabled'] != 0,
      isVirtual = json['is_virtual'] == true,
      lastSeen = parseTime(json['last_seen']),
      _locationSource = '${json['location_source'] ?? 'unknown'}',
      locationPending = json['location_pending'] == true,
      locationStatus = '${json['location_status'] ?? ''}',
      gpsValid = json['gps_valid'] is bool ? json['gps_valid'] as bool : null,
      satellites = json['satellites'] is int ? json['satellites'] as int : null,
      _locationUpdatedAt = parseTime(json['location_updated_at']),
      latest = json['latest'] is Map
          ? Reading.fromJson(Map<String, dynamic>.from(json['latest'] as Map))
          : null;

  /// [id]: mã thiết bị (ESP32_01) để gọi máy chủ; [name]: tên hiển thị
  /// ("Trạm 01"), không bao giờ là mã mạch.
  final String id, name;

  /// Mã thiết bị viết cho người đọc ("Trạm 01", trạm ảo "Trạm mô phỏng 11").
  String get code => stationLabel(id, simulated: isVirtual);
  final double? latitude, longitude;
  final bool online, enabled;

  /// Trạm ảo thử nghiệm (trạm 11..18): số liệu giả lập, giao diện luôn gắn
  /// nhãn "MÔ PHỎNG"; không gửi thông báo nền.
  final bool isVirtual;
  final DateTime? lastSeen;
  final String _locationSource;
  final bool locationPending;
  final String locationStatus;
  final bool? gpsValid;
  final int? satellites;
  final DateTime? _locationUpdatedAt;
  final Reading? latest;
  // Latitude and longitude must come from the same complete coordinate pair.
  // Never combine a saved latitude with a longitude from another reading.
  ({double latitude, double longitude, String source, DateTime? updatedAt})?
  get location {
    if (locationStatus == 'unavailable') return null;
    bool valid(double? lat, double? lng) =>
        lat != null &&
        lng != null &&
        lat.abs() <= 90 &&
        lng.abs() <= 180 &&
        (lat != 0 || lng != 0);
    if (valid(latitude, longitude)) {
      return (
        latitude: latitude!,
        longitude: longitude!,
        source: _locationSource,
        updatedAt: _locationUpdatedAt,
      );
    }
    if (valid(latest?.latitude, latest?.longitude)) {
      return (
        latitude: latest!.latitude!,
        longitude: latest!.longitude!,
        source: latest!.locationSource,
        updatedAt: latest!.locationUpdatedAt,
      );
    }
    return null;
  }

  double? get mapLatitude => location?.latitude;
  double? get mapLongitude => location?.longitude;
  String get locationSource => location?.source ?? _locationSource;
  DateTime? get locationUpdatedAt =>
      location == null ? _locationUpdatedAt : location!.updatedAt;
  bool get isLastKnown =>
      hasLocation &&
      locationSource != 'manual' &&
      (locationPending ||
          locationStatus == 'last_known' ||
          !online ||
          (locationUpdatedAt != null &&
              DateTime.now().difference(locationUpdatedAt!).inSeconds >
                  (locationSource == 'lbs' ? 600 : 120)));
  String get locationDescription {
    if (!hasLocation) {
      return gpsValid == false ? 'Chưa bắt được GPS' : 'Đang định vị';
    }
    // Trạm mô phỏng: tọa độ do máy chủ sinh, không có module GPS hay vệ tinh.
    if (isVirtual) return 'Vị trí mô phỏng';
    final fix = gpsValid == false
        ? ' · Chưa bắt được GPS'
        : locationSource == 'gps' && !isLastKnown && satellites != null
        ? ' · $satellites vệ tinh'
        : '';
    return '${isLastKnown ? 'Vị trí gần nhất · ' : ''}${describeLocation(locationSource)}$fix';
  }

  bool get hasLocation => location != null;
}

class Forecast {
  Forecast.fromJson(Map<String, dynamic> json)
    : values = (json['forecast_next_5_hours'] as List? ?? [])
          .map(number)
          .whereType<double>()
          .toList(),
      times = (json['hourly'] as List? ?? [])
          .map((item) => item is Map ? parseTime(item['time']) : null)
          .toList(),
      generatedAt = parseTime(json['generated_at']),
      modelStatus = '${json['model_status'] ?? ''}',
      modelNote = '${json['model_note'] ?? ''}',
      simulated = json['simulated'] == true;

  /// Dự báo chạy trên chuỗi số liệu của trạm mô phỏng (giả lập).
  final bool simulated;
  final List<double> values;
  final List<DateTime?> times;
  final DateTime? generatedAt;
  final String modelStatus, modelNote;
}
