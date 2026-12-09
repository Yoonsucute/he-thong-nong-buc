import 'sensor.dart';

class CurrentWeather {
  CurrentWeather.fromJson(Map<String, dynamic> json)
    : time = (json['time'] as String).substring(11, 16),
      temperature = number(json['temperature']),
      humidity = number(json['humidity']),
      rainProbability = number(json['rain_probability']),
      icon = json['icon'] as String,
      description = json['description'] as String,
      rainUntil = (json['rain_until'] as String?)?.substring(11, 16);

  final String time, icon, description;
  final String? rainUntil;
  final double? temperature, humidity, rainProbability;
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
    : source = json['source'] as String? ?? 'Open-Meteo',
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

  /// "Open-Meteo", hoặc "MET Norway" khi Open-Meteo không phản hồi.
  final String source;
  final CurrentWeather current;
  final List<CurrentWeather> hourly;
}
