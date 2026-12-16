import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/l10n/app_strings.dart';
import 'package:he_thong_nong_buc/main.dart';
import 'package:he_thong_nong_buc/models/sensor.dart';
import 'package:he_thong_nong_buc/models/weather.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/services/user_location_service.dart';
import 'package:he_thong_nong_buc/widgets/weather_panel.dart';
import 'package:he_thong_nong_buc/theme/app_theme.dart';
import 'package:http/testing.dart';

import 'widget_test.dart' as fixtures;

void main() {
  group('sky now: the nearby ESP32 rain sensor wins', () {
    CurrentWeather model(String icon, String description) =>
        CurrentWeather.fromJson({
          'time': '2026-12-08T13:00+07:00',
          'icon': icon,
          'description': description,
        });
    Reading station({bool? rain}) => Reading.fromJson({'rain_detected': rain});

    test('model says rain, station sees none: cloudy', () {
      final sky = skyNow(
        model('rain', 'Mưa rất nhỏ'),
        station(rain: false),
        english: false,
      );
      expect(sky.icon, 'cloudy');
      expect(sky.description, 'Nhiều mây, trạm đo gần đó không thấy mưa');
    });

    test('station sees rain the model missed', () {
      final sky = skyNow(
        model('cloudy', 'Nhiều mây'),
        station(rain: true),
        english: false,
      );
      expect(
        (sky.icon, sky.description),
        ('rain', 'Đang mưa (trạm đo gần đó)'),
      );
    });

    test('no station nearby: keep the model', () {
      final sky = skyNow(model('rain', 'Mưa nhỏ'), null, english: false);
      expect((sky.icon, sky.description), ('rain', 'Mưa nhỏ'));
      final unknown = skyNow(
        model('rain', 'Mưa nhỏ'),
        station(),
        english: false,
      );
      expect(unknown.description, 'Mưa nhỏ');
    });
  });

  for (final (hour, cloud, icon) in [
    (5, 'clear', Icons.nightlight_outlined),
    (6, 'clear', Icons.wb_sunny_outlined),
    (18, 'clear', Icons.nightlight_outlined),
    (21, 'partly-cloudy', Icons.nights_stay_outlined),
    (21, 'rain', Icons.water_drop_outlined),
  ]) {
    testWidgets('current weather shows $cloud at local hour $hour', (
      tester,
    ) async {
      final api = ApiService(
        baseUrl: 'http://iot.test',
        client: MockClient((request) async {
          if (request.url.path != '/api/weather') return fixtures.respond({});
          final weather = fixtures.mockWeather();
          final current = weather['current'] as Map<String, Object?>;
          current['icon'] = cloud;
          current['rain_detected'] = cloud == 'rain';
          return fixtures.respond(weather);
        }),
      );
      addTearDown(api.close);
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.dark(),
          home: Scaffold(
            body: SingleChildScrollView(
              child: WeatherPanel(
                api: api,
                stations: const [],
                onLocate: () async => null,
                autoRefresh: false,
                nowProvider: () => DateTime(2026, 12, 15, hour, 59),
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byIcon(icon), findsOneWidget);
      if (hour >= 18) {
        expect(find.byIcon(Icons.wb_sunny_outlined), findsNothing);
      }
    });
  }

  for (final size in [const Size(320, 800), const Size(1100, 850)]) {
    testWidgets('weather keeps ESP32 and opt-in GPS separate at ${size.width}px', (
      tester,
    ) async {
      fixtures.phoneSize(tester, size);
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(UserLocationService.channel, (
        MethodCall call,
      ) async {
        return {
          'status': 'success',
          'latitude': 10.76432,
          'longitude': 106.68321,
          'accuracy': 30,
        };
      });
      addTearDown(
        () => messenger.setMockMethodCallHandler(
          UserLocationService.channel,
          null,
        ),
      );

      final points = <String>[];
      final forecastStations = <String>[];
      var weatherFails = false;
      var includeHourly = true;
      final api = ApiService(
        baseUrl: 'http://iot.test',
        client: MockClient((request) async {
          switch (request.url.path) {
            case '/api/devices':
              return fixtures.respond([
                fixtures.station('ESP32_01', 'Trạm đo A'),
                fixtures.station('ESP32_02', 'Trạm đo B'),
              ]);
            case '/api/weather':
              points.add(request.url.queryParameters['point']!);
              if (weatherFails) {
                return fixtures.respond({
                  'error': 'Máy chủ chưa phản hồi',
                }, 503);
              }
              final mock = fixtures.mockWeather();
              if (!includeHourly) mock['hourly'] = <Object?>[];
              return fixtures.respond(mock);
            case '/api/sensor/forecast':
              final id = request.url.queryParameters['device_id']!;
              forecastStations.add(id);
              if (id == 'ESP32_02') {
                return fixtures.respond({
                  'error': 'Cần đủ 12 giờ liên tiếp',
                }, 422);
              }
              return fixtures.respond(fixtures.mockForecast(id));
            default:
              return fixtures.respond({});
          }
        }),
      );
      addTearDown(api.close);
      await tester.pumpWidget(
        MyApp(api: api, autoRefresh: false, loadMapTiles: false),
      );
      await tester.pumpAndSettle();

      // Weather tab is default: loads station ESP32_01 coordinates, not opt-in user GPS.
      expect(points.last, '10.77,106.70');
      expect(points, isNot(contains('10.76,106.68')));
      expect(
        find.text('Số đo trực tiếp từ trạm · Mưa & môi trường theo khu vực'),
        findsOneWidget,
      );
      expect(find.text('31.2 °C'), findsOneWidget);
      // Trạm chỉ đo có mưa hay không: không hiện "khả năng mưa".
      expect(find.text('Mưa tại trạm'), findsOneWidget);
      expect(find.text('Không mưa'), findsOneWidget);
      expect(find.textContaining('Khả năng mưa'), findsNothing);
      expect(find.text('Dự báo nóng bức 5 giờ tới'), findsOneWidget);
      expect(forecastStations, contains('ESP32_01'));
      expect(find.text('37.0°'), findsOneWidget);

      // Opt-in user GPS at 10.76,106.68 (>1km from 10.77,106.70, within 3km -> nearest station still ESP32_01 unless far; let's check!)
      await tester.tap(find.text('Dùng vị trí của tôi'));
      await tester.pumpAndSettle();
      expect(points.last, '10.76,106.68');
      expect(find.text('Khu vực của bạn'), findsOneWidget);

      weatherFails = true;
      await tester.tap(find.text('Làm mới thời tiết'));
      await tester.pumpAndSettle();
      expect(
        find.textContaining('Đang hiển thị lần tải gần nhất'),
        findsOneWidget,
      );
      expect(find.text('37.0°'), findsOneWidget);

      // Return to station weather and switch to ESP32_02 via station selector.
      weatherFails = false;
      includeHourly = false;
      final backToStation = find.text('Về thời tiết trạm');
      await tester.ensureVisible(backToStation);
      await tester.pumpAndSettle();
      await tester.tap(backToStation);
      await tester.pumpAndSettle();
      final dropdown = find.text('Trạm đo A').first;
      await tester.ensureVisible(dropdown);
      await tester.pumpAndSettle();
      await tester.tap(dropdown);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Trạm đo B').last);
      await tester.pumpAndSettle();
      expect(forecastStations.last, 'ESP32_02');
      expect(find.textContaining('Cần đủ 12 giờ liên tiếp'), findsOneWidget);
      expect(find.text('37.0°'), findsNothing);
      expect(find.text('31.2 °C'), findsOneWidget);

      await tester.tap(find.text('Bản đồ').last);
      await tester.pumpAndSettle();
      expect(find.textContaining('35.1 °C'), findsWidgets);
      expect(tester.takeException(), isNull);
    });
  }

  test('English i18n: skyNow, forecast errors, tooltips, singular alert', () {
    final measured = skyNow(
      CurrentWeather.fromJson({
        'time': '2026-12-08T13:00+07:00',
        'icon': 'clear',
        'description': 'Đo tại Trạm 01',
      }),
      null,
      english: true,
    );
    expect(measured.description, 'Measured at Trạm 01');
    const en = AppStrings(AppLanguage.en);
    expect(en.allStationsTooltip, 'All stations');
    expect(en.mapAttribution, startsWith('Imagery:'));
    expect(en.warningCountText(1), '1 alert');
    expect(en.warningCountText(2), '2 alerts');
    expect(
      en.forecastErrorText('insufficient_data', 'Tiếng Việt'),
      contains('12 consecutive hourly readings'),
    );
    expect(
      en.forecastErrorText('stale_data', 'Tiếng Việt'),
      contains('older than 2 hours'),
    );
  });

  testWidgets(
    'Bug A1 & A2: simulated station keeps disclaimer on 422 and never mixes real description',
    (tester) async {
      fixtures.phoneSize(tester, const Size(1100, 850));
      final api = ApiService(
        baseUrl: 'http://iot.test',
        client: MockClient((request) async {
          switch (request.url.path) {
            case '/api/devices':
              final sim = fixtures.station('ESP32_12', 'ESP32_12')
                ..['is_virtual'] = true;
              return fixtures.respond([
                fixtures.station('ESP32_01', 'ESP32_01'),
                sim,
              ]);
            case '/api/weather':
              final mock = fixtures.mockWeather();
              (mock['current'] as Map)['description'] = 'Đo tại Trạm 01';
              return fixtures.respond(mock);
            case '/api/sensor/forecast':
              return fixtures.respond({
                'error': 'Cần đủ 12 giờ liên tiếp',
                'code': 'insufficient_data',
              }, 422);
            default:
              return fixtures.respond({});
          }
        }),
      );
      addTearDown(api.close);
      await tester.pumpWidget(
        MyApp(api: api, autoRefresh: false, loadMapTiles: false),
      );
      await tester.pumpAndSettle();

      // Đổi sang Trạm mô phỏng 12 trong dropdown.
      await tester.tap(find.text('Trạm 01').first);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Trạm mô phỏng 12').last);
      await tester.pumpAndSettle();

      // Bug A1: thẻ dự báo 422 vẫn hiện ghi chú trạm mô phỏng.
      expect(find.byKey(const ValueKey('simulated-note')), findsOneWidget);
      // Bug A2: thẻ thời tiết của Trạm mô phỏng 12 không được trộn dòng "Đo tại Trạm 01".
      expect(find.text('Đo tại Trạm 01'), findsNothing);
      expect(
        find.byKey(const ValueKey('weather-current-label')),
        findsOneWidget,
      );
      expect(
        tester
            .widget<Text>(find.byKey(const ValueKey('weather-current-label')))
            .data,
        'MÔ PHỎNG',
      );
    },
  );
}
