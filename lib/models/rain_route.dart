import 'package:latlong2/latlong.dart';

import 'sensor.dart';

/// Mức nóng bức của đoạn đường: low < 32 °C, moderate 32–41 (Rất thận
/// trọng), high từ 41 (Nguy hiểm trở lên), theo thang NOAA của máy chủ.
enum RouteRisk {
  low('Thấp'),
  moderate('Rất thận trọng'),
  high('Nguy hiểm'),
  unknown('Chưa đủ dữ liệu');

  const RouteRisk(this.label);
  final String label;
  static RouteRisk fromJson(Object? value) =>
      values.where((risk) => risk.name == value).firstOrNull ?? unknown;
}

enum RouteHeatSource {
  esp32('esp32', 'Trạm đo (SHT31)'),
  // Trạm mô phỏng: chỉ để thử, không phải số đo cảm biến thật.
  simulated('simulated', 'Trạm mô phỏng'),
  lstm('lstm', 'Dự báo LSTM'),
  unknown('unknown', 'Chưa có nguồn');

  const RouteHeatSource(this.key, this.label);
  final String key, label;
  static RouteHeatSource fromJson(Object? value) =>
      values.where((source) => source.key == value).firstOrNull ?? unknown;
}

class RouteSegment {
  RouteSegment(Map<String, dynamic> data)
    : start = data['start_index'] as int,
      end = data['end_index'] as int,
      risk = RouteRisk.fromJson(data['risk']),
      source = RouteHeatSource.fromJson(data['heat_source']),
      passedAt = parseTime(data['passed_at']),
      measuredAt = parseTime(data['measured_at']),
      heatIndex = number(data['heat_index']),
      temperature = number(data['temperature']),
      humidity = number(data['humidity']),
      stationName = data['station_name'] as String?,
      stationDistanceKm = number(data['station_distance_km']);

  final int start, end;
  final RouteRisk risk;
  final RouteHeatSource source;
  final DateTime? passedAt, measuredAt;
  final double? heatIndex, temperature, humidity, stationDistanceKm;
  final String? stationName;
}

/// Một bước rẽ (maneuver) của tuyến, để dẫn đường từng bước.
class RouteStep {
  const RouteStep({
    required this.type,
    required this.beginIndex,
    required this.text,
    this.textEn = '',
    this.street = '',
    this.distanceKm = 0,
  });

  /// Trả về null nếu dữ liệu bước rẽ hỏng; tuyến vẫn dùng được, chỉ thiếu bước đó.
  static RouteStep? tryParse(Object? raw) {
    if (raw is! Map) return null;
    final begin = raw['begin_index'], type = raw['type'], text = raw['text'];
    if (begin is! int || type is! int || text is! String || text.isEmpty) {
      return null;
    }
    return RouteStep(
      type: type,
      beginIndex: begin,
      text: text,
      textEn: raw['text_en'] is String ? raw['text_en'] as String : '',
      street: raw['street'] is String ? raw['street'] as String : '',
      distanceKm: raw['distance_km'] is num
          ? (raw['distance_km'] as num).toDouble()
          : 0,
    );
  }

  /// Mã loại rẽ của Valhalla: 1-3 xuất phát, 4-6 đến nơi.
  final int type;

  /// Vị trí điểm bắt đầu bước này trong [RainRoute.geometry].
  final int beginIndex;
  final String text, textEn, street;
  final double distanceKm;

  bool get isStart => type >= 1 && type <= 3;
  bool get isArrival => type >= 4 && type <= 6;
}

class RainRoute {
  RainRoute(Map<String, dynamic> data)
    : id = data['id'] as String,
      distanceKm = (data['distance_km'] as num).toDouble(),
      durationSeconds = (data['duration_seconds'] as num).toDouble(),
      heatComplete = data['heat_complete'] == true,
      heatRisk = RouteRisk.fromJson(data['heat_risk']),
      peakHeat = number(data['max_heat_index']),
      heatCoverage = number(data['heat_coverage_percent']),
      heatSources = {
        for (final source in RouteHeatSource.values)
          source: number((data['heat_source_percent'] as Map?)?[source.key]),
      },
      geometry = (data['geometry'] as List)
          .map(
            (p) => LatLng((p[0] as num).toDouble(), (p[1] as num).toDouble()),
          )
          .toList(),
      segments = (data['segments'] as List)
          .map((s) => RouteSegment(Map<String, dynamic>.from(s as Map)))
          .toList(),
      steps = [
        for (final raw in data['steps'] is List ? data['steps'] as List : [])
          ?RouteStep.tryParse(raw),
      ],
      rainNotes = [
        for (final raw
            in data['rain_notices'] is List
                ? data['rain_notices'] as List
                : const [])
          if (raw is Map && raw['text'] is String) raw['text'] as String,
      ];
  final String id;
  final double distanceKm, durationSeconds;
  final bool heatComplete;
  final RouteRisk heatRisk;
  final double? peakHeat, heatCoverage;
  final Map<RouteHeatSource, double?> heatSources;
  final List<LatLng> geometry;
  final List<RouteSegment> segments;

  /// Bước rẽ theo thứ tự; rỗng nếu máy chủ cũ chưa gửi.
  final List<RouteStep> steps;

  /// Trạm đo THẬT gần tuyến đang ghi nhận có mưa ("Trạm 01 gần tuyến đang ghi
  /// nhận có mưa (đo lúc 15:00)."). Chỉ để thông báo; HeatWatch không dự báo
  /// mưa và không xếp hạng tuyến theo mưa.
  final List<String> rainNotes;
}

class RainPlan {
  RainPlan(Map<String, dynamic> data)
    : routes = (data['routes'] as List)
          .map((r) => RainRoute(Map<String, dynamic>.from(r as Map)))
          .toList(),
      recommendedId = data['recommended_route_id'] as String?,
      lowestRiskId = data['lowest_risk_route_id'] as String?,
      shortestId = data['shortest_route_id'] as String,
      reasons = Map<String, String>.from(data['reasons'] as Map? ?? {}),
      warnings = (data['warnings'] as List? ?? []).map((w) => '$w').toList();
  final List<RainRoute> routes;
  final String? recommendedId, lowestRiskId;
  final String shortestId;
  final List<String> warnings;
  final Map<String, String> reasons;
  RainRoute? routeById(String? id) =>
      routes.where((r) => r.id == id).firstOrNull;
  RainRoute? get recommended => routeById(recommendedId);
  RainRoute? get lowestRisk => routeById(lowestRiskId);
  RainRoute get shortest => routes.firstWhere((r) => r.id == shortestId);
  RainRoute get primary => recommended ?? shortest;
  List<RainRoute> get otherRoutes => routes
      .where(
        (route) =>
            !{shortestId, recommendedId, lowestRiskId}.contains(route.id),
      )
      .toList();
}
