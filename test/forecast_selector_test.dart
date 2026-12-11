import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/models/sensor.dart';
import 'package:he_thong_nong_buc/models/weather.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/theme/app_theme.dart';
import 'package:he_thong_nong_buc/widgets/weather_panel.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  group('buildForecastSlots (+1h .. +5h)', () {
    test(
      'returns 15:00..19:00 at 14:00 and advances to 16:00..20:00 at 15:00',
      () {
        final at14 = buildForecastSlots(DateTime(2026, 12, 9, 14, 15));
        expect(at14.map((s) => s.timeLabel).toList(), [
          '15:00',
          '16:00',
          '17:00',
          '18:00',
          '19:00',
        ]);
        expect(at14.every((s) => !s.crossesMidnight), isTrue);

        final at15 = buildForecastSlots(DateTime(2026, 12, 9, 15, 0));
        expect(at15.map((s) => s.timeLabel).toList(), [
          '16:00',
          '17:00',
          '18:00',
          '19:00',
          '20:00',
        ]);
      },
    );

    test(
      'handles midnight rollover cleanly from 23:00 to 00:00..04:00 next day',
      () {
        final at23 = buildForecastSlots(DateTime(2026, 12, 9, 23, 25));
        expect(at23.map((s) => s.timeLabel).toList(), [
          '00:00',
          '01:00',
          '02:00',
          '03:00',
          '04:00',
        ]);
        expect(at23.map((s) => s.hourKey).toList(), [
          '2026-12-10T00',
          '2026-12-10T01',
          '2026-12-10T02',
          '2026-12-10T03',
          '2026-12-10T04',
        ]);
        expect(at23.every((s) => s.crossesMidnight), isTrue);
        expect(at23.every((s) => s.dateLabel == '10/12'), isTrue);
      },
    );
  });

  group('WeatherPanel interactive 5-hour forecast selector', () {
    ApiService buildMockApi({required bool midnightMode}) {
      final hourlyTimes = midnightMode
          ? [
              '2026-12-10T00:00:00+07:00',
              '2026-12-10T01:00:00+07:00',
              '2026-12-10T02:00:00+07:00',
              '2026-12-10T03:00:00+07:00',
              '2026-12-10T04:00:00+07:00',
            ]
          : [
              '2026-12-09T15:00:00+07:00',
              '2026-12-09T16:00:00+07:00',
              '2026-12-09T17:00:00+07:00',
              '2026-12-09T18:00:00+07:00',
              '2026-12-09T19:00:00+07:00',
            ];
      final lstmValues = [30.5, 33.2, 35.8, 39.1, 31.0];
      final temps = [29.0, 31.0, 32.5, 34.0, 28.5];
      final hums = [70.0, 68.0, 65.0, 72.0, 75.0];

      final client = MockClient((request) async {
        final path = request.url.path;
        if (path.endsWith('/api/sensor/forecast')) {
          return http.Response(
            jsonEncode({
              'device_id': 'ESP32_01',
              'forecast_next_5_hours': lstmValues,
              'hourly': List.generate(
                5,
                (i) => {'time': hourlyTimes[i], 'heat_index': lstmValues[i]},
              ),
              'warning_status': 'Nguy hiểm',
              'warning_level': 'danger',
              'generated_at': midnightMode
                  ? '2026-12-09T23:25:00+07:00'
                  : '2026-12-09T14:00:00+07:00',
            }),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }
        if (path.endsWith('/api/weather')) {
          return http.Response(
            jsonEncode({
              'source': 'ESP32',
              'current': {
                'time': midnightMode
                    ? '2026-12-09T23:25+07:00'
                    : '2026-12-09T14:00+07:00',
                'temperature': 28.0,
                'humidity': 74.0,
                'icon': 'cloudy',
                'description': 'Nhiều mây',
              },
              'hourly': List.generate(
                5,
                (i) => {
                  'time': '${hourlyTimes[i].substring(0, 16)}+07:00',
                  'temperature': temps[i],
                  'humidity': hums[i],
                  'icon': 'cloudy',
                  'description': 'Nhiều mây',
                },
              ),
            }),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }
        return http.Response(
          jsonEncode({}),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      });
      return ApiService(baseUrl: 'http://test.local', client: client);
    }

    Station buildStation() => Station.fromJson({
      'device_id': 'ESP32_01',
      'name': 'Trạm 01',
      'is_online': true,
      'location': {'latitude': 10.98, 'longitude': 106.66, 'source': 'gps'},
      'latest': {
        'temperature': 29.0,
        'humidity': 70.0,
        'heat_index': 31.0,
        'created_at': '2026-12-09T14:00:00+07:00',
        'warning_status': 'An toàn',
        'warning_level': 'normal',
      },
    });

    testWidgets(
      'defaults to +1h and updates detail accurately across all 5 LSTM hours',
      (tester) async {
        final api = buildMockApi(midnightMode: false);
        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.light(),
            home: Scaffold(
              body: SingleChildScrollView(
                child: WeatherPanel(
                  api: api,
                  stations: [buildStation()],
                  onLocate: () async => null,
                  autoRefresh: false,
                  nowProvider: () => DateTime(2026, 12, 9, 14, 0),
                ),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();

        // All 5 slots (+1h..+5h) exist
        for (var i = 1; i <= 5; i++) {
          expect(find.byKey(ValueKey('forecast-hour-$i')), findsOneWidget);
        }

        // Default selection is +1h (15:00, HI 30.5 °C, Thận trọng theo thang NOAA); LSTM mode MUST NOT show Temperature/Humidity
        final detail = find.byKey(const ValueKey('forecast-selected-detail'));
        expect(detail, findsOneWidget);
        expect(
          find.descendant(
            of: detail,
            matching: find.textContaining('15:00 (+1h)'),
          ),
          findsOneWidget,
        );
        expect(
          find.descendant(of: detail, matching: find.text('30.5 °C')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: detail, matching: find.text('Nhiệt độ')),
          findsNothing,
        );
        expect(
          find.descendant(of: detail, matching: find.text('Độ ẩm')),
          findsNothing,
        );
        expect(
          find.descendant(of: detail, matching: find.text('Thận trọng')),
          findsOneWidget,
        );

        // Tap +2h (16:00, HI 33.2 °C, Rất thận trọng)
        await tester.tap(find.byKey(const ValueKey('forecast-hour-2')));
        await tester.pumpAndSettle();
        expect(
          find.descendant(
            of: detail,
            matching: find.textContaining('16:00 (+2h)'),
          ),
          findsOneWidget,
        );
        expect(
          find.descendant(of: detail, matching: find.text('33.2 °C')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: detail, matching: find.text('Rất thận trọng')),
          findsOneWidget,
        );

        // Tap +4h (18:00, HI 39.1 °C, vẫn Rất thận trọng: Nguy hiểm từ 41 °C)
        await tester.tap(find.byKey(const ValueKey('forecast-hour-4')));
        await tester.pumpAndSettle();
        expect(
          find.descendant(
            of: detail,
            matching: find.textContaining('18:00 (+4h)'),
          ),
          findsOneWidget,
        );
        expect(
          find.descendant(of: detail, matching: find.text('39.1 °C')),
          findsOneWidget,
        );
        expect(
          find.descendant(of: detail, matching: find.text('Rất thận trọng')),
          findsOneWidget,
        );

        // Tap +5h (19:00, HI 31.0 °C, An toàn)
        await tester.tap(find.byKey(const ValueKey('forecast-hour-5')));
        await tester.pumpAndSettle();
        expect(
          find.descendant(
            of: detail,
            matching: find.textContaining('19:00 (+5h)'),
          ),
          findsOneWidget,
        );
        expect(
          find.descendant(of: detail, matching: find.text('31.0 °C')),
          findsOneWidget,
        );
      },
    );

    testWidgets(
      'displays next-day date (10/12) when crossing midnight from 23:25',
      (tester) async {
        final api = buildMockApi(midnightMode: true);
        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.light(),
            home: Scaffold(
              body: SingleChildScrollView(
                child: WeatherPanel(
                  api: api,
                  stations: [buildStation()],
                  onLocate: () async => null,
                  autoRefresh: false,
                  nowProvider: () => DateTime(2026, 12, 9, 23, 25),
                ),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();

        final detail = find.byKey(const ValueKey('forecast-selected-detail'));
        expect(
          find.descendant(
            of: detail,
            matching: find.textContaining('00:00 · 10/12 (+1h)'),
          ),
          findsOneWidget,
        );

        await tester.tap(find.byKey(const ValueKey('forecast-hour-5')));
        await tester.pumpAndSettle();
        expect(
          find.descendant(
            of: detail,
            matching: find.textContaining('04:00 · 10/12 (+5h)'),
          ),
          findsOneWidget,
        );
      },
    );
  });
}
