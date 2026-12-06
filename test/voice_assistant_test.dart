import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/main.dart';
import 'package:he_thong_nong_buc/models/assistant.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/services/user_location_service.dart';
import 'package:he_thong_nong_buc/services/voice_io.dart';
import 'package:he_thong_nong_buc/widgets/rain_route_panel.dart';
import 'package:he_thong_nong_buc/widgets/voice_assistant.dart';
import 'package:http/testing.dart';
import 'package:latlong2/latlong.dart';

import 'widget_test.dart' as fixtures;

/// Micro giả: "nói" sẵn một câu, hoặc báo thiết bị không nghe được.
class FakeVoice implements VoiceIO {
  FakeVoice({this.words = '', this.available = true, this.error});
  final String words;
  final bool available;

  /// Lỗi nhận dạng giọng nói (ví dụ "no-speech", "network").
  final String? error;
  final spoken = <String>[];
  int listens = 0;

  @override
  Future<bool> listen({
    required void Function(String words, bool done) onWords,
    required void Function(String error) onError,
  }) async {
    listens++;
    if (!available) return false;
    scheduleMicrotask(() {
      if (error != null) return onError(error!);
      onWords(words.split(' ').first, false);
      onWords(words, true);
    });
    return true;
  }

  @override
  Future<void> stopListening() async {}
  @override
  Future<void> speak(String text) async => spoken.add(text);
  @override
  Future<void> stopSpeaking() async {}
}

Map<String, Object?> routePlan() => {
  'routes': [
    {
      'id': 'route-1',
      'distance_km': 5,
      'duration_seconds': 600,
      'weather_complete': true,
      'heat_complete': true,
      'max_heat_index': 39,
      'heat_risk': 'high',
      'max_rain_probability': 42,
      'heat_source_percent': {'esp32': 100, 'lstm': 0, 'open_meteo': 0},
      'geometry': [
        [10.76, 106.68],
        [10.77, 106.69],
      ],
      'segments': [
        {
          'start_index': 0,
          'end_index': 1,
          'heat_source': 'esp32',
          'heat_index': 39,
          'station_name': 'Trạm Sân trường',
          'passed_at': '2026-11-21T15:00:00+07:00',
          'risk': 'high',
          'probability_percent': 42,
        },
      ],
    },
  ],
  'recommended_route_id': 'route-1',
  'shortest_route_id': 'route-1',
  'lowest_risk_route_id': 'route-1',
  'reasons': {'recommended': 'Cân bằng điểm rủi ro và thời gian.'},
  'warnings': [],
};

/// Dựng một màn có nút mở khung trợ lý, bấm nút; kết quả về qua completer.
Future<Completer<AssistantCommand?>> openSheet(
  WidgetTester tester, {
  required VoiceIO voice,
  required Future<AssistantCommand> Function(String text) ask,
}) async {
  final result = Completer<AssistantCommand?>();
  await tester.pumpWidget(
    MaterialApp(
      home: Builder(
        builder: (context) => Scaffold(
          body: TextButton(
            onPressed: () async => result.complete(
              await showVoiceAssistant(context, ask: ask, voice: voice),
            ),
            child: const Text('open'),
          ),
        ),
      ),
    ),
  );
  await tester.tap(find.text('open'));
  await tester.pumpAndSettle();
  return result;
}

Map<String, Object?> command(
  String action, {
  String origin = '',
  String destination = '',
  String place = '',
  String tab = 'none',
  String reply = 'Được.',
}) => {
  'action': action,
  'origin': origin,
  'destination': destination,
  'place': place,
  'tab': tab,
  'reply': reply,
  'source': 'rules',
};

/// Mở app thật với máy chủ giả; trợ lý trả lời [reply] cho mọi câu nói.
Future<({List<Uri> requests, FakeVoice voice})> runOnDashboard(
  WidgetTester tester,
  Map<String, Object?> reply, {
  List<Map<String, Object?>>? geocode,
}) async {
  fixtures.phoneSize(tester, const Size(390, 844));
  final requests = <Uri>[];
  final api = ApiService(
    baseUrl: 'http://iot.test',
    client: MockClient((request) async {
      requests.add(request.url);
      switch (request.url.path) {
        case '/api/devices':
          return fixtures.respond([
            fixtures.station('ESP32_01', 'Trạm Bình Dương'),
          ]);
        case '/api/alerts':
          return fixtures.respond([]);
        case '/api/weather':
          return fixtures.respond(fixtures.mockWeather());
        case '/api/sensor/forecast':
          return fixtures.respond(fixtures.mockForecast('ESP32_01'));
        case '/api/rain-route/geocode':
          final q = request.url.queryParameters['q']!;
          return fixtures.respond({
            'results':
                geocode ??
                [
                  {
                    'label': '$q, Việt Nam',
                    'point': q.contains('Bến Thành')
                        ? [10.772, 106.698]
                        : [10.98, 106.65],
                  },
                ],
          });
        case '/api/rain-route':
          return fixtures.respond(routePlan());
        case '/api/assistant':
          return fixtures.respond(reply);
      }
      return fixtures.respond({'error': 'không có'}, 404);
    }),
  );
  addTearDown(api.close);
  final voice = FakeVoice(words: 'câu nói thử');
  await tester.pumpWidget(
    MyApp(api: api, loadMapTiles: false, autoRefresh: false, voice: voice),
  );
  await tester.pumpAndSettle();
  await tester.tap(find.byKey(const ValueKey('voice-assistant')));
  await tester.pumpAndSettle();
  return (requests: requests, voice: voice);
}

int selectedTab(WidgetTester tester) =>
    tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex;

void main() {
  test('assistant API parses the command and reports server errors', () async {
    final sent = <Map<String, dynamic>>[];
    var status = 200;
    final api = ApiService(
      baseUrl: 'http://native.test',
      client: MockClient((request) async {
        sent.add(jsonDecode(request.body) as Map<String, dynamic>);
        return status == 200
            ? fixtures.respond({
                'action': 'rain_route',
                'origin': '',
                'destination': 'chợ Bến Thành',
                'place': '',
                'tab': 'none',
                'reply': 'Đang tìm đường.',
                'source': 'rules',
              })
            : fixtures.respond({'error': 'Bạn hỏi nhanh quá.'}, status);
      }),
    );
    addTearDown(api.close);
    final command = await api.assistant(
      'tìm đường đến chợ Bến Thành',
      context: {'tab': 'map'},
    );
    expect(command.action, AssistantAction.rainRoute);
    expect(command.destination, 'chợ Bến Thành');
    expect(command.fromAi, isFalse);
    expect(sent.single['text'], 'tìm đường đến chợ Bến Thành');
    expect(sent.single['context'], {'tab': 'map'});

    status = 429;
    await expectLater(
      api.assistant('mở bản đồ'),
      throwsA(
        isA<ApiException>().having((e) => e.message, 'message', 'Bạn hỏi nhanh quá.'),
      ),
    );
  });

  testWidgets('sheet listens, sends the spoken words and returns the command', (
    tester,
  ) async {
    final voice = FakeVoice(words: 'mở bản đồ');
    final asked = <String>[];
    final result = await openSheet(
      tester,
      voice: voice,
      ask: (text) async {
        asked.add(text);
        return const AssistantCommand(
          action: AssistantAction.openTab,
          reply: 'Mở bản đồ.',
          tab: 'map',
        );
      },
    );
    expect(result.isCompleted, isTrue);
    final command = await result.future;
    expect(voice.listens, 1);
    expect(asked, ['mở bản đồ']);
    expect(command?.tab, 'map');
    expect(find.byType(VoiceAssistantSheet), findsNothing);
  });

  testWidgets('typed command works when the microphone is unavailable', (
    tester,
  ) async {
    final voice = FakeVoice(available: false);
    final asked = <String>[];
    await openSheet(
      tester,
      voice: voice,
      ask: (text) async {
        asked.add(text);
        return const AssistantCommand(
          action: AssistantAction.answer,
          reply: 'Xin chào.',
        );
      },
    );
    expect(find.textContaining('chưa nhận được giọng nói'), findsOneWidget);
    await tester.enterText(
      find.byKey(const ValueKey('voice-typed')),
      'thời tiết ở Huế',
    );
    await tester.testTextInput.receiveAction(TextInputAction.send);
    await tester.pumpAndSettle();
    expect(asked, ['thời tiết ở Huế']);
    expect(find.byType(VoiceAssistantSheet), findsNothing);
  });

  testWidgets('server error keeps the sheet open with the message', (
    tester,
  ) async {
    await openSheet(
      tester,
      voice: FakeVoice(words: 'tìm đường'),
      ask: (_) async => throw const ApiException('Trợ lý đang bận.'),
    );
    expect(find.byType(VoiceAssistantSheet), findsOneWidget);
    expect(find.text('Trợ lý đang bận.'), findsOneWidget);
  });

  testWidgets(
    'voice route fills both points, auto-picks the address and plans',
    (tester) async {
      fixtures.phoneSize(tester, const Size(390, 844));
      final requests = <Uri>[];
      final api = ApiService(
        baseUrl: 'http://native.test',
        client: MockClient((request) async {
          requests.add(request.url);
          if (request.url.path == '/api/rain-route/geocode') {
            return fixtures.respond({
              'results': [
                {
                  'label': 'Chợ Bến Thành, Quận 1',
                  'point': [10.772, 106.698],
                },
                {
                  'label': 'Bến Thành, nơi khác',
                  'point': [11.0, 107.0],
                },
              ],
            });
          }
          return fixtures.respond(routePlan());
        }),
      );
      addTearDown(api.close);
      final key = GlobalKey<RainRoutePanelState>();
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: SingleChildScrollView(
              child: RainRoutePanel(
                key: key,
                api: api,
                onPlan: (_) {},
                onUseLocation: () async =>
                    const UserPosition(LatLng(10.76, 106.68), 40),
              ),
            ),
          ),
        ),
      );
      await key.currentState!.planByVoice(destination: 'chợ Bến Thành');
      await tester.pumpAndSettle();
      // Không mở bảng chọn địa chỉ: lấy kết quả khớp nhất.
      expect(find.text('Bến Thành, nơi khác'), findsNothing);
      final route = requests.last;
      expect(route.path, '/api/rain-route');
      expect(route.queryParameters['start'], '10.76,106.68');
      expect(route.queryParameters['end'], '10.772,106.698');
      expect(find.text('Tuyến phù hợp nhất'), findsOneWidget);
    },
  );

  testWidgets('mic button runs the spoken command on the dashboard', (
    tester,
  ) async {
    fixtures.phoneSize(tester, const Size(390, 844));
    final asked = <Map<String, dynamic>>[];
    final api = ApiService(
      baseUrl: 'http://iot.test',
      client: MockClient((request) async {
        switch (request.url.path) {
          case '/api/devices':
            return fixtures.respond([
              fixtures.station('ESP32_01', 'Trạm Bình Dương'),
            ]);
          case '/api/alerts':
            return fixtures.respond([]);
          case '/api/weather':
            return fixtures.respond(fixtures.mockWeather());
          case '/api/sensor/forecast':
            return fixtures.respond(fixtures.mockForecast('ESP32_01'));
          case '/api/assistant':
            asked.add(jsonDecode(request.body) as Map<String, dynamic>);
            return fixtures.respond({
              'action': 'open_tab',
              'origin': '',
              'destination': '',
              'place': '',
              'tab': 'alerts',
              'reply': 'Mở danh sách cảnh báo.',
              'source': 'rules',
            });
        }
        return fixtures.respond({'error': 'không có'}, 404);
      }),
    );
    addTearDown(api.close);
    final voice = FakeVoice(words: 'có cảnh báo gì không');
    await tester.pumpWidget(
      MyApp(api: api, loadMapTiles: false, autoRefresh: false, voice: voice),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('voice-assistant')));
    await tester.pumpAndSettle();
    expect(asked.single['text'], 'có cảnh báo gì không');
    final stations = asked.single['context']['stations'] as List;
    expect(stations.single['id'], 'ESP32_01');
    expect(stations.single['heat_index'], 35.1);
    expect(
      tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex,
      2,
    );
    expect(voice.spoken, ['Mở danh sách cảnh báo.']);
    expect(find.text('Mở danh sách cảnh báo.'), findsOneWidget);
  });

  for (final (tab, index) in [
    ('weather', 0),
    ('map', 1),
    ('alerts', 2),
    ('settings', 3),
  ]) {
    testWidgets('open_tab $tab switches to tab $index', (tester) async {
      await runOnDashboard(tester, command('open_tab', tab: tab));
      expect(selectedTab(tester), index);
      expect(find.byType(VoiceAssistantSheet), findsNothing);
    });
  }

  testWidgets('unknown tab and plain answers only speak the reply', (
    tester,
  ) async {
    final run = await runOnDashboard(
      tester,
      command('answer', reply: 'Nóng nhất là trạm ESP32_01.'),
    );
    expect(selectedTab(tester), 0);
    expect(run.voice.spoken, ['Nóng nhất là trạm ESP32_01.']);
    expect(find.text('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
    expect(run.requests.where((u) => u.path.contains('rain-route')), isEmpty);
  });

  testWidgets('weather_at a place geocodes it on the weather tab', (
    tester,
  ) async {
    final run = await runOnDashboard(
      tester,
      command('weather_at', place: 'Đà Lạt', reply: 'Đang xem thời tiết ở Đà Lạt.'),
    );
    expect(selectedTab(tester), 0);
    final geocode = run.requests.lastWhere(
      (u) => u.path == '/api/rain-route/geocode',
    );
    expect(geocode.queryParameters['q'], 'Đà Lạt');
    // Lấy luôn kết quả đầu, không mở danh sách chọn địa chỉ.
    expect(find.text('Đà Lạt, Việt Nam'), findsWidgets);
    expect(run.voice.spoken, ['Đang xem thời tiết ở Đà Lạt.']);
  });

  testWidgets('weather_at an unknown place says it was not found', (
    tester,
  ) async {
    final run = await runOnDashboard(
      tester,
      command('weather_at', place: 'Xyzabc', reply: 'Đang xem.'),
      geocode: const [],
    );
    // Hiện trong khung thời tiết và trên thanh thông báo, rồi đọc lên.
    expect(
      find.descendant(
        of: find.byType(SnackBar),
        matching: find.text('Không tìm thấy địa chỉ phù hợp.'),
      ),
      findsOneWidget,
    );
    expect(run.voice.spoken.last, 'Không tìm thấy địa chỉ phù hợp.');
  });

  testWidgets('rain_route with a spoken origin plans between both places', (
    tester,
  ) async {
    final run = await runOnDashboard(
      tester,
      command(
        'rain_route',
        origin: 'chợ Thủ Dầu Một',
        destination: 'chợ Bến Thành',
        reply: 'Đang tìm đường.',
      ),
    );
    expect(selectedTab(tester), 1);
    final route = run.requests.lastWhere((u) => u.path == '/api/rain-route');
    expect(route.queryParameters['start'], '10.98,106.65');
    expect(route.queryParameters['end'], '10.772,106.698');
    expect(find.text('Tuyến phù hợp nhất'), findsOneWidget);
    expect(run.voice.spoken, ['Đang tìm đường.']);
  });

  testWidgets('rain_route to an unknown place reads out the problem', (
    tester,
  ) async {
    final run = await runOnDashboard(
      tester,
      command(
        'rain_route',
        origin: 'chợ Thủ Dầu Một',
        destination: 'Xyzabc',
        reply: 'Đang tìm đường.',
      ),
      geocode: const [],
    );
    expect(selectedTab(tester), 1);
    expect(run.requests.where((u) => u.path == '/api/rain-route'), isEmpty);
    expect(run.voice.spoken.last, startsWith('Không tìm thấy địa chỉ.'));
  });

  testWidgets('locate_me opens the map', (tester) async {
    await runOnDashboard(tester, command('locate_me', reply: 'Đang định vị.'));
    expect(selectedTab(tester), 1);
  });

  for (final (name, voice) in [
    ('silence', FakeVoice(words: '')),
    ('a recognition error', FakeVoice(error: 'no-speech')),
  ]) {
    testWidgets('$name asks the user to repeat without calling the server', (
      tester,
    ) async {
      final asked = <String>[];
      final result = await openSheet(
        tester,
        voice: voice,
        ask: (text) async {
          asked.add(text);
          return const AssistantCommand(action: AssistantAction.answer, reply: '');
        },
      );
      expect(asked, isEmpty);
      expect(result.isCompleted, isFalse);
      expect(find.text('Chưa nghe rõ, bạn nói lại nhé.'), findsOneWidget);
      // Bấm mic lần nữa để nói lại.
      await tester.tap(find.byKey(const ValueKey('voice-mic')));
      await tester.pumpAndSettle();
      expect(voice.listens, 2);
    });
  }
}
