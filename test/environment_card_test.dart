import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/l10n/app_strings.dart';
import 'package:he_thong_nong_buc/main.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/widgets/weather_panel.dart';
import 'package:http/testing.dart';

import 'widget_test.dart' as fixtures;

/// Lỗi tìm được khi chạy app trên Chrome (09/12/2026):
/// - thẻ Môi trường ghi "đo tại trạm ESP32_13";
/// - trạm gần đó thấy khô nhưng thẻ vẫn ghi "Có mưa" theo lượng mưa mô hình,
///   ngược với dòng "trạm đo gần đó không thấy mưa" ngay phía trên;
/// - chế độ tiếng Anh còn nhãn và lời khuyên tiếng Việt;
/// - chuyển tab giữ vị trí cuộn của tab cũ.
Map<String, Object?> environment() => {
  'source': 'open-meteo',
  'temperature': 32.6,
  'humidity': 50,
  'heat_index': 35.5,
  // Mô hình đo 0,25 mm mưa, nhưng cảm biến mưa của trạm thấy khô.
  'rain_mm': 0.25,
  'rain_probability': 88,
  'is_raining': false,
  'uv_index': 0.9,
  'uv': {'level': 'low', 'label': 'UV Thấp'},
  'pm2_5': 15.2,
  'air_quality': {'level': 'moderate', 'label': 'Bụi mịn trung bình'},
  'advisory': {
    'overall_level': 'caution',
    'is_raining': false,
    'recommendations': [
      'UV Thấp (0.9): an toàn, chưa cần che chắn đặc biệt.',
      'Trời nóng bức (HI 35.5 °C): uống đủ nước, mặc đồ chống nắng khi đi xe máy.',
    ],
  },
  'uv_source': 'esp32',
  'rain_source': 'esp32',
  'sensor': {
    'station_id': 'ESP32_13',
    'station_name': 'ESP32_13',
    'distance_km': 0.29,
    'rain_detected': false,
    'uv_index': 0.9,
  },
};

ApiService environmentApi() => ApiService(
  baseUrl: 'http://iot.test',
  client: MockClient((request) async {
    switch (request.url.path) {
      case '/api/devices':
        return fixtures.respond([
          fixtures.station('ESP32_01', 'ESP32_01'),
          for (var i = 2; i <= 30; i++)
            fixtures.station('ESP32_${'$i'.padLeft(2, '0')}', 'Trạm $i'),
        ]);
      case '/api/alerts':
        return fixtures.respond([]);
      case '/api/weather':
        return fixtures.respond(fixtures.mockWeather());
      case '/api/environment':
        return fixtures.respond(environment());
      case '/api/sensor/forecast':
        return fixtures.respond(
          fixtures.mockForecast(request.url.queryParameters['device_id']),
        );
      default:
        return fixtures.respond([]);
    }
  }),
);

/// Thanh cuộn chính của tab đang mở (không phải bản đồ hay hàng chip).
Finder tabScroll(int tab) => find
    .descendant(
      of: find.byKey(ValueKey('tab-$tab')),
      matching: find.byType(Scrollable),
    )
    .first;

void main() {
  Future<void> openApp(WidgetTester tester, {bool english = false}) async {
    fixtures.phoneSize(tester, const Size(1100, 900));
    final api = environmentApi();
    addTearDown(api.close);
    await tester.pumpWidget(
      MyApp(
        api: api,
        autoRefresh: false,
        loadMapTiles: false,
        initialLanguage: english ? AppLanguage.en : AppLanguage.vi,
      ),
    );
    await tester.pumpAndSettle();
  }

  testWidgets(
    'station sees no rain: the card says no rain, station by number',
    (tester) async {
      await openApp(tester);
      await tester.scrollUntilVisible(
        find.text('MƯA TẠI TRẠM'),
        200,
        scrollable: tabScroll(0),
      );
      expect(find.text('Không mưa'), findsOneWidget);
      expect(find.text('Có mưa'), findsNothing);
      expect(find.textContaining('đo tại Trạm 13'), findsOneWidget);
      expect(find.textContaining('ESP32'), findsNothing);
    },
  );

  testWidgets('English mode has no Vietnamese labels or advice', (
    tester,
  ) async {
    await openApp(tester, english: true);
    await tester.scrollUntilVisible(
      find.text('STATION RAIN'),
      200,
      scrollable: tabScroll(0),
    );
    for (final vi in [
      'UV TẠI TRẠM',
      'BỤI MỊN PM2.5',
      'UV Thấp',
      'Bụi mịn trung bình',
    ]) {
      expect(find.text(vi), findsNothing, reason: vi);
    }
    expect(find.textContaining('chống nắng'), findsNothing);
    expect(find.text('STATION UV'), findsOneWidget);
    expect(find.text('Low UV'), findsOneWidget);
    expect(find.text('Moderate PM2.5'), findsOneWidget);
    expect(find.textContaining('Hot weather (HI 35.5 °C)'), findsOneWidget);
    expect(find.text('No rain'), findsOneWidget);
  });

  test('English advice follows the server levels', () {
    final advice = englishAdvice(
      uvIndex: 9.2,
      uvLevel: 'very_high',
      heatIndex: 39,
      pm25: 60,
      airLevel: 'unhealthy',
      raining: true,
    );
    expect(advice, hasLength(4));
    expect(advice[0], startsWith('Very high UV (9.2)'));
    expect(advice[1], startsWith('Dangerous heat (HI 39.0 °C)'));
    expect(advice[2], startsWith('Unhealthy PM2.5 (60.0 µg/m³)'));
    expect(advice[3], startsWith('Rain'));
  });

  testWidgets('switching tabs opens the new tab at its top', (tester) async {
    await openApp(tester);
    await tester.tap(find.text('Bản đồ').last);
    await tester.pumpAndSettle();
    // Cuộn danh sách trạm xuống cuối.
    final position = tester.state<ScrollableState>(tabScroll(1)).position;
    position.jumpTo(position.maxScrollExtent);
    await tester.pumpAndSettle();
    expect(find.text('Bản đồ điểm đo').hitTestable(), findsNothing);

    await tester.tap(find.text('Cài đặt').last);
    await tester.pumpAndSettle();
    expect(find.text('Tùy chọn hiển thị').hitTestable(), findsOneWidget);
    await tester.tap(find.text('Cảnh báo').last);
    await tester.pumpAndSettle();
    expect(find.text('Theo dõi cảnh báo').hitTestable(), findsOneWidget);
  });

  testWidgets('station list says which number is the heat index', (
    tester,
  ) async {
    await openApp(tester);
    await tester.tap(find.text('Bản đồ').last);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.textContaining('Chỉ số nóng bức').first,
      300,
      scrollable: tabScroll(1),
    );
    expect(find.textContaining('Chỉ số nóng bức 35.1 °C'), findsWidgets);
  });
}
