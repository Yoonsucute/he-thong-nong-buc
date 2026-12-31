import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:he_thong_nong_buc/l10n/app_strings.dart';
import 'package:he_thong_nong_buc/main.dart';
import 'package:he_thong_nong_buc/models/assistant.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/services/user_location_service.dart';
import 'package:he_thong_nong_buc/services/voice_io.dart';
import 'package:he_thong_nong_buc/widgets/rain_route_panel.dart';
import 'package:he_thong_nong_buc/widgets/voice_assistant.dart';
import 'package:he_thong_nong_buc/widgets/weather_panel.dart';
import 'package:http/testing.dart';
import 'package:latlong2/latlong.dart';

import 'widget_test.dart' as fixtures;

/// Câu chào khi bấm nút trợ lý (theo buổi trong ngày).
final Matcher greets = allOf(
  startsWith('Chào buổi'),
  contains('Mình là trợ lý AI HeatWatch'),
);

/// Micro giả: lần nghe thứ n "nói" câu thứ n trong [script] (hết câu thì im
/// lặng), hoặc báo thiết bị không nghe được, hoặc báo lỗi nhận dạng.
class FakeVoice implements VoiceIO {
  FakeVoice({
    String words = '',
    List<String>? script,
    this.available = true,
    this.error,
    this.holdSpeech = false,
    this.holdListening = false,
  }) : script = script ?? [words];
  final List<String> script;

  /// Đặt trong [script]: người dùng im lặng (trợ lý vẫn nghe ở khung nhỏ)
  /// cho tới khi test gọi [speakUp]; giữ câu sau cho đúng lúc test muốn.
  static const hold = '<chờ>';
  int _next = 0;

  /// Người dùng nói tiếp câu sau dấu [hold].
  void speakUp() {
    if (_next < script.length && script[_next] == hold) _next++;
  }

  bool get holding => _next < script.length && script[_next] == hold;

  /// false: micro bị chặn hoặc máy không nhận giọng nói. Đổi được giữa chừng
  /// (người dùng vừa cho phép micro).
  bool available;

  /// true: nghe mãi tới khi bị dừng (như người dùng chưa nói xong); dừng thì
  /// báo câu đã nghe được là xong, giống máy thật.
  final bool holdListening;
  void Function(String words, bool done)? _heard;

  /// true: câu đọc chưa xong cho tới khi [finishSpeaking] hoặc bị ngắt lời.
  final bool holdSpeech;
  Completer<void>? _speaking;

  /// Thứ tự việc đã làm: "nói: …", "nghe", "ngắt lời".
  final log = <String>[];

  void finishSpeaking() => _speaking?.complete();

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
    log.add('nghe');
    // Mỗi lần nghe dùng một câu (kể cả khi micro hỏng), trừ dấu [hold].
    var words = '';
    if (!holding && _next < script.length) words = script[_next++];
    if (!available) return false;
    if (holdListening) {
      _heard = (_, _) => onWords(words, true);
      scheduleMicrotask(() => onWords(words.split(' ').first, false));
      return true;
    }
    scheduleMicrotask(() {
      if (error != null) return onError(error!);
      onWords(words.split(' ').first, false);
      onWords(words, true);
    });
    return true;
  }

  @override
  Future<void> stopListening() async {
    final heard = _heard;
    if (heard == null) return;
    _heard = null;
    log.add('tắt mic');
    heard('', true);
  }

  @override
  Future<void> speak(String text) async {
    spoken.add(text);
    log.add('nói: $text');
    if (!holdSpeech) return;
    final done = _speaking = Completer<void>();
    await done.future;
  }

  @override
  Future<void> stopSpeaking() async {
    final speaking = _speaking;
    if (speaking != null && !speaking.isCompleted) {
      log.add('ngắt lời');
      speaking.complete();
    }
  }
}

Map<String, Object?> routePlan() => {
  'routes': [
    {
      'id': 'route-1',
      'distance_km': 5,
      'duration_seconds': 600,
      'heat_complete': true,
      'max_heat_index': 39,
      'heat_risk': 'high',
      'heat_source_percent': {'esp32': 100, 'lstm': 0, 'simulated': 0},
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

// Tuyến dẫn đường thử: từ (10.77, 106.70) lên bắc 600 m rồi rẽ phải sang
// đông 600 m. [east] dời cả tuyến sang đông (tuyến khác hoặc tuyến tìm lại).
const lat0 = 10.77, lon0 = 106.70;
final mPerDegLon = 111320.0 * math.cos(10.7754 * math.pi / 180);
LatLng at(double north, double east) =>
    LatLng(lat0 + north / 111320.0, lon0 + east / mPerDegLon);

Map<String, Object?> navRoute(String id, {double east = 0}) => {
  'id': id,
  'distance_km': 1.2,
  'duration_seconds': 360,
  'heat_complete': true,
  'max_heat_index': 37,
  'heat_risk': 'moderate',
  'heat_source_percent': {'esp32': 100, 'lstm': 0, 'simulated': 0},
  'geometry': [
    for (var i = 0; i <= 6; i++)
      [at(i * 100, east).latitude, at(i * 100, east).longitude],
    for (var j = 1; j <= 6; j++)
      [at(600, east + j * 100).latitude, at(600, east + j * 100).longitude],
  ],
  'segments': [
    {
      'start_index': 0,
      'end_index': 12,
      'heat_source': 'esp32',
      'heat_index': 37,
      'risk': 'moderate',
      'probability_percent': 30,
    },
  ],
  'steps': [
    {'type': 1, 'begin_index': 0, 'text': 'Xuất phát theo Lê Lợi'},
    {'type': 10, 'begin_index': 6, 'text': 'Rẽ phải vào Hàm Nghi'},
    {'type': 4, 'begin_index': 12, 'text': 'Đến nơi'},
  ],
};

Map<String, Object?> navPlan({double east = 0, bool twoRoutes = false}) => {
  'routes': [
    navRoute('route-1', east: east),
    if (twoRoutes) navRoute('route-2', east: east + 500),
  ],
  'recommended_route_id': 'route-1',
  'shortest_route_id': 'route-1',
  'lowest_risk_route_id': 'route-1',
  'reasons': {'recommended': 'Cân bằng điểm rủi ro và thời gian.'},
  'warnings': [],
};

Map<String, Object?> command(
  String action, {
  String origin = '',
  String destination = '',
  String place = '',
  String tab = 'none',
  String reply = 'Được.',
  String awaiting = '',
  int departMinutes = 0,
}) => {
  'action': action,
  'origin': origin,
  'destination': destination,
  'place': place,
  'tab': tab,
  'reply': reply,
  'awaiting': awaiting,
  'depart_minutes': departMinutes,
  'source': 'rules',
};

/// Dựng một màn có nút mở khung trợ lý, bấm nút; kết quả về qua completer.
Future<Completer<AssistantCommand?>> openSheet(
  WidgetTester tester, {
  required VoiceIO voice,
  required Future<AssistantCommand> Function(String text) ask,
  AssistantConversation? conversation,
}) async {
  final result = Completer<AssistantCommand?>();
  await tester.pumpWidget(
    MaterialApp(
      home: Builder(
        builder: (context) => Scaffold(
          body: TextButton(
            onPressed: () async => result.complete(
              await showVoiceAssistant(
                context,
                ask: ask,
                voice: voice,
                conversation: conversation,
              ),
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

/// GPS giả cho nút "Định vị" và điểm đi mặc định.
void mockLocation(WidgetTester tester, LatLng point) {
  const channel = MethodChannel('heatwatch/location');
  final messenger = tester.binding.defaultBinaryMessenger;
  messenger.setMockMethodCallHandler(
    channel,
    (call) async => {
      'status': 'success',
      'latitude': point.latitude,
      'longitude': point.longitude,
      'accuracy': 10.0,
    },
  );
  addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
}

class DashboardRun {
  DashboardRun(this.requests, this.asked, this.voice, this.gps);
  final List<Uri> requests;

  /// Thân các yêu cầu gửi tới /api/assistant theo thứ tự.
  final List<Map<String, dynamic>> asked;
  final FakeVoice voice;
  final StreamController<UserPosition> gps;

  List<Uri> get routeRequests =>
      requests.where((u) => u.path == '/api/rain-route').toList();
}

/// Mở app thật với máy chủ giả. Trợ lý lần lượt trả lời theo [replies]
/// (hết thì trả lời "Ừ."); người dùng lần lượt nói theo [say].
Future<DashboardRun> runOnDashboard(
  WidgetTester tester,
  List<Map<String, Object?>> replies, {
  List<String> say = const ['câu nói thử'],
  List<Map<String, Object?>>? geocode,
  List<Map<String, Object?>>? plans,
  bool tapMic = true,
  double width = 390,
  bool liveGps = false,
  bool holdSpeech = false,
  bool micWorks = true,
  bool wakeWord = false,
  Map<String, Object?>? weather,
  bool noStationNearby = false,
}) async {
  fixtures.phoneSize(tester, Size(width, 844));
  final requests = <Uri>[];
  final asked = <Map<String, dynamic>>[];
  var planIndex = 0;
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
          if (noStationNearby) {
            return fixtures.respond({
              'error': 'Chưa có trạm đo đang hoạt động trong bán kính 3 km.',
              'code': 'weather_unavailable',
              'radius_km': 3,
            }, 503);
          }
          return fixtures.respond(weather ?? fixtures.mockWeather());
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
                        ? [at(600, 600).latitude, at(600, 600).longitude]
                        : [10.98, 106.65],
                  },
                ],
          });
        case '/api/rain-route':
          if (plans == null) return fixtures.respond(routePlan());
          final plan = plans[math.min(planIndex, plans.length - 1)];
          planIndex++;
          return fixtures.respond(plan);
        case '/api/assistant':
          asked.add(jsonDecode(request.body) as Map<String, dynamic>);
          final reply = asked.length <= replies.length
              ? replies[asked.length - 1]
              : command('answer', reply: 'Ừ.');
          return fixtures.respond(reply);
      }
      return fixtures.respond({'error': 'không có'}, 404);
    }),
  );
  addTearDown(api.close);
  final gps = StreamController<UserPosition>.broadcast();
  addTearDown(gps.close);
  final voice = FakeVoice(
    script: say,
    holdSpeech: holdSpeech,
    available: micWorks,
  );
  // Câu gọi: bật sau hộp xin quyền vị trí, đọc lựa chọn bật/tắt trong bộ
  // nhớ máy (giả).
  if (wakeWord) {
    SharedPreferences.setMockInitialValues({});
    mockLocation(tester, const LatLng(10.98, 106.65));
  }
  await tester.pumpWidget(
    MyApp(
      api: api,
      loadMapTiles: false,
      autoRefresh: false,
      voice: voice,
      // liveGps: dùng GPS thật của app (dẫn đường nền hoặc hỏi 3 giây/lần).
      navigationPositions: liveGps ? null : () => gps.stream,
      wakeWord: wakeWord,
    ),
  );
  await tester.pumpAndSettle();
  if (tapMic) await tapMicButton(tester);
  return DashboardRun(requests, asked, voice, gps);
}

/// Mở khung trợ lý lớn: bấm nút trợ lý, hoặc (đang trò chuyện ở khung nhỏ)
/// chạm vào dòng chữ của khung nhỏ.
Future<void> tapMicButton(WidgetTester tester) async {
  final caption = find.byKey(const ValueKey('live-caption'));
  await tester.tap(
    caption.evaluate().isNotEmpty
        ? caption
        : find.byKey(const ValueKey('voice-assistant')),
  );
  await tester.pumpAndSettle();
}

/// Đang trò chuyện ở khung nhỏ: người dùng nói câu tiếp theo (sau dấu
/// [FakeVoice.hold]) mà không bấm gì.
Future<void> speakUp(DashboardRun run, WidgetTester tester) async {
  run.voice.speakUp();
  await tester.pump(const Duration(seconds: 1));
  await tester.pumpAndSettle();
}

Finder liveBar() => find.byKey(const ValueKey('live-assistant'));

/// Chữ đang hiện ở khung nhỏ.
Finder inLiveCaption(String text) => find.descendant(
  of: find.byKey(const ValueKey('live-caption')),
  matching: find.text(text),
);

/// Đóng khung trợ lý nếu đang mở (vuốt xuống / bấm ra ngoài).
Future<void> closeSheet(WidgetTester tester) async {
  if (find.byType(VoiceAssistantSheet).evaluate().isEmpty) return;
  final navigator = tester.state<NavigatorState>(find.byType(Navigator).first);
  navigator.pop();
  await tester.pumpAndSettle();
}

Future<void> drive(DashboardRun run, WidgetTester tester, LatLng point) async {
  run.gps.add(UserPosition(point, 10));
  await tester.pumpAndSettle();
}

int selectedTab(WidgetTester tester) =>
    tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex;

String headline(WidgetTester tester) => tester
    .widget<Text>(find.byKey(const ValueKey('navigation-headline')))
    .data!;

/// Hội thoại đầy đủ: "tìm đường" → hỏi nơi đến → "chợ Bến Thành" → tìm
/// tuyến, hỏi có dẫn đường không → "có" → bắt đầu dẫn đường.
Future<DashboardRun> startNavigationByVoice(
  WidgetTester tester, {
  List<Map<String, Object?>>? plans,
  List<String> more = const [],
  List<Map<String, Object?>> moreReplies = const [],
  double width = 390,
  bool liveGps = false,
}) async {
  mockLocation(tester, at(0, 0));
  return runOnDashboard(
    tester,
    [
      command('answer', reply: 'Bạn muốn đi đến đâu?', awaiting: 'destination'),
      command(
        'rain_route',
        destination: 'chợ Bến Thành',
        reply: 'Đang tìm đường tránh mưa đến chợ Bến Thành.',
      ),
      command('nav_start', reply: 'Bắt đầu dẫn đường đến chợ Bến Thành.'),
      ...moreReplies,
    ],
    // Bắt đầu dẫn đường xong người dùng im lặng; câu [more] nói khi test
    // gọi [speakUp].
    say: ['tìm đường', 'chợ Bến Thành', 'có', FakeVoice.hold, ...more],
    plans: plans ?? [navPlan()],
    width: width,
    liveGps: liveGps,
  );
}

/// Dẫn đường nền giả (kênh heatwatch/system + luồng heatwatch/navigation_fixes).
class BackgroundNav {
  final calls = <MethodCall>[];
  MockStreamHandlerEventSink? sink;
  int listens = 0, cancels = 0;

  List<String> get methods => [for (final c in calls) c.method];
  Map get lastNotice =>
      calls.lastWhere((c) => c.method == 'updateNavigation').arguments as Map;

  void fix(LatLng point, {double accuracy = 10}) => sink!.success({
    'latitude': point.latitude,
    'longitude': point.longitude,
    'accuracy': accuracy,
    'timestamp': 0,
  });
}

BackgroundNav mockBackgroundNav(WidgetTester tester, {bool supported = true}) {
  final nav = BackgroundNav();
  final messenger = tester.binding.defaultBinaryMessenger;
  const system = MethodChannel('heatwatch/system');
  const fixes = EventChannel('heatwatch/navigation_fixes');
  messenger.setMockMethodCallHandler(system, (call) async {
    nav.calls.add(call);
    return call.method == 'startNavigation' ? supported : null;
  });
  messenger.setMockStreamHandler(
    fixes,
    MockStreamHandler.inline(
      onListen: (arguments, events) {
        nav.listens++;
        nav.sink = events;
      },
      onCancel: (arguments) => nav.cancels++,
    ),
  );
  addTearDown(() {
    messenger.setMockMethodCallHandler(system, null);
    messenger.setMockStreamHandler(fixes, null);
  });
  return nav;
}

/// Đếm số lần app hỏi vị trí (đường dự phòng khi không có dẫn đường nền).
List<LatLng> countLocate(WidgetTester tester, LatLng Function() where) {
  final asked = <LatLng>[];
  const channel = MethodChannel('heatwatch/location');
  tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(channel, (
    call,
  ) async {
    final point = where();
    asked.add(point);
    return {
      'status': 'success',
      'latitude': point.latitude,
      'longitude': point.longitude,
      'accuracy': 10.0,
    };
  });
  return asked;
}

Future<void> stopByButton(WidgetTester tester) async {
  await tester.ensureVisible(find.byKey(const ValueKey('nav-stop')));
  await tester.tap(find.byKey(const ValueKey('nav-stop')));
  await tester.pumpAndSettle();
}

void main() {
  group('female Vietnamese voice', () {
    Map<String, String> v(String name, String locale, [String? gender]) => {
      'name': name,
      'locale': locale,
      'gender': ?gender,
    };

    test('Edge picks HoaiMy, never NamMinh', () {
      expect(
        pickFemaleVietnameseVoice([
          v(
            'Microsoft NamMinh Online (Natural) - Vietnamese (Vietnam)',
            'vi-VN',
          ),
          v('Microsoft An - Vietnamese (Vietnam)', 'vi-VN'),
          v(
            'Microsoft HoaiMy Online (Natural) - Vietnamese (Vietnam)',
            'vi-VN',
          ),
          v('Microsoft Xiaoxiao Online (Natural) - Chinese', 'zh-CN'),
        ])!['name'],
        startsWith('Microsoft HoaiMy'),
      );
    });

    test('Chrome, iPhone and Android female voices', () {
      expect(
        pickFemaleVietnameseVoice([
          v('Google US English', 'en-US'),
          v('Google Tiếng Việt', 'vi-VN'),
        ]),
        {'name': 'Google Tiếng Việt', 'locale': 'vi-VN'},
      );
      expect(
        pickFemaleVietnameseVoice([v('Linh', 'vi-VN', 'female')])!['name'],
        'Linh',
      );
      expect(
        pickFemaleVietnameseVoice([
          v('vi-vn-x-vid-local', 'vi-VN'),
          v('vi-vn-x-gft-local', 'vi-VN'),
          v('vi-vn-x-gft-network', 'vi-VN'),
        ])!['name'],
        'vi-vn-x-gft-network',
      );
    });

    test(
      'unknown Vietnamese voice is still used; only men or none gives null',
      () {
        expect(
          pickFemaleVietnameseVoice([
            v('Vietnamese voice 1', 'vi_VN'),
          ])!['name'],
          'Vietnamese voice 1',
        );
        expect(
          pickFemaleVietnameseVoice([
            v('Microsoft NamMinh Online (Natural)', 'vi-VN'),
            v('Someone', 'vi-VN', 'male'),
          ]),
          isNull,
        );
        expect(pickFemaleVietnameseVoice([]), isNull);
        expect(
          pickFemaleVietnameseVoice([
            'x',
            3,
            null,
            {'name': ''},
            {'locale': 'vi'},
          ]),
          isNull,
        );
        expect(
          pickFemaleVietnameseVoice([
            v('Microsoft Zira Desktop', 'en-US', 'female'),
          ]),
          isNull,
        );
      },
    );

    test('this Windows PC: only Microsoft An still reads Vietnamese', () {
      final windows = [
        v('Microsoft David - English (United States)', 'en-US'),
        v('Microsoft Zira - English (United States)', 'en-US'),
        v('Microsoft Mark - English (United States)', 'en-US'),
        v('Microsoft An - Vietnamese (Vietnam)', 'vi-VN'),
      ];
      expect(pickVoice(windows, 'vi')!['name'], startsWith('Microsoft An'));
      expect(pickVoice(windows, 'en')!['name'], startsWith('Microsoft Zira'));
      // Không có giọng tiếng Việt: không để giọng tiếng Anh đọc câu tiếng Việt.
      expect(pickVoice(windows.take(3).toList(), 'vi'), isNull);
    });

    test('English replies use a female English voice', () {
      expect(
        pickFemaleEnglishVoice([
          v('Google UK English Male', 'en-GB'),
          v('Google US English', 'en-US'),
        ])!['name'],
        'Google US English',
      );
      expect(
        pickFemaleEnglishVoice([
          v('Microsoft Guy Online (Natural)', 'en-US'),
          v('Microsoft Aria Online (Natural)', 'en-US'),
        ])!['name'],
        startsWith('Microsoft Aria'),
      );
      expect(
        pickFemaleEnglishVoice([v('Samantha', 'en-US', 'female')])!['name'],
        'Samantha',
      );
      expect(pickFemaleEnglishVoice([v('Microsoft David', 'en-US')]), isNull);
      // Chỉ có giọng nam tiếng Anh thì vẫn đọc được câu tiếng Anh.
      expect(
        pickVoice([v('Microsoft David', 'en-US')], 'en')!['name'],
        'Microsoft David',
      );
    });

    test('Chrome on Windows has no female voice: the server reads instead', () {
      final chrome = [
        v('Microsoft David - English (United States)', 'en-US'),
        v('Microsoft Zira - English (United States)', 'en-US'),
        v('Google US English', 'en-US'),
        v('Google Deutsch', 'de-DE'),
      ];
      expect(pickFemaleVoice(chrome, 'vi'), isNull);
      expect(
        pickFemaleVoice(chrome, 'en')!['name'],
        startsWith('Microsoft Zira'),
      );
      // Edge có HoaiMy: đọc ngay trên trình duyệt, không cần máy chủ.
      expect(
        pickFemaleVoice([
          v('Microsoft An - Vietnamese (Vietnam)', 'vi-VN'),
          v(
            'Microsoft HoaiMy Online (Natural) - Vietnamese (Vietnam)',
            'vi-VN',
          ),
        ], 'vi')!['name'],
        startsWith('Microsoft HoaiMy'),
      );
      // Chỉ có giọng nam "An": giọng nữ để máy chủ đọc.
      expect(
        pickFemaleVoice([v('Microsoft An - Vietnamese', 'vi-VN')], 'vi'),
        isNull,
      );
    });

    test('server voice address carries the sentence and its language', () {
      final api = ApiService(baseUrl: 'http://127.0.0.1:5000');
      final url = Uri.parse(
        api.voiceUrl('Chào buổi tối! Bạn cần gì & ở đâu?', 'vi'),
      );
      expect(url.origin, 'http://127.0.0.1:5000');
      expect(url.path, '/api/tts');
      expect(url.queryParameters, {
        'text': 'Chào buổi tối! Bạn cần gì & ở đâu?',
        'lang': 'vi',
      });
    });

    test('reply language decides the voice', () {
      const vietnamese = [
        'Xin chào bạn!',
        'Đang xem thời tiết ở Huế.',
        'tram nao nong nhat',
        'mo ban do',
        'Hue co mua khong',
        '',
      ];
      const english = [
        'Hi! You can say: find a route to Ben Thanh Market.',
        'Checking the weather in Hue.',
        "I don't have any station readings yet.",
        'Okay. Tell me whenever you need something.',
        'Navigation isn\'t running. Where do you want to go?',
        'Starting navigation.',
        'Navigation stopped.',
      ];
      for (final text in vietnamese) {
        expect(looksEnglish(text), isFalse, reason: text);
      }
      for (final text in english) {
        expect(looksEnglish(text), isTrue, reason: text);
      }
    });

    test('voice sounds a bit higher and livelier than default', () {
      expect(DeviceVoiceIO.pitch, greaterThan(1.0));
      expect(DeviceVoiceIO.pitch, lessThanOrEqualTo(1.3));
      expect(DeviceVoiceIO.speechRateWeb, greaterThanOrEqualTo(1.0));
      expect(DeviceVoiceIO.speechRateDevice, greaterThanOrEqualTo(.5));
    });
  });

  test('assistant API parses the command and reports server errors', () async {
    final sent = <Map<String, dynamic>>[];
    var status = 200;
    final api = ApiService(
      baseUrl: 'http://native.test',
      client: MockClient((request) async {
        sent.add(jsonDecode(request.body) as Map<String, dynamic>);
        return status == 200
            ? fixtures.respond(
                command(
                  'rain_route',
                  destination: 'chợ Bến Thành',
                  reply: 'Đang tìm đường.',
                ),
              )
            : fixtures.respond({'error': 'Bạn hỏi nhanh quá.'}, status);
      }),
    );
    addTearDown(api.close);
    final result = await api.assistant(
      'tìm đường đến chợ Bến Thành',
      context: {'tab': 'map'},
      session: 'phien_abc-12345',
    );
    expect(result.action, AssistantAction.rainRoute);
    expect(result.destination, 'chợ Bến Thành');
    expect(result.fromAi, isFalse);
    expect(sent.single['text'], 'tìm đường đến chợ Bến Thành');
    expect(sent.single['context'], {'tab': 'map'});
    // Mã phiên chat: máy chủ giữ hội thoại của phiên này cho Gemini.
    expect(sent.single['session'], 'phien_abc-12345');

    status = 429;
    await expectLater(
      api.assistant('mở bản đồ'),
      throwsA(
        isA<ApiException>().having(
          (e) => e.message,
          'message',
          'Bạn hỏi nhanh quá.',
        ),
      ),
    );
  });

  test('new navigation actions and awaiting are parsed safely', () {
    AssistantCommand parse(Map<String, Object?> json) =>
        AssistantCommand.fromJson(Map<String, dynamic>.from(json));
    expect(parse(command('nav_start')).action, AssistantAction.navStart);
    expect(parse(command('nav_stop')).action, AssistantAction.navStop);
    expect(parse(command('reroute')).action, AssistantAction.reroute);
    expect(
      parse(command('answer', awaiting: 'destination')).awaiting,
      'destination',
    );
    expect(parse(command('answer', awaiting: 'lung tung')).awaiting, '');
    expect(parse({...command('answer')}..remove('awaiting')).awaiting, '');
    expect(() => parse(command('bay')), throwsFormatException);
  });

  test('conversation keeps recent turns and forgets after a long pause', () {
    var now = DateTime(2026, 12, 6, 9);
    final chat = AssistantConversation(clock: () => now);
    addTearDown(chat.dispose);
    chat
      ..addUser('tìm đường')
      ..addAssistant('Bạn muốn đi đến đâu?', awaiting: 'destination')
      ..addUser('chợ Bến Thành');
    expect(chat.awaiting, 'destination');
    // Câu đang gửi không lặp lại trong lịch sử.
    expect(chat.history(), [
      {'role': 'user', 'text': 'tìm đường'},
      {'role': 'assistant', 'text': 'Bạn muốn đi đến đâu?'},
    ]);
    for (var i = 0; i < 20; i++) {
      chat
        ..addUser('câu $i')
        ..addAssistant('đáp $i');
    }
    expect(chat.turns.length, AssistantConversation.maxTurns);
    expect(chat.history().length, 8);
    expect(chat.awaiting, '');
    chat.addAssistant('Bắt đầu dẫn đường không?', awaiting: 'bất kỳ');
    expect(chat.awaiting, '');
    // Một phiên chat cho cả cuộc trò chuyện: mã không đổi giữa các lượt.
    final session = chat.sessionId;
    expect(session, matches(RegExp(r'^[A-Za-z0-9_-]{8,64}$')));
    chat.addUser('nữa');
    expect(chat.sessionId, session);
    now = now.add(const Duration(minutes: 6));
    chat.refresh();
    expect(chat.turns, isEmpty);
    // Bắt đầu cuộc trò chuyện mới: phiên mới.
    expect(chat.sessionId, isNot(session));
    chat.addUser('chào');
    final second = chat.sessionId;
    now = now.add(const Duration(minutes: 6));
    chat.addUser('chào lại');
    expect(chat.sessionId, isNot(second));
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
    final returned = await result.future;
    expect(voice.listens, 1);
    expect(asked, ['mở bản đồ']);
    expect(returned?.tab, 'map');
    expect(find.byType(VoiceAssistantSheet), findsNothing);
  });

  testWidgets('typed chat works when the microphone is unavailable', (
    tester,
  ) async {
    final voice = FakeVoice(available: false);
    final asked = <String>[];
    final result = await openSheet(
      tester,
      voice: voice,
      ask: (text) async {
        asked.add(text);
        return const AssistantCommand(
          action: AssistantAction.answer,
          reply: 'Huế đang 31 độ.',
        );
      },
    );
    expect(find.textContaining('chưa nhận được giọng nói'), findsOneWidget);
    await tester.enterText(
      find.byKey(const ValueKey('voice-typed')),
      'Huế bao nhiêu độ',
    );
    await tester.testTextInput.receiveAction(TextInputAction.send);
    await tester.pumpAndSettle();
    expect(asked, ['Huế bao nhiêu độ']);
    // Trò chuyện: khung vẫn mở, hiện cả hai lượt nói và đọc câu trả lời.
    expect(result.isCompleted, isFalse);
    expect(find.text('Huế bao nhiêu độ'), findsOneWidget);
    expect(find.text('Huế đang 31 độ.'), findsOneWidget);
    expect(voice.spoken, ['Huế đang 31 độ.']);
  });

  testWidgets('a follow-up question listens again and carries on the chat', (
    tester,
  ) async {
    final voice = FakeVoice(script: ['tìm đường', 'chợ Bến Thành']);
    final chat = AssistantConversation();
    addTearDown(chat.dispose);
    final seen = <({String text, String awaiting, int history})>[];
    final result = await openSheet(
      tester,
      voice: voice,
      conversation: chat,
      ask: (text) async {
        seen.add((
          text: text,
          awaiting: chat.awaiting,
          history: chat.history().length,
        ));
        return text == 'tìm đường'
            ? const AssistantCommand(
                action: AssistantAction.answer,
                reply: 'Bạn muốn đi đến đâu?',
                awaiting: 'destination',
              )
            : const AssistantCommand(
                action: AssistantAction.rainRoute,
                reply: 'Đang tìm đường.',
                destination: 'chợ Bến Thành',
              );
      },
    );
    expect(voice.listens, 2);
    expect(seen, [
      (text: 'tìm đường', awaiting: '', history: 0),
      (text: 'chợ Bến Thành', awaiting: 'destination', history: 2),
    ]);
    expect(voice.spoken, ['Bạn muốn đi đến đâu?']);
    expect((await result.future)?.destination, 'chợ Bến Thành');
  });

  testWidgets('reopening a long chat shows the newest message', (tester) async {
    final chat = AssistantConversation();
    addTearDown(chat.dispose);
    for (var i = 0; i < 6; i++) {
      chat
        ..addUser('câu hỏi số $i')
        ..addAssistant('câu trả lời số $i');
    }
    await openSheet(
      tester,
      voice: FakeVoice(),
      conversation: chat,
      ask: (_) async =>
          const AssistantCommand(action: AssistantAction.answer, reply: ''),
    );
    final list = tester.getRect(find.byKey(const ValueKey('voice-chat')));
    final newest = tester.getRect(find.text('câu trả lời số 5'));
    expect(newest.bottom, lessThanOrEqualTo(list.bottom + 1));
    expect(newest.top, greaterThanOrEqualTo(list.top));
  });

  testWidgets('after an answer it listens on; idle silence closes it', (
    tester,
  ) async {
    final voice = FakeVoice(script: ['xin chào']);
    final result = await openSheet(
      tester,
      voice: voice,
      ask: (_) async => const AssistantCommand(
        action: AssistantAction.answer,
        reply: 'Chào bạn!',
      ),
    );
    // Trả lời xong thì nghe tiếp câu sau, không bắt bấm lại.
    expect(find.text('Chào bạn!'), findsOneWidget);
    expect(find.text('Đang nghe…'), findsOneWidget);
    expect(voice.listens, greaterThanOrEqualTo(2));
    // Chưa đủ assistantIdleClose: vẫn nghe, không báo "chưa nghe rõ".
    await tester.pump(assistantIdleClose - const Duration(seconds: 1));
    expect(find.byType(VoiceAssistantSheet), findsOneWidget);
    expect(find.textContaining('Chưa nghe rõ'), findsNothing);
    // Đủ assistantIdleClose: tự tắt như bấm X.
    await tester.pump(const Duration(seconds: 1));
    await tester.pumpAndSettle();
    expect(find.byType(VoiceAssistantSheet), findsNothing);
    expect(result.isCompleted, isTrue);
    expect(await result.future, isNull);
    expect(voice.spoken, ['Chào bạn!']);
  });

  testWidgets('talking before idle close keeps it open and restarts the count', (
    tester,
  ) async {
    final voice = FakeVoice(
      script: ['xin chào', FakeVoice.hold, 'trạm nào nóng nhất'],
    );
    final asked = <String>[];
    await openSheet(
      tester,
      voice: voice,
      ask: (text) async {
        asked.add(text);
        return AssistantCommand(
          action: AssistantAction.answer,
          reply: 'Trả lời ${asked.length}.',
        );
      },
    );
    await tester.pump(assistantIdleClose - const Duration(seconds: 2));
    voice.speakUp();
    await tester.pump(const Duration(seconds: 1));
    expect(asked, ['xin chào', 'trạm nào nóng nhất']);
    // Đếm lại từ câu mới: chưa đủ assistantIdleClose sau câu thứ hai vẫn mở.
    await tester.pump(assistantIdleClose - const Duration(seconds: 1));
    expect(find.byType(VoiceAssistantSheet), findsOneWidget);
    await tester.pump(const Duration(seconds: 2));
    await tester.pumpAndSettle();
    expect(find.byType(VoiceAssistantSheet), findsNothing);
  });

  testWidgets('before the first sentence silence does not close it', (
    tester,
  ) async {
    final voice = FakeVoice(script: ['']);
    await openSheet(
      tester,
      voice: voice,
      ask: (_) async =>
          const AssistantCommand(action: AssistantAction.answer, reply: 'Ừ.'),
    );
    await tester.pump(const Duration(seconds: 30));
    await tester.pumpAndSettle();
    expect(find.byType(VoiceAssistantSheet), findsOneWidget);
    expect(find.textContaining('Chưa nghe rõ'), findsOneWidget);
  });

  testWidgets('typing on the keyboard is never cut off by the 12 s', (
    tester,
  ) async {
    final voice = FakeVoice(script: ['xin chào']);
    await openSheet(
      tester,
      voice: voice,
      ask: (_) async =>
          const AssistantCommand(action: AssistantAction.answer, reply: 'Ừ.'),
    );
    await tester.tap(find.byKey(const ValueKey('voice-keyboard')));
    await tester.pump();
    await tester.pump(const Duration(seconds: 30));
    await tester.pumpAndSettle();
    expect(find.byType(VoiceAssistantSheet), findsOneWidget);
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
          return const AssistantCommand(
            action: AssistantAction.answer,
            reply: '',
          );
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
      final problem = await key.currentState!.planByVoice(
        destination: 'chợ Bến Thành',
      );
      await tester.pumpAndSettle();
      expect(problem, isNull);
      // Không mở bảng chọn địa chỉ: lấy kết quả khớp nhất.
      expect(find.text('Bến Thành, nơi khác'), findsNothing);
      final route = requests.last;
      expect(route.path, '/api/rain-route');
      expect(route.queryParameters['start'], '10.76,106.68');
      expect(route.queryParameters['end'], '10.772,106.698');
      expect(find.text('Tuyến phù hợp nhất'), findsOneWidget);
      expect(key.currentState!.selectedRoute?.id, 'route-1');
      expect(key.currentState!.destinationLabel, 'chợ Bến Thành');
    },
  );

  testWidgets('mic button runs the spoken command on the dashboard', (
    tester,
  ) async {
    final run = await runOnDashboard(
      tester,
      [command('open_tab', tab: 'alerts', reply: 'Mở danh sách cảnh báo.')],
      say: ['có cảnh báo gì không'],
    );
    expect(run.asked.single['text'], 'có cảnh báo gì không');
    final stations = run.asked.single['context']['stations'] as List;
    expect(stations.single['id'], 'ESP32_01');
    expect(stations.single['heat_index'], 35.1);
    // Lịch sử chỉ có câu chào của trợ lý.
    final history = run.asked.single['context']['history'] as List;
    expect(history.single['role'], 'assistant');
    expect(history.single['text'], greets);
    expect(selectedTab(tester), 2);
    expect(run.voice.spoken, [greets, 'Mở danh sách cảnh báo.']);
    // Làm lệnh xong trợ lý thu về khung nhỏ, câu trả lời hiện ở đó.
    expect(find.byType(VoiceAssistantSheet), findsNothing);
    expect(inLiveCaption('Mở danh sách cảnh báo.'), findsOneWidget);
  });

  for (final (tab, index) in [
    ('weather', 0),
    ('map', 1),
    ('alerts', 2),
    ('settings', 3),
  ]) {
    testWidgets('open_tab $tab switches to tab $index', (tester) async {
      await runOnDashboard(tester, [command('open_tab', tab: tab)]);
      expect(selectedTab(tester), index);
      expect(find.byType(VoiceAssistantSheet), findsNothing);
    });
  }

  testWidgets('chat answers stay in the sheet and are read out', (
    tester,
  ) async {
    final run = await runOnDashboard(tester, [
      command('answer', reply: 'Nóng nhất là trạm ESP32_01.'),
    ]);
    expect(selectedTab(tester), 0);
    expect(find.byType(VoiceAssistantSheet), findsOneWidget);
    expect(run.voice.spoken, [greets, 'Nóng nhất là trạm ESP32_01.']);
    expect(find.text('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
    expect(run.requests.where((u) => u.path.contains('rain-route')), isEmpty);
  });

  testWidgets('weather_at a place geocodes it on the weather tab', (
    tester,
  ) async {
    final run = await runOnDashboard(tester, [
      command(
        'weather_at',
        place: 'Đà Lạt',
        reply: 'Đang xem thời tiết ở Đà Lạt.',
      ),
    ]);
    expect(selectedTab(tester), 0);
    final geocode = run.requests.lastWhere(
      (u) => u.path == '/api/rain-route/geocode',
    );
    expect(geocode.queryParameters['q'], 'Đà Lạt');
    // Lấy luôn kết quả đầu, không mở danh sách chọn địa chỉ.
    expect(find.text('Đà Lạt, Việt Nam'), findsWidgets);
    // Hỏi thời tiết: app đọc trực tiếp số liệu thời tiết vừa tải (không lặp lại câu reply thừa).
    expect(run.voice.spoken, [greets, startsWith('Ở Đà Lạt bây giờ')]);
  });

  testWidgets('weather_at an unknown place says it was not found', (
    tester,
  ) async {
    final run = await runOnDashboard(tester, [
      command('weather_at', place: 'Xyzabc', reply: 'Đang xem.'),
    ], geocode: const []);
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

  testWidgets(
    'rain_route with a spoken origin plans and asks to start navigating',
    (tester) async {
      final run = await runOnDashboard(tester, [
        command(
          'rain_route',
          origin: 'chợ Thủ Dầu Một',
          destination: 'chợ Bến Thành',
          reply: 'Đang tìm đường.',
        ),
      ]);
      expect(selectedTab(tester), 1);
      final route = run.routeRequests.last;
      expect(route.queryParameters['start'], '10.98,106.65');
      expect(
        route.queryParameters['end'],
        '${at(600, 600).latitude},${at(600, 600).longitude}',
      );
      expect(find.text('Tuyến phù hợp nhất'), findsOneWidget);
      expect(run.voice.spoken.first, greets);
      expect(run.voice.spoken[1], 'Đang tìm đường.');
      expect(
        run.voice.spoken[2],
        'Tìm được tuyến 5,0 km, khoảng 10 phút. '
        'Bạn muốn bắt đầu dẫn đường không?',
      );
      // Hỏi ở khung nhỏ rồi nghe câu trả lời luôn (người dùng chưa nói gì),
      // bản đồ vẫn hiện tuyến đường.
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(liveBar(), findsOneWidget);
      final asked = run.voice.log.indexWhere(
        (l) => l.contains('bắt đầu dẫn đường không'),
      );
      expect(run.voice.log.sublist(asked + 1), contains('nghe'));
    },
  );

  testWidgets('rain_route to an unknown place reads out the problem', (
    tester,
  ) async {
    final run = await runOnDashboard(tester, [
      command(
        'rain_route',
        origin: 'chợ Thủ Dầu Một',
        destination: 'Xyzabc',
        reply: 'Đang tìm đường.',
      ),
    ], geocode: const []);
    expect(selectedTab(tester), 1);
    expect(run.routeRequests, isEmpty);
    expect(run.voice.spoken.last, startsWith('Không tìm thấy địa chỉ.'));
    expect(find.byType(VoiceAssistantSheet), findsNothing);
    // Câu báo lỗi cũng nằm trong cuộc trò chuyện: mở lại vẫn thấy.
    await tester.pump(const Duration(seconds: 5));
    await tapMicButton(tester);
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('voice-chat')),
        matching: find.textContaining('Không tìm thấy địa chỉ.'),
      ),
      findsOneWidget,
    );
    expect(run.voice.spoken.last, 'Mình đây. Bạn cần mình giúp gì thêm không?');
  });

  testWidgets('rain_route from here without GPS says location is missing', (
    tester,
  ) async {
    const channel = MethodChannel('heatwatch/location');
    final messenger = tester.binding.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(
      channel,
      (_) async => {'status': 'services_declined'},
    );
    addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
    final run = await runOnDashboard(tester, [
      command(
        'rain_route',
        destination: 'chợ Bến Thành',
        reply: 'Đang tìm đường.',
      ),
    ]);
    expect(run.routeRequests, isEmpty);
    // Không dừng hẳn: hỏi người dùng đang ở đâu (thử luồng 07/12).
    final said = run.voice.log.join(' | ');
    expect(said, contains('Mình chưa lấy được vị trí'));
    expect(said, contains('Bạn đang ở đâu'));
  });

  testWidgets('locate_me opens the map', (tester) async {
    await runOnDashboard(tester, [
      command('locate_me', reply: 'Đang định vị.'),
    ]);
    expect(selectedTab(tester), 1);
  });

  testWidgets(
    'full voice conversation ends in turn-by-turn navigation to arrival',
    (tester) async {
      final run = await startNavigationByVoice(tester);
      // Chỉ chào một lần: khung mở lại để hỏi tiếp thì không chào nữa.
      expect(
        run.voice.spoken.where((s) => s.startsWith('Chào buổi')),
        hasLength(1),
      );
      // Lượt 2 mang câu hỏi trước và lịch sử; lượt 3 mang tuyến đã tìm.
      expect(run.asked.map((a) => a['text']), [
        'tìm đường',
        'chợ Bến Thành',
        'có',
      ]);
      expect(run.asked[1]['context']['awaiting'], 'destination');
      expect(run.asked[1]['context']['history'], [
        {'role': 'assistant', 'text': greets},
        {'role': 'user', 'text': 'tìm đường'},
        {'role': 'assistant', 'text': 'Bạn muốn đi đến đâu?'},
      ]);
      final third = run.asked[2]['context'] as Map;
      expect(third['awaiting'], 'confirm_nav');
      expect(third['route']['destination'], 'chợ Bến Thành');
      expect(third['route']['distance_km'], 1.2);
      // Điểm đi là vị trí GPS của người dùng.
      final route = run.routeRequests.single;
      expect(
        route.queryParameters['start'],
        '${at(0, 0).latitude},${at(0, 0).longitude}',
      );
      expect(
        find.byKey(const ValueKey('active-navigation-overlay')),
        findsOneWidget,
      );
      expect(find.byKey(const ValueKey('navigation-banner')), findsOneWidget);
      // Trang đã cuộn tới khung tìm đường; bắt đầu dẫn đường thì cuộn lên thanh.
      final banner = tester.getRect(
        find.byKey(const ValueKey('navigation-banner')),
      );
      expect(banner.top, greaterThanOrEqualTo(0));
      expect(banner.bottom, lessThan(844 - 80));
      expect(headline(tester), 'Đang chờ tín hiệu GPS…');

      await drive(run, tester, at(0, 0));
      expect(headline(tester), 'Rẽ phải vào Hàm Nghi');
      expect(find.text('600 m'), findsOneWidget);
      expect(
        run.voice.spoken.last,
        contains('Bắt đầu dẫn đường đến chợ Bến Thành'),
      );
      expect(run.voice.spoken.last, contains('Xuất phát theo Lê Lợi'));

      await drive(run, tester, at(350, 0));
      expect(
        run.voice.spoken.last,
        'Khoảng 250 mét nữa, rẽ phải vào Hàm Nghi.',
      );
      await drive(run, tester, at(560, 0));
      expect(run.voice.spoken.last, 'Rẽ phải vào Hàm Nghi.');
      await drive(run, tester, at(600, 320));
      expect(headline(tester), 'Đến nơi');
      expect(run.voice.spoken.last, 'Còn 280 mét nữa là đến nơi.');

      await drive(run, tester, at(600, 595));
      expect(run.voice.spoken.last, 'Bạn đã đến chợ Bến Thành.');
      expect(find.byKey(const ValueKey('navigation-banner')), findsNothing);
      expect(
        find.descendant(
          of: find.byType(SnackBar),
          matching: find.text('Bạn đã đến chợ Bến Thành.'),
        ),
        findsOneWidget,
      );
    },
  );

  testWidgets('going off the route finds a new route from where you are', (
    tester,
  ) async {
    // Tuyến tìm lại dời sang đông 150 m, đi qua chỗ người dùng đang đứng.
    final run = await startNavigationByVoice(
      tester,
      plans: [navPlan(), navPlan(east: 150)],
    );
    await drive(run, tester, at(0, 0));
    await drive(run, tester, at(100, 0));
    // Một lần GPS nhảy xa: chưa tìm lại đường.
    await drive(run, tester, at(110, 150));
    expect(run.routeRequests, hasLength(1));
    expect(headline(tester), 'Rẽ phải vào Hàm Nghi');
    // Lần thứ hai vẫn xa tuyến: đi sai thật.
    await drive(run, tester, at(120, 150));
    expect(run.routeRequests, hasLength(2));
    final start = run.routeRequests.last.queryParameters['start']!.split(',');
    expect(double.parse(start[0]), closeTo(at(120, 150).latitude, 1e-9));
    expect(double.parse(start[1]), closeTo(at(120, 150).longitude, 1e-9));
    expect(
      run.voice.spoken,
      contains('Bạn đã đi lệch khỏi tuyến. Mình đang tìm đường mới.'),
    );
    expect(run.voice.spoken.last, startsWith('Đã có đường mới. Còn'));
    // Tiếp tục trên tuyến mới, không bị coi là lệch nữa.
    await drive(run, tester, at(200, 150));
    expect(headline(tester), 'Rẽ phải vào Hàm Nghi');
    expect(run.routeRequests, hasLength(2));
  });

  testWidgets('weak GPS does not reroute', (tester) async {
    final run = await startNavigationByVoice(tester);
    await drive(run, tester, at(0, 0));
    for (var i = 0; i < 3; i++) {
      run.gps.add(UserPosition(at(100, 800), 250));
      await tester.pumpAndSettle();
    }
    expect(run.routeRequests, hasLength(1));
    expect(headline(tester), 'GPS yếu, đang giữ vị trí cũ');
    expect(run.voice.spoken.where((s) => s.contains('GPS yếu')), hasLength(1));
  });

  testWidgets('going the wrong way is said on the banner and out loud', (
    tester,
  ) async {
    final run = await startNavigationByVoice(tester);
    await drive(run, tester, at(0, 0));
    await drive(run, tester, at(400, 0));
    await drive(run, tester, at(300, 0));
    await drive(run, tester, at(280, 0));
    expect(headline(tester), 'Bạn đang đi ngược hướng, quay đầu khi an toàn');
    expect(run.voice.spoken.last, contains('ngược hướng'));
  });

  testWidgets('asking during navigation sends live trip numbers', (
    tester,
  ) async {
    final run = await startNavigationByVoice(
      tester,
      more: ['còn bao xa'],
      moreReplies: [
        command('answer', reply: 'Còn 1,1 km, khoảng 6 phút nữa là đến.'),
      ],
    );
    await drive(run, tester, at(100, 0));
    await speakUp(run, tester);
    final nav = run.asked.last['context']['nav'] as Map;
    expect(run.asked.last['text'], 'còn bao xa');
    expect(nav['active'], isTrue);
    expect(nav['destination'], 'chợ Bến Thành');
    expect(nav['remaining_km'], closeTo(1.1, .01));
    expect(nav['next'], 'Rẽ phải vào Hàm Nghi');
    expect(nav['next_m'], closeTo(500, 5));
    expect(nav['off_route'], isFalse);
    expect(
      inLiveCaption('Còn 1,1 km, khoảng 6 phút nữa là đến.'),
      findsOneWidget,
    );
    // Trò chuyện ở khung nhỏ vẫn đọc câu dẫn đường (đang lái xe).
    final before = run.voice.spoken.length;
    await drive(run, tester, at(350, 0));
    expect(run.voice.spoken.length, greaterThan(before));
    expect(find.byKey(const ValueKey('navigation-banner')), findsOneWidget);
  });

  testWidgets('stop navigation by voice and by the stop button', (
    tester,
  ) async {
    final run = await startNavigationByVoice(
      tester,
      more: ['dừng dẫn đường'],
      moreReplies: [command('nav_stop', reply: 'Đã dừng dẫn đường.')],
    );
    await drive(run, tester, at(0, 0));
    await speakUp(run, tester);
    expect(find.byKey(const ValueKey('navigation-banner')), findsNothing);
    // GPS mới không còn làm gì.
    final spoken = run.voice.spoken.length;
    await drive(run, tester, at(560, 0));
    expect(run.voice.spoken.length, spoken);

    // Bắt đầu lại bằng nút, rồi dừng bằng nút.
    await tester.ensureVisible(find.byKey(const ValueKey('start-navigation')));
    await tester.tap(find.byKey(const ValueKey('start-navigation')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('navigation-banner')), findsOneWidget);
    await tester.ensureVisible(find.byKey(const ValueKey('nav-stop')));
    await tester.tap(find.byKey(const ValueKey('nav-stop')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('navigation-banner')), findsNothing);
  });

  testWidgets('"another route" while navigating picks a different road', (
    tester,
  ) async {
    final run = await startNavigationByVoice(
      tester,
      plans: [navPlan(), navPlan(twoRoutes: true)],
      more: ['đường này ngập rồi, tìm đường khác'],
      moreReplies: [command('reroute', reply: 'Mình tìm đường khác nhé.')],
    );
    await drive(run, tester, at(100, 0));
    await speakUp(run, tester);
    expect(run.routeRequests, hasLength(2));
    // Tuyến route-2 (cách 500 m) được chọn vì ít trùng tuyến cũ nhất.
    expect(run.voice.spoken.last, startsWith('Đã có đường mới.'));
    await drive(run, tester, at(100, 500));
    expect(headline(tester), 'Rẽ phải vào Hàm Nghi');
    expect(run.routeRequests, hasLength(2));
  });

  testWidgets('"another route" before navigating switches the route', (
    tester,
  ) async {
    mockLocation(tester, at(0, 0));
    final run = await runOnDashboard(
      tester,
      [
        command(
          'rain_route',
          destination: 'chợ Bến Thành',
          reply: 'Đang tìm đường.',
        ),
        command('reroute', reply: 'Mình tìm đường khác nhé.'),
      ],
      say: ['tìm đường đến chợ Bến Thành', 'tìm đường khác'],
      plans: [navPlan(twoRoutes: true)],
    );
    expect(run.routeRequests, hasLength(1));
    expect(
      run.voice.spoken.last,
      'Đã chọn tuyến khác: 1,2 km, khoảng 6 phút. '
      'Bạn muốn bắt đầu dẫn đường không?',
    );
    expect(run.asked.last['context']['route'], isNotNull);
  });

  testWidgets('"another route" with only one road keeps it', (tester) async {
    mockLocation(tester, at(0, 0));
    final run = await runOnDashboard(
      tester,
      [
        command(
          'rain_route',
          destination: 'chợ Bến Thành',
          reply: 'Đang tìm đường.',
        ),
        command('reroute', reply: 'Mình tìm đường khác nhé.'),
      ],
      say: ['tìm đường đến chợ Bến Thành', 'tìm đường khác'],
      plans: [navPlan()],
    );
    await closeSheet(tester);
    expect(
      run.voice.spoken.last,
      'Không có tuyến khác khác biệt rõ, mình giữ tuyến hiện tại.',
    );
  });

  testWidgets('saying "no" to navigation keeps the route without starting', (
    tester,
  ) async {
    mockLocation(tester, at(0, 0));
    final run = await runOnDashboard(
      tester,
      [
        command(
          'rain_route',
          destination: 'chợ Bến Thành',
          reply: 'Đang tìm đường.',
        ),
        command(
          'answer',
          reply: 'Được, khi nào muốn đi bạn nói "bắt đầu dẫn đường" nhé.',
        ),
      ],
      say: ['tìm đường đến chợ Bến Thành', 'không'],
      plans: [navPlan()],
    );
    expect(run.asked.last['context']['awaiting'], 'confirm_nav');
    expect(find.byKey(const ValueKey('navigation-banner')), findsNothing);
    expect(find.text('Tuyến phù hợp nhất'), findsOneWidget);
    // Vẫn trò chuyện ở khung nhỏ.
    expect(liveBar(), findsOneWidget);
  });

  testWidgets('navigation banner fits a 320px phone with long street names', (
    tester,
  ) async {
    final long = navPlan();
    final route = (long['routes'] as List).first as Map<String, Object?>;
    route['steps'] = [
      {'type': 1, 'begin_index': 0, 'text': 'Xuất phát theo Lê Lợi'},
      {
        'type': 26,
        'begin_index': 6,
        'text':
            'Vào vòng xoay, ra ở lối thứ 3 vào Đại lộ Võ Văn Kiệt hướng về cầu Thủ Thiêm và Quận 2',
      },
      {'type': 4, 'begin_index': 12, 'text': 'Đến nơi'},
    ];
    final run = await startNavigationByVoice(tester, plans: [long], width: 320);
    await drive(run, tester, at(100, 0));
    expect(headline(tester), startsWith('Vào vòng xoay'));
    expect(tester.takeException(), isNull);
    run.gps.add(UserPosition(at(100, 300), 5));
    await tester.pumpAndSettle();
    run.gps.add(UserPosition(at(110, 300), 5));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });

  testWidgets('navigation keeps going in the background with a notification', (
    tester,
  ) async {
    final bg = mockBackgroundNav(tester);
    final run = await startNavigationByVoice(
      tester,
      liveGps: true,
      plans: [navPlan(), navPlan(east: 150)],
    );
    expect(bg.methods.first, 'startNavigation');
    expect(
      (bg.calls.first.arguments as Map)['title'],
      'Đang dẫn đường đến chợ Bến Thành',
    );
    expect(bg.listens, 1);

    bg.fix(at(0, 0));
    await tester.pumpAndSettle();
    expect(headline(tester), 'Rẽ phải vào Hàm Nghi');
    expect(bg.lastNotice['title'], 'Đang dẫn đường đến chợ Bến Thành');
    expect(bg.lastNotice['text'], contains('Rẽ phải vào Hàm Nghi'));
    expect(bg.lastNotice['text'], contains('Còn'));
    // Cùng một nội dung thì không gửi lại thông báo.
    final notices = bg.methods.where((m) => m == 'updateNavigation').length;
    bg.fix(at(0, 0));
    await tester.pumpAndSettle();
    expect(bg.methods.where((m) => m == 'updateNavigation').length, notices);

    // Tắt màn hình / chuyển app: GPS vẫn tới, app vẫn đọc chỗ rẽ.
    for (final state in [
      AppLifecycleState.inactive,
      AppLifecycleState.hidden,
      AppLifecycleState.paused,
    ]) {
      tester.binding.handleAppLifecycleStateChanged(state);
    }
    bg.fix(at(100, 0));
    await tester.pump(const Duration(milliseconds: 100));
    bg.fix(at(560, 0));
    await tester.pump(const Duration(milliseconds: 100));
    expect(run.voice.spoken.last, contains('Hàm Nghi'));
    expect(bg.lastNotice['text'], startsWith('40 m · Rẽ phải vào Hàm Nghi'));

    // Đi lệch hai lần khi đang ở nền: tìm đường mới, không bật lại dịch vụ.
    bg.fix(at(450, 200));
    await tester.pump(const Duration(milliseconds: 100));
    bg.fix(at(440, 200));
    await tester.pump(const Duration(seconds: 1));
    expect(run.routeRequests, hasLength(2));
    expect(run.voice.spoken.last, startsWith('Đã có đường mới. Còn'));
    expect(bg.methods.where((m) => m == 'startNavigation'), hasLength(1));
    expect(bg.listens, 1);
    expect(bg.cancels, 0);

    for (final state in [
      AppLifecycleState.hidden,
      AppLifecycleState.inactive,
      AppLifecycleState.resumed,
    ]) {
      tester.binding.handleAppLifecycleStateChanged(state);
    }
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('navigation-banner')), findsOneWidget);
    await stopByButton(tester);
    expect(bg.methods, contains('stopNavigation'));
    expect(bg.cancels, 1);
  });

  testWidgets('arriving stops the background navigation', (tester) async {
    final bg = mockBackgroundNav(tester);
    await startNavigationByVoice(tester, liveGps: true);
    bg.fix(at(0, 0));
    await tester.pumpAndSettle();
    bg.fix(at(600, 590));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('navigation-banner')), findsNothing);
    expect(bg.methods, contains('stopNavigation'));
    expect(bg.cancels, 1);
  });

  testWidgets('phone without background navigation asks GPS every 3 seconds', (
    tester,
  ) async {
    final bg = mockBackgroundNav(tester, supported: false);
    await startNavigationByVoice(tester, liveGps: true);
    var here = at(0, 0);
    final asked = countLocate(tester, () => here);
    await tester.pump(const Duration(seconds: 3));
    await tester.pump(const Duration(seconds: 3));
    expect(asked.length, greaterThanOrEqualTo(2));
    expect(bg.listens, 0);
    here = at(560, 0);
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();
    expect(headline(tester), 'Rẽ phải vào Hàm Nghi');
    // Không có dịch vụ nền thì không gửi thông báo.
    expect(bg.methods, isNot(contains('updateNavigation')));
    await stopByButton(tester);
    final after = asked.length;
    await tester.pump(const Duration(seconds: 9));
    expect(asked.length, after);
  });

  testWidgets('background GPS error falls back to asking every 3 seconds', (
    tester,
  ) async {
    final bg = mockBackgroundNav(tester);
    await startNavigationByVoice(tester, liveGps: true);
    final asked = countLocate(tester, () => at(100, 0));
    bg.sink!.error(code: 'permission_denied');
    await tester.pump();
    expect(bg.methods, contains('stopNavigation'));
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();
    expect(asked, isNotEmpty);
    expect(headline(tester), 'Rẽ phải vào Hàm Nghi');
    await stopByButton(tester);
    // Lượt hỏi GPS đang chờ thì kết thúc, không hỏi thêm.
    final after = asked.length;
    await tester.pump(const Duration(seconds: 3));
    expect(asked.length, after);
  });

  group('assistant talks first', () {
    String status(WidgetTester tester) =>
        tester.widget<Text>(find.byKey(const ValueKey('voice-status'))).data!;
    Finder inChat(String text) => find.descendant(
      of: find.byKey(const ValueKey('voice-chat')),
      matching: find.text(text),
    );

    test('greeting follows the time of day', () {
      const vi = AppStrings(AppLanguage.vi);
      const en = AppStrings(AppLanguage.en);
      String g(AppStrings s, int hour) =>
          s.assistantGreeting(DateTime(2026, 12, 7, hour, 30));
      expect(g(vi, 6), startsWith('Chào buổi sáng!'));
      expect(g(vi, 11), startsWith('Chào buổi trưa!'));
      expect(g(vi, 12), startsWith('Chào buổi trưa!'));
      expect(g(vi, 13), startsWith('Chào buổi chiều!'));
      expect(g(vi, 17), startsWith('Chào buổi chiều!'));
      expect(g(vi, 18), startsWith('Chào buổi tối!'));
      expect(g(vi, 23), startsWith('Chào buổi tối!'));
      expect(g(vi, 2), startsWith('Chào buổi tối!'));
      // Câu chào do app tự sinh theo giờ, không gọi máy chủ.
      expect(
        g(vi, 20),
        'Chào buổi tối! Mình là trợ lý AI HeatWatch. '
        'Hôm nay bạn cần mình giúp gì nào?',
      );
      expect(
        g(en, 9),
        'Good morning! I am the HeatWatch AI assistant. '
        'What can I do for you today?',
      );
      expect(g(en, 9), startsWith('Good morning!'));
      expect(g(en, 14), startsWith('Good afternoon!'));
      expect(g(en, 20), startsWith('Good evening!'));
      expect(
        vi.assistantGreetingNav(''),
        'Mình đang dẫn đường cho bạn. Bạn cần gì nào?',
      );
    });

    testWidgets(
      'tapping the button greets out loud and in text, then listens',
      (tester) async {
        final run = await runOnDashboard(
          tester,
          [command('answer', reply: 'Nóng nhất là trạm ESP32_01.')],
          say: ['trạm nào nóng nhất'],
        );
        expect(run.voice.log[0], startsWith('nói: Chào buổi'));
        expect(run.voice.log[1], 'nghe');
        expect(
          find.descendant(
            of: find.byKey(const ValueKey('voice-chat')),
            matching: find.textContaining('Mình là trợ lý AI HeatWatch'),
          ),
          findsOneWidget,
        );
        // Nói xong câu hỏi: câu trả lời vừa hiện chữ vừa được đọc.
        expect(run.asked.single['text'], 'trạm nào nóng nhất');
        expect(inChat('trạm nào nóng nhất'), findsOneWidget);
        expect(inChat('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
        expect(run.voice.spoken.last, 'Nóng nhất là trạm ESP32_01.');
        // Trả lời xong thì nghe tiếp (im lặng 12 giây thì tự tắt).
        expect(status(tester), 'Đang nghe…');
      },
    );

    testWidgets('without a microphone it still greets and typing works', (
      tester,
    ) async {
      final run = await runOnDashboard(tester, [
        command('answer', reply: 'Nóng nhất là trạm ESP32_01.'),
      ], micWorks: false);
      expect(run.voice.spoken, [greets]);
      expect(find.textContaining('chưa nhận được giọng nói'), findsOneWidget);
      final mic = tester.widget<FilledButton>(
        find.byKey(const ValueKey('voice-mic')),
      );
      // Mic vẫn bấm được để thử lại khi người dùng vừa cho phép micro.
      expect(mic.onPressed, isNotNull);
      await tester.enterText(
        find.byKey(const ValueKey('voice-typed')),
        'trạm nào nóng nhất',
      );
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();
      expect(run.asked.single['text'], 'trạm nào nóng nhất');
      expect(inChat('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
      expect(run.voice.spoken.last, 'Nóng nhất là trạm ESP32_01.');
    });

    testWidgets('tapping the mic during the greeting interrupts and listens', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('answer', reply: 'Nóng nhất là trạm ESP32_01.')],
        say: ['trạm nào nóng nhất'],
        holdSpeech: true,
      );
      expect(status(tester), 'Đang nói… bấm mic để ngắt lời');
      expect(run.voice.log, [startsWith('nói: Chào buổi')]);
      await tester.tap(find.byKey(const ValueKey('voice-mic')));
      await tester.pumpAndSettle();
      expect(run.voice.log.sublist(1, 4), [
        'ngắt lời',
        'nghe',
        'nói: Nóng nhất là trạm ESP32_01.',
      ]);
      expect(inChat('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
      // Đang đọc câu trả lời; đọc xong thì nghe tiếp.
      expect(status(tester), 'Đang nói… bấm mic để ngắt lời');
      run.voice.finishSpeaking();
      await tester.pumpAndSettle();
      expect(status(tester), 'Đang nghe…');
      expect(run.voice.listens, 2);
    });

    testWidgets('the keyboard button during the greeting stops it to type', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('answer', reply: 'Có 1 trạm đang gửi số đo.')],
        say: ['không được dùng'],
        holdSpeech: true,
      );
      await tester.tap(find.byKey(const ValueKey('voice-keyboard')));
      await tester.pumpAndSettle();
      expect(run.voice.log, [startsWith('nói: Chào buổi'), 'ngắt lời']);
      expect(status(tester), 'Bấm mic để nói');
      await tester.enterText(
        find.byKey(const ValueKey('voice-typed')),
        'có bao nhiêu trạm',
      );
      await tester.tap(find.byTooltip('Gửi'));
      await tester.pumpAndSettle();
      expect(run.asked.single['text'], 'có bao nhiêu trạm');
      expect(inChat('Có 1 trạm đang gửi số đo.'), findsOneWidget);
      expect(run.voice.spoken.last, 'Có 1 trạm đang gửi số đo.');
      // Gõ chữ thì không tự bật micro.
      expect(run.voice.listens, 0);
      run.voice.finishSpeaking();
      await tester.pumpAndSettle();
    });

    testWidgets('reopening in the middle of a chat asks briefly', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('answer', reply: 'Nóng nhất là trạm ESP32_01.')],
        say: ['trạm nào nóng nhất'],
      );
      await closeSheet(tester);
      await tapMicButton(tester);
      expect(
        run.voice.spoken.last,
        'Mình đây. Bạn cần mình giúp gì thêm không?',
      );
      expect(
        run.voice.spoken.where((s) => s.startsWith('Chào buổi')),
        hasLength(1),
      );
      expect(inChat('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
      expect(
        inChat('Mình đây. Bạn cần mình giúp gì thêm không?'),
        findsOneWidget,
      );
      expect(run.voice.log.last, 'nghe');
    });

    testWidgets('reopening while a question waits repeats that question', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [
          command(
            'answer',
            reply: 'Bạn muốn đi đến đâu?',
            awaiting: 'destination',
          ),
          command('answer', reply: 'Mình hiểu rồi.'),
        ],
        // Lần nghe thứ hai im lặng; người dùng đóng khung rồi mở lại.
        say: ['tìm đường', '', 'chợ Bến Thành'],
      );
      // Im lặng sau câu đầu: vẫn nghe tiếp (chưa đủ 12 giây thì chưa tắt).
      expect(find.textContaining('Chưa nghe rõ'), findsNothing);
      expect(find.text('Đang nghe…'), findsOneWidget);
      await closeSheet(tester);
      await tapMicButton(tester);
      expect(run.voice.spoken.last, 'Mình hiểu rồi.');
      expect(
        run.voice.spoken.where((s) => s == 'Bạn muốn đi đến đâu?'),
        hasLength(2),
      );
      // Câu hỏi đọc lại nhưng không lặp trong khung chữ.
      expect(inChat('Bạn muốn đi đến đâu?'), findsOneWidget);
      expect(run.asked[1]['text'], 'chợ Bến Thành');
      expect(run.asked[1]['context']['awaiting'], 'destination');
    });

    testWidgets('during navigation the greeting says where you are going', (
      tester,
    ) async {
      final run = await startNavigationByVoice(tester);
      await drive(run, tester, at(0, 0));
      await tapMicButton(tester);
      expect(
        run.voice.spoken.last,
        'Mình đang dẫn đường cho bạn đến chợ Bến Thành. Bạn cần gì nào?',
      );
      expect(find.byKey(const ValueKey('navigation-banner')), findsOneWidget);
    });

    testWidgets('action replies are read out and shown as text', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('open_tab', tab: 'map', reply: 'Mở bản đồ.')],
        say: ['mở bản đồ'],
      );
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(selectedTab(tester), 1);
      expect(run.voice.spoken.last, 'Mở bản đồ.');
      expect(inLiveCaption('Mở bản đồ.'), findsOneWidget);
      await tester.pump(const Duration(seconds: 5));
      await tapMicButton(tester);
      expect(inChat('Mở bản đồ.'), findsOneWidget);
    });
  });

  group('close button', () {
    Finder closeButton() => find.byKey(const ValueKey('assistant-close'));
    Finder inChat(String text) => find.descendant(
      of: find.byKey(const ValueKey('voice-chat')),
      matching: find.text(text),
    );

    testWidgets('there is a close button', (tester) async {
      await runOnDashboard(tester, [
        command('answer', reply: 'Nóng nhất là trạm ESP32_01.'),
      ]);
      expect(closeButton(), findsOneWidget);
      expect(find.byTooltip('Tắt trợ lý'), findsOneWidget);
    });

    testWidgets('closing during the greeting stops talking and never listens', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('answer', reply: 'không được gọi')],
        say: ['không được nghe'],
        holdSpeech: true,
      );
      expect(run.voice.log, [startsWith('nói: Chào buổi')]);
      await tester.tap(closeButton());
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(run.voice.log, [startsWith('nói: Chào buổi'), 'ngắt lời']);
      expect(run.voice.listens, 0);
      expect(run.asked, isEmpty);
      // Đóng xong vẫn ở màn hình chính, không thông báo gì thêm.
      expect(find.byType(SnackBar), findsNothing);
      expect(selectedTab(tester), 0);
    });

    testWidgets('closing after a chat keeps the history for next time', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('answer', reply: 'Nóng nhất là trạm ESP32_01.')],
        say: ['trạm nào nóng nhất'],
      );
      expect(inChat('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
      final listens = run.voice.listens;
      await tester.tap(closeButton());
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(run.voice.listens, listens);
      // Mở lại: trợ lý chào ngắn, câu cũ vẫn còn.
      await tapMicButton(tester);
      expect(inChat('trạm nào nóng nhất'), findsOneWidget);
      expect(inChat('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
      expect(
        run.voice.spoken.last,
        'Mình đây. Bạn cần mình giúp gì thêm không?',
      );
    });

    testWidgets('swiping the sheet away also stops talking', (tester) async {
      final run = await runOnDashboard(
        tester,
        [command('answer', reply: 'không được gọi')],
        say: ['không được nghe'],
        holdSpeech: true,
      );
      await closeSheet(tester);
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(run.voice.log, [startsWith('nói: Chào buổi'), 'ngắt lời']);
      expect(run.voice.listens, 0);
      expect(run.asked, isEmpty);
    });

    testWidgets('closing while the assistant thinks drops the late answer', (
      tester,
    ) async {
      final voice = FakeVoice(words: 'mở bản đồ');
      final answer = Completer<AssistantCommand>();
      AssistantCommand? result;
      var closed = false;
      await tester.pumpWidget(
        MaterialApp(
          home: Builder(
            builder: (context) => Scaffold(
              body: TextButton(
                onPressed: () async {
                  result = await showVoiceAssistant(
                    context,
                    ask: (_) => answer.future,
                    voice: voice,
                  );
                  closed = true;
                },
                child: const Text('open'),
              ),
            ),
          ),
        ),
      );
      await tester.tap(find.text('open'));
      // Vòng xoay "đang hiểu" chạy mãi: bước từng khung, không chờ yên.
      for (var i = 0; i < 10; i++) {
        await tester.pump(const Duration(milliseconds: 100));
      }
      expect(find.text('Đang hiểu câu nói…'), findsOneWidget);
      await tester.tap(closeButton());
      await tester.pump();
      // Câu trả lời đến ngay lúc khung đang đóng: không làm lệnh, không đọc,
      // không nghe tiếp, không đóng nhầm màn hình phía dưới.
      answer.complete(
        AssistantCommand.fromJson(
          command('open_tab', tab: 'map', reply: 'Mở bản đồ.'),
        ),
      );
      await tester.pump();
      await tester.pumpAndSettle();
      expect(closed, isTrue);
      expect(result, isNull);
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(find.text('open'), findsOneWidget);
      expect(voice.spoken, isEmpty);
      expect(voice.listens, 1);
    });

    testWidgets('the close button fits on a 320 px screen', (tester) async {
      await runOnDashboard(tester, [
        command('answer', reply: 'Nóng nhất là trạm ESP32_01.'),
      ], width: 320);
      expect(tester.takeException(), isNull);
      await tester.tap(closeButton());
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsNothing);
    });
  });

  group('Xiao Ai style', () {
    Finder pill() => find.byKey(const ValueKey('voice-mic'));
    Finder closeButton() => find.byKey(const ValueKey('assistant-close'));
    String status(WidgetTester tester) =>
        tester.widget<Text>(find.byKey(const ValueKey('voice-status'))).data!;
    String pillLabel(WidgetTester tester) => tester
        .widgetList<Text>(
          find.descendant(of: pill(), matching: find.byType(Text)),
        )
        .single
        .data!;

    /// Đang nghe thì vòng sáng chạy mãi: bước từng khung, không chờ yên.
    Future<void> settle(WidgetTester tester) async {
      for (var i = 0; i < 10; i++) {
        await tester.pump(const Duration(milliseconds: 100));
      }
    }

    Future<List<String>> openListening(
      WidgetTester tester,
      FakeVoice voice, {
      double width = 390,
    }) async {
      fixtures.phoneSize(tester, Size(width, 844));
      final asked = <String>[];
      await tester.pumpWidget(
        MaterialApp(
          home: Builder(
            builder: (context) => Scaffold(
              body: TextButton(
                onPressed: () => showVoiceAssistant(
                  context,
                  voice: voice,
                  ask: (text) async {
                    asked.add(text);
                    return const AssistantCommand(
                      action: AssistantAction.answer,
                      reply: 'Huế đang 31 độ.',
                    );
                  },
                ),
                child: const Text('open'),
              ),
            ),
          ),
        ),
      );
      await tester.tap(find.text('open'));
      await settle(tester);
      return asked;
    }

    testWidgets('the avatar jumps up first, then the greeting is spoken', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('answer', reply: 'không được gọi')],
        tapMic: false,
        holdSpeech: true,
      );
      await tester.tap(find.byKey(const ValueKey('voice-assistant')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 60));
      final orb = find.byKey(const ValueKey('assistant-orb'));
      final low = tester.getCenter(orb).dy;
      // Đang nhảy lên: chưa nói.
      expect(run.voice.spoken, isEmpty);
      expect(
        find.descendant(
          of: find.byKey(const ValueKey('voice-chat')),
          matching: find.textContaining('Mình là trợ lý AI HeatWatch'),
        ),
        findsOneWidget,
      );
      await tester.pumpAndSettle();
      expect(tester.getCenter(orb).dy, lessThan(low));
      expect(run.voice.spoken, [greets]);
      expect(status(tester), 'Đang nói… bấm mic để ngắt lời');
      run.voice.finishSpeaking();
      await tester.pumpAndSettle();
    });

    testWidgets('reopening many times greets once, not a pile of greetings', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('answer', reply: 'Nóng nhất là trạm ESP32_01.')],
        say: ['trạm nào nóng nhất'],
      );
      for (var i = 0; i < 3; i++) {
        await tester.tap(closeButton());
        await tester.pumpAndSettle();
        await tapMicButton(tester);
        run.voice.finishSpeaking();
        await tester.pumpAndSettle();
      }
      final again = const AppStrings(AppLanguage.vi).assistantAgain;
      expect(
        find.descendant(
          of: find.byKey(const ValueKey('voice-chat')),
          matching: find.text(again),
        ),
        findsOneWidget,
      );
      await tester.tap(closeButton());
      await tester.pumpAndSettle();
    });

    testWidgets('a missed tap between the bottom buttons keeps it open', (
      tester,
    ) async {
      await runOnDashboard(tester, [
        command('answer', reply: 'Nóng nhất là trạm ESP32_01.'),
      ]);
      final x = tester.getRect(closeButton());
      final keyboard = tester.getRect(
        find.byKey(const ValueKey('voice-keyboard')),
      );
      // Chỗ trống giữa nút X và nút bàn phím.
      await tester.tapAt(Offset((x.right + keyboard.left) / 2, x.center.dy));
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsOneWidget);
      await tester.tap(closeButton());
      await tester.pumpAndSettle();
    });

    testWidgets('X bottom left, "Hỏi HeatWatch" bottom right, no text box', (
      tester,
    ) async {
      await runOnDashboard(tester, [
        command('answer', reply: 'Nóng nhất là trạm ESP32_01.'),
      ]);
      final x = tester.getCenter(closeButton());
      final ask = tester.getCenter(pill());
      expect(x.dx, lessThan(ask.dx));
      expect((x.dy - ask.dy).abs(), lessThan(2));
      // Như trợ lý của điện thoại: X sát mép trái, nút hỏi sát mép phải.
      expect(tester.getRect(closeButton()).left, lessThan(40));
      expect(tester.getRect(pill()).right, greaterThan(390 - 40));
      // Dưới cùng màn hình, dưới ảnh đại diện.
      expect(
        x.dy,
        greaterThan(
          tester.getCenter(find.byKey(const ValueKey('assistant-orb'))).dy,
        ),
      );
      // Trả lời xong đang nghe tiếp nên nút hỏi là "Xong".
      expect(pillLabel(tester), 'Xong');
      expect(find.byTooltip('Tắt trợ lý'), findsOneWidget);
      // Chỉ cần nói: ô gõ chữ ẩn, có nút bàn phím khi cần.
      expect(find.byKey(const ValueKey('voice-typed')), findsNothing);
      expect(find.byKey(const ValueKey('voice-keyboard')), findsOneWidget);
    });

    testWidgets('while listening the button says "Xong" and sends at once', (
      tester,
    ) async {
      final voice = FakeVoice(words: 'Huế bao nhiêu độ', holdListening: true);
      final asked = await openListening(tester, voice);
      expect(status(tester), 'Đang nghe…');
      expect(pillLabel(tester), 'Xong');
      expect(find.text('“Huế”'), findsOneWidget);
      await tester.tap(pill());
      await settle(tester);
      expect(asked, ['Huế bao nhiêu độ']);
      // Trả lời rồi nghe tiếp câu sau.
      expect(voice.log, ['nghe', 'tắt mic', 'nói: Huế đang 31 độ.', 'nghe']);
      expect(find.text('Huế đang 31 độ.'), findsOneWidget);
      expect(pillLabel(tester), 'Xong');
      // Micro vẫn mở mà không ai nói: 12 giây thì tắt mic, tắt trợ lý.
      await tester.pump(assistantIdleClose);
      await tester.pumpAndSettle();
      expect(voice.log.last, 'tắt mic');
      expect(find.byType(VoiceAssistantSheet), findsNothing);
    });

    testWidgets('X while listening turns everything off and sends nothing', (
      tester,
    ) async {
      final voice = FakeVoice(words: 'Huế bao nhiêu độ', holdListening: true);
      final asked = await openListening(tester, voice);
      await tester.tap(closeButton());
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(asked, isEmpty);
      expect(voice.spoken, isEmpty);
      expect(voice.log, ['nghe', 'tắt mic']);
    });

    testWidgets('before any word a hint explains "Xong" and X', (tester) async {
      final voice = FakeVoice(words: '', holdListening: true);
      await openListening(tester, voice);
      expect(
        find.text('Nói xong bấm "Xong" để gửi ngay, bấm X để tắt trợ lý.'),
        findsOneWidget,
      );
      await tester.tap(closeButton());
      await tester.pumpAndSettle();
    });

    testWidgets('tapping the empty space closes the assistant', (tester) async {
      final run = await runOnDashboard(tester, [
        command('answer', reply: 'không được gọi'),
      ], holdSpeech: true);
      await tester.tapAt(const Offset(195, 120));
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(run.voice.log, [startsWith('nói: Chào buổi'), 'ngắt lời']);
      expect(run.voice.listens, 0);
    });

    testWidgets('a blocked microphone says so and opens the text box', (
      tester,
    ) async {
      final voice = FakeVoice(error: 'not-allowed');
      await openListening(tester, voice);
      await tester.pumpAndSettle();
      expect(
        find.text(
          'Micro đang bị chặn. Cho phép app hoặc trang web dùng micro rồi bấm mic lại, hoặc gõ lệnh.',
        ),
        findsOneWidget,
      );
      expect(status(tester), 'Bấm mic để nói');
    });

    testWidgets('no microphone: the text box opens by itself', (tester) async {
      final voice = FakeVoice(available: false);
      final asked = await openListening(tester, voice);
      await tester.pumpAndSettle();
      expect(find.textContaining('chưa nhận được giọng nói'), findsOneWidget);
      expect(find.byKey(const ValueKey('voice-typed')), findsOneWidget);
      await tester.enterText(
        find.byKey(const ValueKey('voice-typed')),
        'Huế bao nhiêu độ',
      );
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pumpAndSettle();
      expect(asked, ['Huế bao nhiêu độ']);
    });

    testWidgets(
      'tapping "Hỏi HeatWatch" again retries after allowing the mic',
      (tester) async {
        final voice = FakeVoice(
          script: ['', 'Huế bao nhiêu độ'],
          available: false,
        );
        final asked = await openListening(tester, voice);
        await tester.pumpAndSettle();
        expect(find.textContaining('chưa nhận được giọng nói'), findsOneWidget);
        voice.available = true;
        await tester.tap(pill());
        await tester.pumpAndSettle();
        expect(voice.listens, 2);
        expect(asked, ['Huế bao nhiêu độ']);
        expect(find.text('Huế đang 31 độ.'), findsOneWidget);
      },
    );

    testWidgets('the keyboard button stays put when the pill says "Xong"', (
      tester,
    ) async {
      final voice = FakeVoice(words: 'Huế', holdListening: true);
      await openListening(tester, voice);
      expect(pillLabel(tester), 'Xong');
      // Viên thuốc rộng cố định: đổi chữ không xô nút bàn phím đi chỗ khác.
      expect(tester.getSize(pill()).width, 200);
      await tester.tap(closeButton());
      await tester.pumpAndSettle();
    });

    testWidgets('the bottom row fits on a 320 px screen', (tester) async {
      final voice = FakeVoice(words: 'Huế', holdListening: true);
      await openListening(tester, voice, width: 320);
      expect(tester.takeException(), isNull);
      expect(closeButton(), findsOneWidget);
      expect(pill(), findsOneWidget);
      await tester.tap(closeButton());
      await tester.pumpAndSettle();
    });
  });

  group('wake word "Xin chào trợ lý AI"', () {
    Finder inChat(String text) => find.descendant(
      of: find.byKey(const ValueKey('voice-chat')),
      matching: find.text(text),
    );

    /// Mở app có bật câu gọi; micro giả lần lượt "nghe" các câu [say].
    Future<DashboardRun> openApp(
      WidgetTester tester,
      List<String> say, [
      List<Map<String, Object?>> replies = const [],
    ]) async {
      final run = await runOnDashboard(
        tester,
        replies,
        say: say,
        tapMic: false,
        wakeWord: true,
      );
      await tester.pumpAndSettle();
      return run;
    }

    testWidgets('saying it opens the assistant, which talks and listens', (
      tester,
    ) async {
      final run = await openApp(
        tester,
        ['xin chào trợ lý AI', 'trạm nào nóng nhất'],
        [command('answer', reply: 'Nóng nhất là trạm ESP32_01.')],
      );
      expect(find.byType(VoiceAssistantSheet), findsOneWidget);
      expect(run.voice.spoken.first, 'Xin chào bạn!');
      expect(inChat('Xin chào bạn!'), findsOneWidget);
      // Không cần bấm hay gõ: trợ lý tự nghe câu tiếp theo và trả lời.
      expect(run.asked.single['text'], 'trạm nào nóng nhất');
      expect(inChat('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
      expect(run.voice.spoken.last, 'Nóng nhất là trạm ESP32_01.');
    });

    testWidgets(
      '"hey trợ lý AI" opens it; 12 s silent after a question closes it and '
      'the call works again',
      (tester) async {
        final run = await openApp(
          tester,
          [
            'hey trợ lý AI',
            'trạm nào nóng nhất',
            FakeVoice.hold,
            'Hey trợ lý A.I.',
          ],
          [command('answer', reply: 'Nóng nhất là trạm ESP32_01.')],
        );
        expect(find.byType(VoiceAssistantSheet), findsOneWidget);
        expect(run.voice.spoken.first, 'Xin chào bạn!');
        expect(run.asked.single['text'], 'trạm nào nóng nhất');
        expect(inChat('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
        // Người dùng không nói gì nữa: 12 giây thì trợ lý tự tắt.
        await tester.pump(const Duration(seconds: 11));
        expect(find.byType(VoiceAssistantSheet), findsOneWidget);
        await tester.pump(const Duration(seconds: 1));
        await tester.pumpAndSettle();
        expect(find.byType(VoiceAssistantSheet), findsNothing);
        // Câu gọi nghe lại: gọi lần nữa là trợ lý bật lên lại.
        run.voice.speakUp();
        await tester.pump(const Duration(seconds: 2));
        await tester.pumpAndSettle();
        expect(find.byType(VoiceAssistantSheet), findsOneWidget);
        expect(run.voice.spoken.last, 'Xin chào bạn!');
        await tester.tap(find.byKey(const ValueKey('assistant-close')));
        await tester.pumpAndSettle();
      },
    );

    testWidgets('only the call and then 12 s of silence closes it', (
      tester,
    ) async {
      final run = await openApp(tester, ['xin chào trợ lý AI']);
      expect(find.byType(VoiceAssistantSheet), findsOneWidget);
      expect(run.voice.spoken, ['Xin chào bạn!']);
      // Câu gọi là câu đầu tiên: im lặng 12 giây sau lời chào thì tự tắt,
      // không đứng chờ mãi.
      await tester.pump(const Duration(seconds: 11));
      expect(find.byType(VoiceAssistantSheet), findsOneWidget);
      expect(find.textContaining('Chưa nghe rõ'), findsNothing);
      await tester.pump(const Duration(seconds: 1));
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(run.asked, isEmpty);
    });

    testWidgets('a question in the same breath is answered right away', (
      tester,
    ) async {
      final run = await openApp(
        tester,
        ['Xin chào trợ lý AI mở bản đồ'],
        [command('open_tab', tab: 'map', reply: 'Mở bản đồ trạm đo.')],
      );
      expect(run.asked.single['text'], 'mở bản đồ');
      expect(selectedTab(tester), 1);
      expect(run.voice.spoken, ['Mở bản đồ trạm đo.']);
      expect(find.byType(VoiceAssistantSheet), findsNothing);
    });

    testWidgets('other talk around the phone is ignored', (tester) async {
      final run = await openApp(tester, [
        'hôm nay trời nóng quá',
        'mở bản đồ',
        'chào bạn',
      ]);
      await tester.pump(const Duration(seconds: 2));
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(run.asked, isEmpty);
      expect(run.voice.spoken, isEmpty);
      expect(run.voice.listens, greaterThanOrEqualTo(3));
    });

    testWidgets('after closing, saying it again opens it again', (
      tester,
    ) async {
      final run = await openApp(tester, ['chào trợ lý AI', '']);
      expect(find.byType(VoiceAssistantSheet), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('assistant-close')));
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      // Lượt nghe tiếp theo (micro giả hết câu thì im lặng): không mở.
      await tester.pump(const Duration(seconds: 1));
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(run.voice.listens, greaterThan(2));
    });

    testWidgets('it is not heard while the app is in the background', (
      tester,
    ) async {
      final run = await openApp(tester, ['', '', '', '']);
      final before = run.voice.listens;
      for (final state in [
        AppLifecycleState.inactive,
        AppLifecycleState.hidden,
        AppLifecycleState.paused,
      ]) {
        tester.binding.handleAppLifecycleStateChanged(state);
      }
      await tester.pump(const Duration(seconds: 5));
      expect(run.voice.listens, lessThanOrEqualTo(before + 1));
      for (final state in [
        AppLifecycleState.hidden,
        AppLifecycleState.inactive,
        AppLifecycleState.resumed,
      ]) {
        tester.binding.handleAppLifecycleStateChanged(state);
      }
      await tester.pump(const Duration(seconds: 1));
      expect(run.voice.listens, greaterThan(before + 1));
    });

    testWidgets('the settings switch turns it off and on', (tester) async {
      SharedPreferences.setMockInitialValues({});
      final run = await openApp(tester, ['', '', '', '', '', '']);
      await tester.tap(find.text('Cài đặt'));
      await tester.pumpAndSettle();
      final toggle = find.byKey(const ValueKey('wake-word-switch'));
      await tester.scrollUntilVisible(toggle, 200);
      expect(tester.widget<SwitchListTile>(toggle).value, isTrue);
      expect(
        find.text('Gọi trợ lý bằng câu "Xin chào trợ lý"'),
        findsOneWidget,
      );
      await tester.tap(toggle);
      await tester.pumpAndSettle();
      expect(tester.widget<SwitchListTile>(toggle).value, isFalse);
      final prefs = await SharedPreferences.getInstance();
      expect(prefs.getBool('heatwatch_wake_word_v1'), isFalse);
      final before = run.voice.listens;
      await tester.pump(const Duration(seconds: 3));
      expect(run.voice.listens, before);
      await tester.tap(toggle);
      await tester.pumpAndSettle();
      await tester.pump(const Duration(seconds: 1));
      expect(run.voice.listens, greaterThan(before));
    });

    testWidgets('no microphone: it stops trying quietly', (tester) async {
      final run = await runOnDashboard(
        tester,
        const [],
        tapMic: false,
        wakeWord: true,
        micWorks: false,
      );
      await tester.pump(const Duration(seconds: 10));
      expect(run.voice.listens, 1);
      expect(find.byType(VoiceAssistantSheet), findsNothing);
    });

    testWidgets(
      'no microphone: the button shows it and Settings offers to retry',
      (tester) async {
        final run = await runOnDashboard(
          tester,
          const [],
          tapMic: false,
          wakeWord: true,
          micWorks: false,
        );
        await tester.pump(const Duration(seconds: 1));
        final badge = tester.widget<Badge>(
          find.byKey(const ValueKey('wake-blocked-badge')),
        );
        expect(badge.isLabelVisible, isTrue);
        await tester.tap(find.text('Cài đặt'));
        await tester.pumpAndSettle();
        final retry = find.byKey(const ValueKey('wake-retry'));
        await tester.scrollUntilVisible(retry, 200);
        expect(
          find.textContaining('Đang không nghe được câu gọi'),
          findsOneWidget,
        );
        // Người dùng cho phép micro rồi bấm "Thử lại": nghe lại ngay.
        run.voice.available = true;
        await tester.tap(retry);
        await tester.pump(const Duration(seconds: 1));
        expect(run.voice.listens, greaterThan(1));
        await tester.pumpAndSettle();
        expect(find.byKey(const ValueKey('wake-problem')), findsNothing);
      },
    );
  });

  group('departure time (5-hour LSTM forecast)', () {
    test('the command carries the departure, clamped to 5 hours', () {
      AssistantCommand parse(Object? minutes) => AssistantCommand.fromJson({
        ...command('rain_route', destination: 'Huế'),
        'depart_minutes': minutes,
      });
      final now = DateTime(2026, 12, 7, 13, 10);
      expect(parse(90).departMinutes, 90);
      expect(parse(90).departureFrom(now), DateTime(2026, 12, 7, 14, 40));
      expect(parse('45').departMinutes, 45);
      expect(parse(0).departureFrom(now), isNull);
      expect(parse(2).departureFrom(now), isNull);
      expect(parse(null).departMinutes, 0);
      expect(parse(-30).departMinutes, 0);
      expect(parse(999).departMinutes, AssistantCommand.maxDepartMinutes);
      expect(parse(double.nan).departMinutes, 0);
      expect(
        AssistantCommand.fromJson(
          command('answer', awaiting: 'departure'),
        ).awaiting,
        'departure',
      );
    });

    test('while asking the time again, the trip is remembered', () {
      final chat = AssistantConversation();
      chat.addAssistant(
        'Mình chỉ dự báo được trong 5 giờ tới…',
        awaiting: 'departure',
        trip: {'origin': '', 'destination': 'Bình Dương'},
      );
      expect(chat.trip, {'origin': '', 'destination': 'Bình Dương'});
      // Nhắc lại câu hỏi vẫn giữ chuyến đi.
      chat.addAssistant('Bạn muốn đi lúc mấy giờ?', awaiting: 'departure');
      expect(chat.trip?['destination'], 'Bình Dương');
      chat.addAssistant('Đang tìm đường.');
      expect(chat.trip, isNull);
      expect(chat.awaiting, '');
    });

    test('a picked clock time must be within the next 5 hours', () {
      final now = DateTime(2026, 12, 7, 21, 0);
      expect(
        departureFromClock(const TimeOfDay(hour: 23, minute: 30), now),
        DateTime(2026, 12, 7, 23, 30),
      );
      // Qua nửa đêm: ngày mai.
      expect(
        departureFromClock(const TimeOfDay(hour: 1, minute: 45), now),
        DateTime(2026, 12, 8, 1, 45),
      );
      expect(
        departureFromClock(const TimeOfDay(hour: 2, minute: 30), now),
        isNull,
      );
      // Giờ đã qua: là ngày mai, quá 5 giờ.
      expect(
        departureFromClock(const TimeOfDay(hour: 20, minute: 0), now),
        isNull,
      );
      expect(
        departureFromClock(const TimeOfDay(hour: 21, minute: 0), now),
        now,
      );
      expect(departureLimitLabel(now), '02:00');
    });

    testWidgets('"lúc 3 giờ chiều" picks the time and searches by itself', (
      tester,
    ) async {
      mockLocation(tester, at(0, 0));
      final before = DateTime.now();
      final run = await runOnDashboard(
        tester,
        [
          command(
            'rain_route',
            destination: 'chợ Bến Thành',
            reply: 'Đang tìm đường, khởi hành lúc 15:00.',
            departMinutes: 90,
          ),
        ],
        say: ['tìm đường đến chợ Bến Thành lúc 3 giờ chiều'],
        plans: [navPlan()],
      );
      // Người dùng không bấm gì: app tự gửi giờ khởi hành khi tìm đường.
      final route = run.routeRequests.single;
      final departure = DateTime.parse(route.queryParameters['departure']!);
      expect(departure.difference(before).inMinutes, inInclusiveRange(89, 91));
      expect(find.text('Tuyến phù hợp nhất'), findsOneWidget);
      expect(find.byKey(const ValueKey('departure-limit')), findsOneWidget);
      // Đi sau: không hỏi "bắt đầu dẫn đường không", chỉ tóm tắt tuyến.
      final said = run.voice.log.where((l) => l.contains('khởi hành lúc'));
      expect(said, isNotEmpty);
      expect(said.last, contains('Đến giờ bạn nói "bắt đầu dẫn đường" nhé.'));
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(find.byKey(const ValueKey('navigation-banner')), findsNothing);
    });

    testWidgets('a time too far away asks again, then only the time is needed', (
      tester,
    ) async {
      mockLocation(tester, at(0, 0));
      final run = await runOnDashboard(
        tester,
        [
          command(
            'answer',
            destination: 'chợ Bến Thành',
            reply:
                'Mình chỉ dự báo được mưa và nắng nóng trong 5 giờ tới. Bạn muốn đi lúc mấy giờ?',
            awaiting: 'departure',
          ),
          command(
            'rain_route',
            destination: 'chợ Bến Thành',
            reply: 'Đang tìm đường, khởi hành lúc 15:00.',
            departMinutes: 60,
          ),
        ],
        say: ['tìm đường đến chợ Bến Thành lúc 9 giờ tối', '3 giờ chiều'],
        plans: [navPlan()],
      );
      expect(run.asked.last['context']['awaiting'], 'departure');
      expect(run.asked.last['context']['trip'], {
        'origin': '',
        'destination': 'chợ Bến Thành',
        'depart_minutes': '0',
      });
      expect(run.routeRequests, hasLength(1));
      expect(
        run.routeRequests.single.queryParameters['departure'],
        isNot('now'),
      );
    });

    testWidgets('leaving now still asks to start navigation', (tester) async {
      mockLocation(tester, at(0, 0));
      final run = await runOnDashboard(
        tester,
        [command('rain_route', destination: 'chợ Bến Thành')],
        say: ['tìm đường đến chợ Bến Thành'],
        plans: [navPlan()],
      );
      expect(run.routeRequests.single.queryParameters['departure'], 'now');
      expect(
        run.voice.log.where((l) => l.contains('bắt đầu dẫn đường không')),
        isNotEmpty,
      );
      // Hỏi xong thì nghe câu trả lời ở khung nhỏ.
      expect(liveBar(), findsOneWidget);
    });
  });

  group('live conversation (small bar with X)', () {
    Finder closeLive() => find.byKey(const ValueKey('live-close'));

    testWidgets('after an action the user keeps talking without a tap', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [
          command('open_tab', tab: 'map', reply: 'Mở bản đồ.'),
          command('open_tab', tab: 'alerts', reply: 'Mở danh sách cảnh báo.'),
        ],
        say: ['mở bản đồ', 'có cảnh báo gì không', FakeVoice.hold],
      );
      expect(
        [for (final a in run.asked) a['text']],
        ['mở bản đồ', 'có cảnh báo gì không'],
      );
      expect(selectedTab(tester), 2);
      // Chỉ còn khung nhỏ ở giữa dưới cùng có nút X, không có khung lớn.
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      expect(liveBar(), findsOneWidget);
      expect(closeLive(), findsOneWidget);
      expect(find.byKey(const ValueKey('voice-assistant')), findsNothing);
      expect(run.voice.spoken.last, 'Mở danh sách cảnh báo.');
      // Câu nói ở khung nhỏ vẫn nằm trong cuộc trò chuyện gửi máy chủ.
      final history = run.asked.last['context']['history'] as List;
      expect(history.map((t) => t['text']), contains('mở bản đồ'));
      expect(history.map((t) => t['text']), contains('Mở bản đồ.'));
    });

    testWidgets('a spoken answer stays readable while it listens again', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [
          command('open_tab', tab: 'map', reply: 'Mở bản đồ.'),
          command('answer', reply: 'Nóng nhất là trạm ESP32_01.'),
        ],
        say: ['mở bản đồ', 'trạm nào nóng nhất', FakeVoice.hold],
      );
      expect(inLiveCaption('Nóng nhất là trạm ESP32_01.'), findsOneWidget);
      expect(
        tester.widget<Text>(find.byKey(const ValueKey('live-hint'))).data,
        'Đang nghe, bạn cứ nói tiếp…',
      );
      // Đã nghe tiếp sau câu trả lời.
      expect(run.voice.log.last, 'nghe');
      // Chạm vào dòng chữ: mở khung lớn xem cả cuộc trò chuyện.
      await tapMicButton(tester);
      expect(find.byType(VoiceAssistantSheet), findsOneWidget);
      expect(liveBar(), findsNothing);
      expect(
        find.descendant(
          of: find.byKey(const ValueKey('voice-chat')),
          matching: find.text('trạm nào nóng nhất'),
        ),
        findsOneWidget,
      );
    });

    testWidgets('X ends the assistant: the mic stops listening', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('open_tab', tab: 'map', reply: 'Mở bản đồ.')],
        say: ['mở bản đồ', FakeVoice.hold, 'không được nghe câu này'],
      );
      expect(liveBar(), findsOneWidget);
      await tester.tap(closeLive());
      await tester.pumpAndSettle();
      expect(liveBar(), findsNothing);
      expect(find.byKey(const ValueKey('voice-assistant')), findsOneWidget);
      final listens = run.voice.listens;
      run.voice.speakUp();
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();
      expect(run.voice.listens, listens);
      expect(run.asked, hasLength(1));
      // Bấm nút trợ lý lại thì trò chuyện như bình thường.
      await tapMicButton(tester);
      expect(find.byType(VoiceAssistantSheet), findsOneWidget);
    });

    testWidgets('silence under idle close keeps listening, talking resets it', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('open_tab', tab: 'map', reply: 'Mở bản đồ.')],
        say: [
          'mở bản đồ',
          FakeVoice.hold,
          'có cảnh báo gì không',
          FakeVoice.hold,
        ],
      );
      // Im lặng chưa đủ assistantIdleClose: trợ lý vẫn nghe ở khung nhỏ.
      final spoken = run.voice.spoken.length;
      await tester.pump(assistantIdleClose - const Duration(seconds: 2));
      expect(liveBar(), findsOneWidget);
      expect(run.voice.spoken.length, spoken);
      await speakUp(run, tester);
      expect(run.asked.last['text'], 'có cảnh báo gì không');
      // Đếm lại từ câu mới.
      await tester.pump(assistantIdleClose - const Duration(seconds: 2));
      expect(liveBar(), findsOneWidget);
    });

    testWidgets('idle silence after a command turns the assistant off', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [command('open_tab', tab: 'map', reply: 'Mở bản đồ.')],
        say: ['mở bản đồ', FakeVoice.hold, 'có cảnh báo gì không'],
      );
      expect(liveBar(), findsOneWidget);
      await tester.pump(assistantIdleClose - const Duration(seconds: 1));
      expect(liveBar(), findsOneWidget);
      await tester.pump(const Duration(seconds: 1));
      await tester.pumpAndSettle();
      // Tắt như bấm X: thôi nghe, không hỏi gì thêm.
      expect(liveBar(), findsNothing);
      expect(find.byType(VoiceAssistantSheet), findsNothing);
      final listens = run.voice.listens;
      run.voice.speakUp();
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();
      expect(run.voice.listens, listens);
      expect(run.asked, hasLength(1));
    });

    testWidgets('calling "Xin chào trợ lý AI" again while talking', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [
          command('open_tab', tab: 'map', reply: 'Mở bản đồ.'),
          command('open_tab', tab: 'alerts', reply: 'Mở cảnh báo.'),
        ],
        say: [
          'mở bản đồ',
          'xin chào trợ lý AI',
          'Xin chào trợ lý AI mở cảnh báo',
          FakeVoice.hold,
        ],
      );
      expect(run.voice.spoken, contains('Xin chào bạn!'));
      expect(
        [for (final a in run.asked) a['text']],
        ['mở bản đồ', 'mở cảnh báo'],
      );
      expect(selectedTab(tester), 2);
    });

    testWidgets('after X the wake word works again', (tester) async {
      final run = await runOnDashboard(
        tester,
        [command('open_tab', tab: 'map', reply: 'Mở bản đồ trạm đo.')],
        say: [
          'Xin chào trợ lý AI mở bản đồ',
          FakeVoice.hold,
          'xin chào trợ lý AI',
        ],
        tapMic: false,
        wakeWord: true,
      );
      await tester.pumpAndSettle();
      expect(selectedTab(tester), 1);
      expect(liveBar(), findsOneWidget);
      await tester.tap(closeLive());
      await tester.pumpAndSettle();
      run.voice.speakUp();
      await tester.pump(const Duration(seconds: 2));
      await tester.pumpAndSettle();
      expect(find.byType(VoiceAssistantSheet), findsOneWidget);
      expect(run.voice.spoken.last, 'Xin chào bạn!');
    });
  });

  group('user flow test 07/12', () {
    testWidgets('no GPS: asks where the user is, then finds the route', (
      tester,
    ) async {
      final messenger = tester.binding.defaultBinaryMessenger;
      const channel = MethodChannel('heatwatch/location');
      messenger.setMockMethodCallHandler(
        channel,
        (call) async => {'status': 'denied'},
      );
      addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
      final run = await runOnDashboard(
        tester,
        [
          command(
            'rain_route',
            destination: 'chợ Bến Thành',
            reply: 'Đang tìm đường, khởi hành lúc 14:10.',
            departMinutes: 60,
          ),
          command(
            'rain_route',
            origin: 'Thủ Dầu Một',
            destination: 'chợ Bến Thành',
            reply: 'Đang tìm đường từ Thủ Dầu Một, khởi hành lúc 14:10.',
            departMinutes: 60,
          ),
        ],
        say: ['tìm đường đến chợ Bến Thành 1 tiếng nữa', 'Thủ Dầu Một'],
        plans: [navPlan()],
      );
      // Không dừng ở "Chưa lấy được vị trí": hỏi nơi đi rồi tìm tiếp.
      expect(
        run.voice.log.where((l) => l.contains('Bạn đang ở đâu')),
        isNotEmpty,
      );
      expect(run.asked, hasLength(2));
      expect(run.asked.last['context']['awaiting'], 'origin');
      expect(run.asked.last['context']['trip'], {
        'origin': '',
        'destination': 'chợ Bến Thành',
        'depart_minutes': '60',
      });
      expect(run.routeRequests, hasLength(1));
      expect(
        run.routeRequests.single.queryParameters['departure'],
        isNot('now'),
      );
    });

    testWidgets('the destination search is ranked near the origin', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [
          command(
            'rain_route',
            origin: 'chợ Bến Thành',
            destination: 'Landmark 81',
            reply: 'Đang tìm đường từ chợ Bến Thành đến Landmark 81.',
          ),
        ],
        say: ['từ chợ Bến Thành đến Landmark 81'],
        plans: [navPlan()],
      );
      final searches = run.requests
          .where((u) => u.path == '/api/rain-route/geocode')
          .toList();
      final origin = searches.firstWhere(
        (u) => u.queryParameters['q'] == 'chợ Bến Thành',
      );
      final destination = searches.firstWhere(
        (u) => u.queryParameters['q'] == 'Landmark 81',
      );
      expect(origin.queryParameters.containsKey('near'), isFalse);
      final b = at(600, 600);
      expect(
        destination.queryParameters['near'],
        '${b.latitude},${b.longitude}',
      );
    });

    testWidgets('a route problem is said in English when asked in English', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [
          command(
            'rain_route',
            origin: 'Ben Thanh market',
            destination: 'Landmark 81',
            reply: 'Finding a rain-free route to Landmark 81.',
          ),
        ],
        say: ['how do I get from Ben Thanh market to Landmark 81'],
        geocode: const [],
      );
      final said = run.voice.log.where((l) => l.contains('address'));
      expect(said, isNotEmpty);
      expect(said.last, contains('I could not find that address'));
      expect(run.voice.log.where((l) => l.contains('Không tìm thấy')), isEmpty);
    });

    testWidgets('navigation asked in English is guided in English', (
      tester,
    ) async {
      mockLocation(tester, at(0, 0));
      final run = await runOnDashboard(
        tester,
        [
          command(
            'rain_route',
            destination: 'Landmark 81',
            reply: 'Finding a rain-free route to Landmark 81.',
          ),
          command('nav_start', reply: 'Starting navigation.'),
        ],
        say: ['how do I get to Landmark 81', 'yes'],
        plans: [navPlan()],
      );
      await drive(run, tester, at(0, 0));
      printOnFailure(run.voice.log.join(' | '));
      expect(
        run.voice.log.where((l) => l.contains('Start navigation?')),
        isNotEmpty,
      );
      expect(
        run.voice.log.where((l) => l.contains('Starting navigation to')),
        isNotEmpty,
      );
      expect(
        run.voice.log.where((l) => l.contains('Bắt đầu dẫn đường')),
        isEmpty,
      );
      // Mở lại trợ lý khi đang dẫn đường: chào bằng tiếng Anh.
      await tapMicButton(tester);
      expect(
        run.voice.log.where(
          (l) => l.contains('I am guiding you to Landmark 81'),
        ),
        isNotEmpty,
      );
    });

    testWidgets('"định vị tôi" without permission says so out loud', (
      tester,
    ) async {
      final messenger = tester.binding.defaultBinaryMessenger;
      const channel = MethodChannel('heatwatch/location');
      messenger.setMockMethodCallHandler(
        channel,
        (call) async => {'status': 'permission_denied'},
      );
      addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
      final run = await runOnDashboard(
        tester,
        [command('locate_me', reply: 'Đang định vị bạn trên bản đồ.')],
        say: ['định vị tôi'],
      );
      await tester.pumpAndSettle();
      expect(run.voice.spoken.last, startsWith('Chưa lấy được vị trí'));
    });

    test('server problems are turned into English', () {
      expect(
        problemInEnglish(
          'Hai điểm cần cách nhau ít nhất 50m và tối đa 500km theo đường thẳng.',
        ),
        contains('500 km'),
      );
      expect(problemInEnglish('Route failed.'), 'Route failed.');
      expect(problemInEnglish('Lỗi lạ chưa gặp'), startsWith('Sorry'));
    });

    testWidgets('weather by voice reads the result aloud', (tester) async {
      mockLocation(tester, at(0, 0));
      final run = await runOnDashboard(
        tester,
        [command('weather_at', reply: 'Đang xem thời tiết ở chỗ bạn.')],
        say: ['thời tiết thế nào'],
      );
      final said = run.voice.log.where((l) => l.contains('độ ẩm'));
      expect(said, isNotEmpty);
      expect(said.last, isNot(contains('Khả năng mưa')));
      // Máy chủ đọc số đo trạm trong MySQL (không có số lưu tạm để làm mới),
      // nên app không gửi `fresh`; câu đọc nói rõ giờ của số liệu.
      final asked = run.requests.lastWhere((u) => u.path == '/api/weather');
      expect(asked.queryParameters.containsKey('fresh'), isFalse);
      expect(said.last, contains('Số liệu lúc'));
    });

    testWidgets('weather for a place without a station says so', (
      tester,
    ) async {
      // D: Đà Lạt không có trạm trong 3 km: nói rõ, không đọc số của nơi khác.
      final run = await runOnDashboard(
        tester,
        [
          command(
            'weather_at',
            place: 'Đà Lạt',
            reply: 'Đang xem thời tiết ở Đà Lạt.',
          ),
        ],
        say: ['thời tiết ở Đà Lạt'],
        noStationNearby: true,
      );
      expect(
        run.voice.log,
        contains('nói: Chưa có trạm đo gần Đà Lạt.'),
        reason: '${run.voice.log}',
      );
      expect(run.voice.log.where((l) => l.contains('độ ẩm')), isEmpty);
    });

    testWidgets('weather from a simulated station is said to be simulated', (
      tester,
    ) async {
      // Xa trạm thật của app (>3 km): số liệu lấy từ máy chủ, là trạm mô phỏng.
      mockLocation(tester, const LatLng(10.98, 106.65));
      final run = await runOnDashboard(
        tester,
        [command('weather_at', reply: 'Đang xem thời tiết ở chỗ bạn.')],
        say: ['thời tiết thế nào'],
        weather: {
          ...fixtures.mockWeather(),
          'source': 'simulated',
          'simulated': true,
        },
      );
      final said = run.voice.log.where((l) => l.contains('độ ẩm'));
      expect(said, isNotEmpty, reason: '${run.voice.log}');
      expect(said.last, contains('theo trạm mô phỏng'));
    });

    test('weather speech has temperature, rain and advice', () {
      expect(
        weatherSpeech(
          place: 'Huế',
          temperature: 30.1,
          humidity: 70,
          heatIndex: 43,
          rainDetected: true,
          description: 'Mây rải rác',
        ),
        'Ở Huế bây giờ mây rải rác, 30 độ, độ ẩm 70%, chỉ số nóng bức 43 độ. '
        'Trạm đang ghi nhận có mưa. Nóng nguy hiểm, hạn chế ra ngoài buổi trưa. '
        'Nhớ mang áo mưa.',
      );
      expect(
        weatherSpeech(temperature: 25, rainDetected: true, english: true),
        "Where you are it's 25 degrees now. The station is seeing rain. "
        'Bring a raincoat.',
      );
      expect(
        weatherSpeech(temperature: 25, humidity: 80, english: true),
        "Where you are it's 25 degrees now, humidity 80%.",
      );
    });

    test('the trip is remembered while asking where the user is', () {
      final chat = AssistantConversation();
      chat.addAssistant(
        'Bạn đang ở đâu?',
        awaiting: 'origin',
        trip: {'origin': '', 'destination': 'Huế', 'depart_minutes': '30'},
      );
      expect(chat.trip?['depart_minutes'], '30');
      expect(
        AssistantCommand.fromJson(
          command('answer', awaiting: 'origin'),
        ).awaiting,
        'origin',
      );
      chat.addAssistant('Đang tìm đường.');
      expect(chat.trip, isNull);
    });

    test('a place name alone: the place is kept while asking what to do', () {
      // Nghe "chợ Bến Thành" chưa rõ muốn gì: trợ lý hỏi lại, app nhớ nơi để
      // lượt sau người dùng chỉ cần nói "tìm đường" hay "thời tiết".
      for (final awaiting in [
        'intent',
        'confirm_route',
        'confirm_weather',
        'plan_time',
      ]) {
        final asked = AssistantCommand.fromJson(
          command('answer', awaiting: awaiting, destination: 'chợ Bến Thành'),
        );
        expect(asked.awaiting, awaiting);
        expect(asked.isConversation, isTrue);
        final chat = AssistantConversation()
          ..addAssistant(
            'Bạn muốn tìm đường hay xem thời tiết?',
            awaiting: asked.awaiting,
            trip: asked.pendingTrip,
          );
        expect(chat.awaiting, awaiting);
        expect(chat.trip?['destination'], 'chợ Bến Thành');
      }
    });

    test('asking where the trip starts keeps the trip', () {
      // "Bạn xuất phát từ vị trí hiện tại phải không?": lượt sau "không, từ
      // Thủ Dầu Một" cần nơi đến đang hỏi.
      final asked = AssistantCommand.fromJson(
        command(
          'answer',
          awaiting: 'confirm_origin',
          destination: 'Sân vận động Mỹ Đình',
        ),
      );
      expect(asked.awaiting, 'confirm_origin');
      final chat = AssistantConversation()
        ..addAssistant(
          'Bạn xuất phát từ vị trí hiện tại phải không?',
          awaiting: asked.awaiting,
          trip: asked.pendingTrip,
          place: asked.mentionedPlace,
        );
      addTearDown(chat.dispose);
      expect(chat.awaiting, 'confirm_origin');
      expect(chat.trip?['destination'], 'Sân vận động Mỹ Đình');
      expect(chat.lastPlace, 'Sân vận động Mỹ Đình');
    });

    test('the place just mentioned is kept for "đến đó", then forgotten', () {
      var now = DateTime(2026, 12, 9, 13);
      final chat = AssistantConversation(clock: () => now);
      addTearDown(chat.dispose);
      final weather = AssistantCommand.fromJson(
        command('weather_at', place: 'Đà Lạt'),
      );
      expect(weather.mentionedPlace, 'Đà Lạt');
      chat
        ..addUser('Đà Lạt có mưa không')
        ..addAssistant('Đang xem thời tiết ở Đà Lạt.', place: 'Đà Lạt');
      expect(chat.lastPlace, 'Đà Lạt');
      // Câu không nhắc nơi nào: vẫn nhớ nơi cũ.
      chat.addAssistant('Mở bản đồ trạm đo.');
      expect(chat.lastPlace, 'Đà Lạt');
      // Im lặng quá lâu: quên nơi cũ, "đến đó" phải hỏi lại.
      now = now.add(const Duration(minutes: 6));
      chat.refresh();
      expect(chat.lastPlace, isNull);
    });
  });

  testWidgets('nav_start without any route says to find one first', (
    tester,
  ) async {
    final run = await runOnDashboard(tester, [
      command('nav_start', reply: 'Bắt đầu dẫn đường.'),
    ]);
    expect(find.byKey(const ValueKey('navigation-banner')), findsNothing);
    expect(
      run.voice.spoken.last,
      'Chưa có tuyến để dẫn đường. Hãy tìm đường trước.',
    );
  });

  group('hidden bugs 12/12', () {
    test(
      'problemInEnglish translates station-unavailable messages cleanly',
      () {
        expect(
          problemInEnglish('Chưa có trạm đo gần chỗ bạn.'),
          'There is no measuring station near you yet.',
        );
        expect(
          problemInEnglish('Chưa có trạm đo gần Đà Lạt.'),
          'There is no measuring station near Đà Lạt yet.',
        );
        expect(
          problemInEnglish(
            'Chưa có trạm đo đang hoạt động trong bán kính 3 km.',
          ),
          'There is no active measuring station within 3 km of this location.',
        );
      },
    );

    test('staleReadingAt does not duplicate "Trạm" or "Station" prefix', () {
      const vi = AppStrings(AppLanguage.vi);
      const en = AppStrings(AppLanguage.en);
      expect(
        vi.staleReadingAt('Trạm 01', '02:40 · 12/12/2026'),
        'Trạm 01 mất kết nối · số đo lúc 02:40 · 12/12/2026',
      );
      expect(
        vi.staleReadingAt('Phú Hòa', '02:40'),
        'Trạm Phú Hòa mất kết nối · số đo lúc 02:40',
      );
      expect(
        en.staleReadingAt('Station 01', '02:40'),
        'Station 01 offline · measured 02:40',
      );
    });

    test('fromAi accepts gemini and failed turns do not pollute history', () {
      final geminiCmd = AssistantCommand.fromJson({
        ...command('answer', reply: 'Xin chào'),
        'source': 'gemini',
      });
      expect(geminiCmd.fromAi, isTrue);

      final chat = AssistantConversation();
      addTearDown(chat.dispose);
      chat
        ..addUser('mở bản đồ')
        ..addAssistant('Mở bản đồ.');
      // Lượt lỗi 400/mất mạng được thêm rồi gỡ ngay: không lọt vào history lượt kế.
      final bad = 'a' * 320;
      chat.addUser(bad);
      chat.removePendingUser(bad);
      chat.addUser('mở cảnh báo');
      expect(chat.history().map((e) => e['text']), isNot(contains(bad)));
      expect(chat.history().map((e) => e['text']), ['mở bản đồ', 'Mở bản đồ.']);
    });

    testWidgets(
      'over-300-char utterance is blocked client-side without calling API',
      (tester) async {
        final chat = AssistantConversation();
        addTearDown(chat.dispose);
        var apiCalls = 0;
        final voice = FakeVoice(words: 'a' * 320);
        await tester.pumpWidget(
          MaterialApp(
            home: VoiceAssistantSheet(
              voice: voice,
              conversation: chat,
              ask: (_) async {
                apiCalls++;
                return AssistantCommand.fromJson(command('answer'));
              },
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(apiCalls, 0);
        expect(chat.turns, isEmpty);
        expect(
          find.text('Câu nói quá dài (tối đa 300 ký tự).'),
          findsOneWidget,
        );
      },
    );

    testWidgets('clearing route resets stale confirm_nav awaiting state', (
      tester,
    ) async {
      final run = await runOnDashboard(
        tester,
        [
          command(
            'rain_route',
            origin: 'Thủ Dầu Một',
            destination: 'chợ Bến Thành',
            reply: 'Đang tìm đường.',
          ),
          command(
            'answer',
            awaiting: 'destination',
            reply: 'Bạn muốn đi đến đâu?',
          ),
        ],
        say: [
          'tìm đường đến chợ Bến Thành',
          FakeVoice.hold,
          'bắt đầu dẫn đường',
        ],
      );
      // Bấm "Xóa tuyến" trên thẻ tìm đường trước khi nói lượt tiếp theo.
      final clearBtn = find.text('Xóa tuyến');
      await tester.ensureVisible(clearBtn);
      await tester.tap(clearBtn);
      await tester.pumpAndSettle();

      await speakUp(run, tester);
      expect(run.asked.last['text'], 'bắt đầu dẫn đường');
      expect(run.asked.last['context']['awaiting'], isNull);
    });
  });
}
