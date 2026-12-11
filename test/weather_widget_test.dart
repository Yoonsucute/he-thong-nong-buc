import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/main.dart';
import 'package:he_thong_nong_buc/models/sensor.dart';
import 'package:he_thong_nong_buc/models/weather.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/services/user_location_service.dart';
import 'package:he_thong_nong_buc/widgets/weather_panel.dart';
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
}
