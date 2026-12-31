import 'sensor.dart';

class ForecastSlot {
  const ForecastSlot({
    required this.offset,
    required this.targetTime,
    required this.hourKey,
    required this.timeLabel,
    required this.dateLabel,
    required this.crossesMidnight,
  });

  final int offset;
  final DateTime targetTime;
  final String hourKey;
  final String timeLabel;
  final String dateLabel;
  final bool crossesMidnight;
}

String _pad2(int value) => value.toString().padLeft(2, '0');

/// Khóa theo giờ địa phương `YYYY-MM-DDTHH` để đối chiếu chính xác kể cả khi qua ngày mới.
String hourKeyOf(DateTime dt) =>
    '${dt.year}-${_pad2(dt.month)}-${_pad2(dt.day)}T${_pad2(dt.hour)}';

/// Sinh đúng 5 mốc giờ dự báo tương lai (+1h .. +5h) từ thời điểm [now].
List<ForecastSlot> buildForecastSlots(DateTime now) {
  final base = DateTime(now.year, now.month, now.day, now.hour);
  return List.generate(5, (i) {
    final offset = i + 1;
    final target = base.add(Duration(hours: offset));
    final crossesMidnight =
        target.year != base.year ||
        target.month != base.month ||
        target.day != base.day;
    return ForecastSlot(
      offset: offset,
      targetTime: target,
      hourKey: hourKeyOf(target),
      timeLabel: '${_pad2(target.hour)}:00',
      dateLabel: '${_pad2(target.day)}/${_pad2(target.month)}',
      crossesMidnight: crossesMidnight,
    );
  });
}

class CurrentWeather {
  CurrentWeather.fromJson(Map<String, dynamic> json)
    : rawTime = json['time'] as String,
      timestamp = DateTime.tryParse(json['time'] as String)?.toLocal(),
      time = (json['time'] as String).substring(11, 16),
      temperature = number(json['temperature']),
      humidity = number(json['humidity']),
      rainDetected = json['rain_detected'] is bool
          ? json['rain_detected'] as bool
          : null,
      icon = json['icon'] as String,
      description = json['description'] as String;

  final String rawTime, time, icon, description;
  final DateTime? timestamp;
  final double? temperature, humidity;

  /// Cảm biến mưa của trạm: có mưa / không mưa; null khi trạm không báo.
  /// HeatWatch không dự báo mưa nên không có "khả năng mưa".
  final bool? rainDetected;

  String get hourKey => rawTime.length >= 13
      ? rawTime.substring(0, 13)
      : (timestamp != null ? hourKeyOf(timestamp!) : '');
}

double? computeHeatIndex(double? tempC, double? humidity) {
  if (tempC == null || humidity == null) return null;
  final tF = tempC * 1.8 + 32.0;
  var hiF = 0.5 * (tF + 61.0 + ((tF - 68.0) * 1.2) + (humidity * 0.094));
  if (hiF >= 80.0) {
    hiF =
        -42.379 +
        2.04901523 * tF +
        10.14333127 * humidity -
        0.22475541 * tF * humidity -
        0.00683783 * tF * tF -
        0.05481717 * humidity * humidity +
        0.00122874 * tF * tF * humidity +
        0.00085282 * tF * humidity * humidity -
        0.00000199 * tF * tF * humidity * humidity;
  }
  return double.parse(((hiF - 32.0) / 1.8).toStringAsFixed(1));
}

class LocalWeather {
  LocalWeather.fromJson(Map<String, dynamic> json)
    : source = json['source'] as String? ?? 'ESP32',
      simulated = json['simulated'] == true,
      current = CurrentWeather.fromJson(
        json['current'] as Map<String, dynamic>,
      ),
      hourly = (json['hourly'] is List)
          ? (json['hourly'] as List)
                .whereType<Map>()
                .map(
                  (e) => CurrentWeather.fromJson(Map<String, dynamic>.from(e)),
                )
                .toList()
          : const [];

  /// Nguồn số đo (mặc định trạm cảm biến ESP32).
  final String source;

  /// Máy chủ chỉ có trạm mô phỏng gần đó: số liệu không phải cảm biến thật.
  final bool simulated;
  final CurrentWeather current;
  final List<CurrentWeather> hourly;
}
