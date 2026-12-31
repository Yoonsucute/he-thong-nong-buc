import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/l10n/app_strings.dart';
import 'package:he_thong_nong_buc/main.dart';
import 'package:he_thong_nong_buc/models/rain_route.dart';
import 'package:he_thong_nong_buc/models/sensor.dart';
import 'package:he_thong_nong_buc/widgets/weather_panel.dart';

import 'widget_test.dart' as fixtures;

/// Nhóm 2: thang NOAA, trạm mô phỏng không bị coi là số đo thật, tìm đường
/// tránh nóng (mưa chỉ để thông báo).
void main() {
  test('heat levels follow the NOAA scale shared with the server', () {
    // Ngưỡng phải khớp backend/heat_levels.py (backend/test_heat_levels.py).
    expect(kHeatLevelThresholds, [27, 32, 41, 54]);
    expect(kAlertLevel, 2);
    final cases = <double, (int, String)>{
      26.9: (0, 'An toàn'),
      27.0: (1, 'Thận trọng'),
      32.0: (2, 'Rất thận trọng'),
      40.9: (2, 'Rất thận trọng'),
      41.0: (3, 'Nguy hiểm'),
      54.0: (4, 'Cực kỳ nguy hiểm'),
    };
    for (final MapEntry(key: heat, value: (level, label)) in cases.entries) {
      expect(warningLevel(heat), level, reason: '$heat');
      expect(warningText(warningLevel(heat)), label, reason: '$heat');
    }
    expect(warningLevel(null), -1);
    expect(isHeatAlert(31.9), isFalse);
    expect(isHeatAlert(32), isTrue);
  });

  test('weather advice follows the same scale', () {
    String advice(double heat) =>
        weatherSpeech(temperature: 30, heatIndex: heat).split('. ').last;
    expect(advice(29), isNot(contains('nguy hiểm')));
    expect(advice(35), contains('uống đủ nước'));
    expect(advice(35), isNot(contains('nguy hiểm')));
    expect(advice(45), contains('Nóng nguy hiểm'));
    expect(advice(55), contains('cực kỳ nguy hiểm'));
  });

  testWidgets('alert bell ignores simulated stations', (tester) async {
    fixtures.phoneSize(tester, const Size(390, 844));
    final real = fixtures.station('ESP32_01', 'ESP32_01');
    (real['latest'] as Map)['heat_index'] = 30.0; // Thận trọng: chưa cảnh báo
    final simulated = fixtures.station('ESP32_12', 'ESP32_12')
      ..['is_virtual'] = true;
    (simulated['latest'] as Map)['heat_index'] = 45.0;
    final api = fixtures.fixtureApi(devices: [real, simulated]);
    addTearDown(api.close);
    await tester.pumpWidget(
      MyApp(api: api, autoRefresh: false, loadMapTiles: false),
    );
    await tester.pumpAndSettle();
    final badges = tester.widgetList<Badge>(
      find.descendant(
        of: find.byType(NavigationBar),
        matching: find.byType(Badge),
      ),
    );
    for (final badge in badges) {
      expect(badge.isLabelVisible, isFalse, reason: 'chỉ trạm mô phỏng nóng');
    }
  });

  test('route heat from a simulated station is labelled as simulated', () {
    expect(RouteHeatSource.fromJson('simulated'), RouteHeatSource.simulated);
    expect(RouteHeatSource.simulated.label, contains('mô phỏng'));
    expect(
      RouteHeatSource.values.map((s) => s.key),
      isNot(contains('open_meteo')),
    );
  });

  test('rain notices from real stations are read, never a rain forecast', () {
    final route = RainRoute({
      'id': 'route-1',
      'distance_km': 5,
      'duration_seconds': 600,
      'heat_complete': true,
      'heat_coverage_percent': 100,
      'geometry': [
        [10.76, 106.68],
        [10.77, 106.69],
      ],
      'segments': [],
      'rain_notices': [
        {
          'station_id': 'ESP32_01',
          'station_name': 'Trạm 01',
          'measured_at': '2026-11-21T15:00:00+07:00',
          'text': 'Trạm 01 gần tuyến đang ghi nhận có mưa (đo lúc 15:00).',
        },
      ],
    });
    expect(route.rainNotes, [
      'Trạm 01 gần tuyến đang ghi nhận có mưa (đo lúc 15:00).',
    ]);
    const s = AppStrings(AppLanguage.vi);
    expect(s.navAskStart(route), contains('Trạm 01 gần tuyến đang ghi nhận'));
    expect(s.navAskStart(route), isNot(contains('Khả năng mưa')));
  });

  test('app text never promises a rain forecast or rain-avoiding route', () {
    for (final path in [
      'lib/l10n/app_strings.dart',
      'lib/services/navigation.dart',
      'lib/widgets/rain_route_panel.dart',
      'lib/widgets/navigation_banner.dart',
      'lib/widgets/weather_panel.dart',
      'lib/models/weather.dart',
    ]) {
      final text = File(path).readAsStringSync();
      for (final banned in [
        'tránh mưa',
        'Khả năng mưa cao nhất',
        'Xác suất mưa',
        'hạn chế mưa',
        'khả năng mưa \${',
        'rain-free',
        'Rain-safe',
        'Khả năng mưa',
        'hance of rain',
        'rainProbability',
      ]) {
        expect(text, isNot(contains(banned)), reason: '$path: $banned');
      }
    }
  });

  test('weather station radius matches the server (3 km)', () {
    expect(kWeatherStationRadiusMeters, 3000);
  });
}
