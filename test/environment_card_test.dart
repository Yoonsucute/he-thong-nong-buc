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
  'source': 'ESP32',
  'temperature': 32.6,
  'humidity': 50,
  'heat_index': 35.5,
  'is_raining': false,
  'pm2_5': 15.2,
  // Giả lập cảm biến bụi đã hiệu chuẩn; trường hợp chưa hiệu chuẩn ở test riêng.
  'dust_calibrated': true,
  'air_quality': {'level': 'moderate', 'label': 'Bụi mịn trung bình'},
  'advisory': {
    'overall_level': 'caution',
    'is_raining': false,
    'recommendations': [
      'Trời nóng bức (HI 35.5 °C): uống đủ nước, mặc đồ chống nắng khi đi xe máy.',
    ],
  },
  'rain_source': 'esp32',
  'sensor': {
    'station_id': 'ESP32_13',
    'station_name': 'ESP32_13',
    'distance_km': 0.29,
    'rain_detected': false,
  },
};

ApiService environmentApi({Map<String, Object?>? env}) => ApiService(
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
        return fixtures.respond(env ?? environment());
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
/// Chữ [text] trong ô mưa của thẻ Môi trường (thẻ thời tiết cũng có ô mưa).
Finder inRainTile(String text) => find.descendant(
  of: find.byKey(const ValueKey('env-rain-tile')),
  matching: find.text(text),
);

Finder tabScroll(int tab) => find
    .descendant(
      of: find.byKey(ValueKey('tab-$tab')),
      matching: find.byType(Scrollable),
    )
    .first;

void main() {
  Future<void> openApp(
    WidgetTester tester, {
    bool english = false,
    Map<String, Object?>? env,
  }) async {
    fixtures.phoneSize(tester, const Size(1100, 900));
    final api = environmentApi(env: env);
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
      expect(inRainTile('Không mưa'), findsOneWidget);
      expect(inRainTile('Cảm biến mưa'), findsOneWidget);
      expect(find.text('Có mưa'), findsNothing);
      expect(find.textContaining('đo tại Trạm 13'), findsOneWidget);
      expect(find.textContaining('ESP32'), findsNothing);
      // Cảm biến UV đã bỏ: thẻ Môi trường không còn ô hay chữ UV.
      expect(find.textContaining('UV'), findsNothing);
      expect(find.text('Bụi và mưa tại khu vực'), findsOneWidget);
    },
  );

  testWidgets('no station rain reading: a dash, never "dry" or a chance', (
    tester,
  ) async {
    final env = environment()
      ..['rain_source'] = 'none'
      ..['is_raining'] = null
      ..remove('sensor');
    await openApp(tester, env: env);
    await tester.scrollUntilVisible(
      find.text('MƯA TẠI TRẠM'),
      200,
      scrollable: tabScroll(0),
    );
    expect(inRainTile('Chưa có số đo'), findsOneWidget);
    expect(inRainTile('—'), findsOneWidget);
    expect(inRainTile('Không mưa'), findsNothing);
    for (final wrong in ['Trời khô ráo', 'Xác suất']) {
      expect(find.textContaining(wrong), findsNothing, reason: wrong);
    }
  });

  testWidgets('rain from a simulated station is labelled simulated', (
    tester,
  ) async {
    final env = environment()..['rain_source'] = 'simulated';
    await openApp(tester, env: env);
    await tester.scrollUntilVisible(
      find.text('MƯA TẠI TRẠM'),
      200,
      scrollable: tabScroll(0),
    );
    expect(inRainTile('Trạm mô phỏng'), findsOneWidget);
    expect(find.textContaining('trạm mô phỏng'), findsOneWidget);
  });

  testWidgets('uncalibrated dust is reference only, never an air rating', (
    tester,
  ) async {
    // Máy chủ mặc định DUST_CALIBRATED=0: số bụi vẫn có nhưng không xếp loại.
    final env = environment()
      ..remove('dust_calibrated')
      ..['pm2_5'] = 80.0
      ..['air_quality'] = {
        'level': 'uncalibrated',
        'label': 'Bụi (ước tính) – chưa hiệu chuẩn',
      };
    await openApp(tester, env: env);
    await tester.scrollUntilVisible(
      find.text('BỤI (ƯỚC TÍNH) · CHƯA HIỆU CHUẨN'),
      200,
      scrollable: tabScroll(0),
    );
    expect(find.text('80.0 µg/m³'), findsOneWidget);
    expect(find.text('Chỉ tham khảo'), findsOneWidget);
    expect(
      find.byKey(const ValueKey('dust-uncalibrated-note')),
      findsOneWidget,
    );
    for (final rating in ['BỤI MỊN PM2.5', 'Bụi mịn trung bình', 'Ô nhiễm']) {
      expect(find.textContaining(rating), findsNothing, reason: rating);
    }
  });

  testWidgets('English mode has no Vietnamese labels or advice', (
    tester,
  ) async {
    await openApp(tester, english: true);
    await tester.scrollUntilVisible(
      find.text('STATION RAIN'),
      200,
      scrollable: tabScroll(0),
    );
    for (final vi in ['BỤI MỊN PM2.5', 'Bụi mịn trung bình']) {
      expect(find.text(vi), findsNothing, reason: vi);
    }
    expect(find.textContaining('chống nắng'), findsNothing);
    expect(find.textContaining('UV'), findsNothing);
    expect(find.text('Moderate PM2.5'), findsOneWidget);
    expect(find.textContaining('Extreme Caution (HI 35.5 °C)'), findsOneWidget);
    expect(inRainTile('No rain'), findsOneWidget);
  });

  test('English advice follows the server levels', () {
    final advice = englishAdvice(
      heatIndex: 39,
      pm25: 60,
      airLevel: 'unhealthy',
      raining: true,
    );
    expect(advice, hasLength(3));
    expect(advice[0], startsWith('Extreme Caution (HI 39.0 °C)'));
    expect(advice[1], startsWith('Unhealthy PM2.5 (60.0 µg/m³)'));
    expect(advice[2], startsWith('Rain'));
    expect(advice.join(' '), isNot(contains('UV')));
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
