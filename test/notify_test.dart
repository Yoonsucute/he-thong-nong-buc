import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/main.dart';
import 'package:he_thong_nong_buc/models/notify.dart';
import 'package:he_thong_nong_buc/l10n/app_strings.dart';
import 'package:he_thong_nong_buc/services/account_session.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/services/notify_links.dart';
import 'package:he_thong_nong_buc/widgets/notify_consent.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'widget_test.dart' as fixtures;

const tgOpen = {
  'id': 'telegram',
  'name': 'Telegram',
  'available': true,
  'linked': false,
};
const zaloOpen = {
  'id': 'zalo',
  'name': 'Zalo',
  'available': true,
  'linked': false,
};
const zaloOff = {
  'id': 'zalo',
  'name': 'Zalo',
  'available': false,
  'linked': false,
};

/// Máy chủ giả có API Telegram/Zalo. [channels] là danh sách kênh trả về
/// (null: máy chủ cũ, không có API này); [statuses] lần lượt trả cho lần hỏi
/// trạng thái mã (hết thì lặp lại câu cuối).
class FakeServer {
  FakeServer({
    this.channels = const [tgOpen, zaloOpen],
    this.statuses = const [
      {'status': 'pending'},
    ],
  });

  List<Map<String, Object?>>? channels;
  List<Map<String, Object?>> statuses;
  final requests = <http.Request>[];
  var codes = 0, checks = 0;
  bool linked = false;

  /// Tài khoản có sẵn trên máy chủ giả: số điện thoại → mật khẩu.
  final accounts = <String, String>{'0912345678': 'matkhau-123'};

  bool authorized(http.Request r) =>
      r.headers['Authorization'] == 'Bearer $validToken';

  List<String> get paths => [
    for (final r in requests) '${r.method} ${r.url.path}',
  ];

  ApiService api() => ApiService(
    baseUrl: 'http://notify.test',
    client: MockClient((request) async {
      requests.add(request);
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
        case '/api/account/config':
          if (channels == null) break;
          return fixtures.respond({
            'channels': [
              for (final c in channels!) {...c, 'linked': false},
            ],
          });
        case '/api/account/register':
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          final id = '${body['email'] ?? body['phone'] ?? ''}'
              .trim()
              .toLowerCase()
              .replaceAll(' ', '');
          accounts[id] = '${body['password']}';
          return fixtures.respond(authReply, 201);
        case '/api/account/login':
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          final id = '${body['email'] ?? body['phone'] ?? ''}'
              .trim()
              .toLowerCase()
              .replaceAll(' ', '');
          if (accounts[id] != body['password'] &&
              id != 'user@example.com') {
            return fixtures.respond({
              'error': 'Email hoặc mật khẩu không đúng.',
            }, 401);
          }
          return fixtures.respond(authReply);
        case '/api/account/me':
          if (!authorized(request)) break;
          return fixtures.respond(authReply['user']!);
        case '/api/account/logout':
          return fixtures.respond({'ok': true});
      }
      // Mọi API Telegram/Zalo cần token đăng nhập.
      if (request.url.path.startsWith('/api/notify/') &&
          !authorized(request)) {
        return fixtures.respond({
          'error': 'Cần đăng nhập tài khoản HeatWatch.',
          'code': 'login_required',
        }, 401);
      }
      switch (request.url.path) {
        case '/api/notify/channels':
          if (channels == null) break;
          return fixtures.respond({
            'channels': [
              for (final c in channels!)
                {
                  ...c,
                  if (linked && c['id'] == 'telegram') ...{
                    'linked': true,
                    'linked_name': 'Lan',
                  },
                },
            ],
          });
        case '/api/notify/link':
          if (request.method == 'DELETE') {
            linked = false;
            return fixtures.respond({'removed': 1});
          }
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          codes++;
          return fixtures.respond({
            'channel': body['channel'],
            'link_token': 'tok_${123455 + codes}',
            'code': '${123455 + codes}',
            'url': body['channel'] == 'telegram'
                ? 'https://t.me/heatwatch_bot?start=tok_${123455 + codes}'
                : null,
            'bot': '@heatwatch_bot',
            'expires_in': 600,
            'resend_cooldown': 60,
          });
        case '/api/notify/verify':
          linked = true;
          return fixtures.respond({
            'linked': true,
            'telegram_chat_id': '8',
            'name': 'Lan',
          });
        case '/api/notify/test':
          return fixtures.respond({
            'sent': ['telegram'],
          });
      }
      if (request.url.path.startsWith('/api/notify/link/')) {
        final reply = statuses[checks.clamp(0, statuses.length - 1)];
        checks++;
        if (reply['status'] == 'linked') linked = true;
        return fixtures.respond(reply);
      }
      return fixtures.respond({'error': 'không có'}, 404);
    }),
  );
}

const validToken = 'tok_abcdefghijklmnopqrstuvwxyz0123456789';
const authReply = {
  'token': validToken,
  'user': {'phone_masked': '091****678', 'must_change_password': false},
};

/// Máy đã đăng nhập từ trước (token nằm trong bộ nhớ an toàn).
void signedInBefore() => FlutterSecureStorage.setMockInitialValues({
  AccountSession.tokenKey: validToken,
});

/// Quyền vị trí giả; ghi lại thời điểm app xin vị trí.
List<String> mockLocation(WidgetTester tester, List<String> order) {
  const channel = MethodChannel('heatwatch/location');
  final messenger = tester.binding.defaultBinaryMessenger;
  messenger.setMockMethodCallHandler(channel, (call) async {
    order.add('location');
    return {
      'status': 'success',
      'latitude': 10.98,
      'longitude': 106.65,
      'accuracy': 10.0,
    };
  });
  addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
  return order;
}

/// Ghi lại các đường dẫn app mở; [ok] = máy có ứng dụng mở được.
List<String> mockOpenUrl(WidgetTester tester, {bool ok = true}) {
  final opened = <String>[];
  const channel = MethodChannel('heatwatch/system');
  final messenger = tester.binding.defaultBinaryMessenger;
  messenger.setMockMethodCallHandler(channel, (call) async {
    if (call.method == 'openUrl') {
      opened.add((call.arguments as Map)['url'] as String);
      return ok;
    }
    return null;
  });
  addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
  return opened;
}

Future<FakeServer> launch(
  WidgetTester tester, {
  FakeServer? server,
  List<String>? order,
  Key? key,
}) async {
  fixtures.phoneSize(tester, const Size(390, 844));
  final fake = server ?? FakeServer();
  final api = fake.api();
  addTearDown(api.close);
  final seen = order ?? <String>[];
  mockLocation(tester, seen);
  await tester.pumpWidget(
    MyApp(key: key, api: api, loadMapTiles: false, autoRefresh: false),
  );
  await tester.pumpAndSettle();
  return fake;
}

Future<void> waitForCode(WidgetTester tester) async {
  for (var i = 0; i < 3; i++) {
    await tester.pump(const Duration(seconds: 2));
  }
  await tester.pumpAndSettle();
}

Widget sheetHost(NotifyLinkSheet sheet) =>
    MaterialApp(home: Scaffold(body: sheet));

NotifyLink link(String token, {String? url, int seconds = 600}) => NotifyLink(
  channel: 'telegram',
  linkToken: token,
  url: url,
  bot: '@heatwatch_bot',
  expiresIn: Duration(seconds: seconds),
);

const telegram = NotifyChannel(
  id: 'telegram',
  name: 'Telegram',
  available: true,
  linked: false,
);
const zalo = NotifyChannel(
  id: 'zalo',
  name: 'Zalo',
  available: true,
  linked: false,
);

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});
  });

  group('server data', () {
    test('link needs a 6 digit code and a channel, keeps only https urls', () {
      expect(
        NotifyLink.tryParse({
          'channel': 'telegram',
          'code': '123456',
          'url': 'https://t.me/x?start=123456',
          'bot': '@x',
          'expires_in': 300,
        })!.expiresIn,
        const Duration(seconds: 300),
      );
      for (final bad in [
        <String, dynamic>{},
        {'channel': 'telegram', 'code': 123456},
        {'channel': 'telegram', 'code': '12345'},
        {'channel': 'telegram', 'code': 'abcdef'},
        {'channel': '', 'code': '123456'},
        {'code': '123456'},
      ]) {
        expect(NotifyLink.tryParse(bad), isNull, reason: '$bad');
      }
      final odd = NotifyLink.tryParse({
        'channel': 'zalo',
        'code': '654321',
        'url': 'javascript:alert(1)',
        'bot': 5,
        'expires_in': -3,
      })!;
      expect(odd.url, isNull);
      expect(odd.bot, '');
      expect(odd.expiresIn, const Duration(minutes: 10));
    });

    test('channel and status parse odd values safely', () {
      final c = NotifyChannel.fromJson({
        'id': 'zalo',
        'available': 'yes',
        'linked': true,
        'linked_name': 7,
      });
      expect(c.name, 'zalo');
      expect(c.available, isFalse);
      expect(c.linked, isTrue);
      expect(c.linkedName, '');
      expect(NotifyLinkStatus.fromJson({}).status, 'expired');
      expect(NotifyLinkStatus.fromJson({'status': 'pending'}).pending, isTrue);
      expect(
        NotifyLinkStatus.fromJson({'status': 'linked', 'name': 'A'}).linked,
        isTrue,
      );
    });

    test('the start question is remembered once asked', () async {
      expect(await NotifyPrefs.asked(), isFalse);
      await NotifyPrefs.markAsked();
      expect(await NotifyPrefs.asked(), isTrue);
    });

    test('API calls send the right requests and report errors', () async {
      final server = FakeServer(
        statuses: const [
          {'status': 'linked', 'channel': 'telegram', 'name': 'Lan'},
        ],
      );
      final api = server.api();
      addTearDown(api.close);
      final channels = await api.notifyChannels(validToken);
      expect(channels.map((c) => c.id), ['telegram', 'zalo']);
      final made = await api.notifyLink('telegram', validToken);
      expect(made.linkToken, 'tok_123456');
      expect(made.url, 'https://t.me/heatwatch_bot?start=tok_123456');
      expect((await api.notifyLinkStatus('123456', validToken)).linked, isTrue);
      await api.notifyTest(validToken);
      await api.notifyUnlink('telegram', validToken);
      expect(server.paths, [
        'GET /api/notify/channels',
        'POST /api/notify/link',
        'GET /api/notify/link/123456',
        'POST /api/notify/test',
        'DELETE /api/notify/link',
      ]);
      // Liên kết gắn với tài khoản: gửi token, không còn mã máy.
      for (final r in server.requests) {
        expect(r.headers['Authorization'], 'Bearer $validToken');
      }
      expect(jsonDecode(server.requests[1].body), {'channel': 'telegram'});
      expect(jsonDecode(server.requests.last.body), {'channel': 'telegram'});
      await expectLater(
        api.notifyChannels('tok_hethan_hethan_hethan_hethan'),
        throwsA(
          isA<ApiException>()
              .having((e) => e.statusCode, 'status', 401)
              .having((e) => e.code, 'code', 'login_required'),
        ),
      );

      final failing = ApiService(
        baseUrl: 'http://notify.test',
        client: MockClient(
          (_) async => fixtures.respond({
            'error': 'Máy chủ chưa cài bot Telegram.',
          }, 503),
        ),
      );
      addTearDown(failing.close);
      await expectLater(
        failing.notifyLink('telegram', validToken),
        throwsA(
          isA<ApiException>()
              .having((e) => e.message, 'message', contains('chưa cài bot'))
              .having((e) => e.statusCode, 'status', 503),
        ),
      );
      final offline = ApiService(
        baseUrl: 'http://notify.test',
        client: MockClient((_) => throw const SocketExceptionLike()),
      );
      addTearDown(offline.close);
      await expectLater(
        offline.notifyTest(validToken),
        throwsA(
          isA<ApiException>().having(
            (e) => e.message,
            'message',
            contains('Không kết nối được'),
          ),
        ),
      );
    });
  });

  group('link sheet', () {
    testWidgets(
      'Telegram flow opens link, verifies 6-digit OTP, and supports 60s resend cooldown',
      (tester) async {
        final opened = mockOpenUrl(tester);
        var verifiedCode = '';
        await tester.pumpWidget(
          sheetHost(
            NotifyLinkSheet(
              channel: telegram,
              requestLink: ({bool resend = false}) async =>
                  link('tok-123', url: 'https://t.me/bot?start=tok-123'),
              verifyCode: (code) async {
                verifiedCode = code;
                return {'linked': true, 'name': 'Lan'};
              },
              openUrl: (url) async {
                opened.add(url);
                return true;
              },
            ),
          ),
        );
        await tester.pump();
        expect(find.byKey(const ValueKey('notify-open')), findsOneWidget);
        expect(find.byKey(const ValueKey('notify-otp-input')), findsOneWidget);
        expect(find.byKey(const ValueKey('notify-verify-btn')), findsOneWidget);
        expect(find.byKey(const ValueKey('notify-resend-btn')), findsOneWidget);
        expect(find.byKey(const ValueKey('notify-later-btn')), findsOneWidget);

        await tester.tap(find.byKey(const ValueKey('notify-open')));
        await tester.pump();
        expect(opened, ['https://t.me/bot?start=tok-123']);
        expect(find.text('Gửi lại mã (60s)'), findsOneWidget);

        await tester.enterText(
          find.byKey(const ValueKey('notify-otp-input')),
          '654321',
        );
        await tester.tap(find.byKey(const ValueKey('notify-verify-btn')));
        await tester.pump();
        expect(verifiedCode, '654321');
        expect(find.byKey(const ValueKey('notify-linked')), findsOneWidget);
      },
    );

    testWidgets('app that cannot be opened shows what to do instead', (
      tester,
    ) async {
      await tester.pumpWidget(
        sheetHost(
          NotifyLinkSheet(
            channel: telegram,
            requestLink: ({bool resend = false}) async =>
                link('tok-123', url: 'https://t.me/bot?start=tok-123'),
            verifyCode: (_) async => {'linked': true},
            openUrl: (_) async => false,
          ),
        ),
      );
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('notify-open')));
      await tester.pump();
      expect(find.textContaining('Không mở được Telegram'), findsOneWidget);
    });

    testWidgets('server refusal shows its message and can retry', (
      tester,
    ) async {
      var calls = 0;
      await tester.pumpWidget(
        sheetHost(
          NotifyLinkSheet(
            channel: telegram,
            requestLink: ({bool resend = false}) async {
              if (calls++ == 0) {
                throw const ApiException('Máy chủ chưa cài bot Telegram.');
              }
              return link('tok-333', url: 'https://t.me/bot?start=tok-333');
            },
            verifyCode: (_) async => {'linked': true},
            openUrl: (_) async => true,
          ),
        ),
      );
      await tester.pump();
      expect(find.text('Máy chủ chưa cài bot Telegram.'), findsOneWidget);
      await tester.tap(find.text('Lấy mã mới'));
      await tester.pump();
      expect(find.byKey(const ValueKey('notify-open')), findsOneWidget);
    });
  });

  group('asking on app start', () {
    testWidgets('after the location prompt, asks once and links Telegram', (
      tester,
    ) async {
      final order = <String>[];
      final opened = mockOpenUrl(tester);
      final server = await launch(tester, order: order);
      expect(order.first, 'location');
      // Chưa đăng nhập: hỏi kênh nào có bot qua API công khai.
      expect(server.paths, contains('GET /api/account/config'));
      expect(server.paths, isNot(contains('GET /api/notify/channels')));
      expect(find.byKey(const ValueKey('notify-consent')), findsOneWidget);
      expect(
        find.text('Nhận cảnh báo qua Telegram?'),
        findsOneWidget,
      );
      expect(find.text('Nhận qua Telegram'), findsOneWidget);
      expect(find.text('Nhận qua Zalo'), findsOneWidget);
      expect(find.text('Để sau'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('notify-choose-telegram')));
      await tester.pumpAndSettle();
      // Chưa đăng nhập: mở màn đăng nhập trước, chưa xin mã kết nối.
      expect(find.byKey(const ValueKey('account-sheet')), findsOneWidget);
      expect(server.paths, isNot(contains('POST /api/notify/link')));
      await tester.enterText(
        find.byKey(const ValueKey('login-email')),
        'user@example.com',
      );
      await tester.enterText(
        find.byKey(const ValueKey('login-password')),
        'matkhau-123',
      );
      await tester.ensureVisible(find.byKey(const ValueKey('login-submit')));
      await tester.tap(find.byKey(const ValueKey('login-submit')));
      // Không pumpAndSettle: máy chủ giả báo "đã kết nối" ngay lần hỏi đầu.
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump(const Duration(milliseconds: 500));
      expect(find.byKey(const ValueKey('account-sheet')), findsNothing);
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump(const Duration(milliseconds: 500));
      expect(
        find.text('Liên kết Telegram để nhận cảnh báo nắng nóng'),
        findsOneWidget,
      );
      final post = server.requests.firstWhere(
        (r) => r.method == 'POST' && r.url.path == '/api/notify/link',
      );
      expect(jsonDecode(post.body), {'channel': 'telegram'});
      expect(post.headers['Authorization'], 'Bearer $validToken');
      await tester.tap(find.byKey(const ValueKey('notify-open')));
      await tester.pump();
      expect(opened, ['https://t.me/heatwatch_bot?start=tok_123456']);
      await tester.enterText(
        find.byKey(const ValueKey('notify-otp-input')),
        '654321',
      );
      await tester.tap(find.byKey(const ValueKey('notify-verify-btn')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('notify-linked')), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('notify-done')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('notify-link-sheet')), findsNothing);
      expect(await NotifyPrefs.asked(), isTrue);

      // Mở app lần sau: không hỏi nữa, vẫn đăng nhập (token đã lưu).
      final again = await launch(
        tester,
        server: server,
        key: const ValueKey('second-run'),
      );
      expect(find.byKey(const ValueKey('notify-consent')), findsNothing);
      expect(
        await const FlutterSecureStorage().read(key: AccountSession.tokenKey),
        validToken,
      );
      expect(again, same(server));
    });

    testWidgets('closing the sign-in sheet does not ask for a link code', (
      tester,
    ) async {
      final server = await launch(tester);
      await tester.tap(find.byKey(const ValueKey('notify-choose-telegram')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('account-sheet')), findsOneWidget);
      Navigator.of(
        tester.element(find.byKey(const ValueKey('account-sheet'))),
      ).pop();
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('notify-link-sheet')), findsNothing);
      expect(server.paths, isNot(contains('POST /api/notify/link')));
    });

    testWidgets('"Để sau" closes the question and does not ask again', (
      tester,
    ) async {
      final server = await launch(tester);
      await tester.tap(find.byKey(const ValueKey('notify-later')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('notify-consent')), findsNothing);
      expect(server.paths, isNot(contains('POST /api/notify/link')));
      expect(await NotifyPrefs.asked(), isTrue);
    });

    testWidgets('Telegram choice opens link sheet and closes cleanly', (
      tester,
    ) async {
      signedInBefore();
      final server = FakeServer();
      await launch(tester, server: server);
      expect(server.paths, contains('GET /api/account/me'));
      await tester.tap(find.byKey(const ValueKey('notify-choose-telegram')));
      await tester.pumpAndSettle();
      await tester.pumpAndSettle();
      expect(
        find.text('Liên kết Telegram để nhận cảnh báo nắng nóng'),
        findsOneWidget,
      );
      await tester.tap(find.byKey(const ValueKey('notify-later-btn')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('notify-link-sheet')), findsNothing);
    });

    testWidgets('only offers channels the server has a bot for', (
      tester,
    ) async {
      await launch(tester, server: FakeServer(channels: [tgOpen, zaloOff]));
      expect(find.text('Nhận qua Telegram'), findsOneWidget);
      expect(find.text('Nhận qua Zalo'), findsNothing);
    });

    testWidgets('no bot on the server: no question yet, asks once it exists', (
      tester,
    ) async {
      final server = FakeServer(
        channels: [
          {...tgOpen, 'available': false},
          zaloOff,
        ],
      );
      await launch(tester, server: server);
      expect(find.byKey(const ValueKey('notify-consent')), findsNothing);
      expect(await NotifyPrefs.asked(), isFalse);
      server.channels = [tgOpen, zaloOff];
      await launch(tester, server: server, key: const ValueKey('later'));
      expect(find.byKey(const ValueKey('notify-consent')), findsOneWidget);
    });

    testWidgets('old server without the API: no question, no error', (
      tester,
    ) async {
      await launch(tester, server: FakeServer(channels: null));
      expect(find.byKey(const ValueKey('notify-consent')), findsNothing);
      expect(tester.takeException(), isNull);
      expect(await NotifyPrefs.asked(), isFalse);
    });

    testWidgets('a phone already linked is not asked', (tester) async {
      signedInBefore();
      final server = FakeServer()..linked = true;
      await launch(tester, server: server);
      expect(find.byKey(const ValueKey('notify-consent')), findsNothing);
      expect(await NotifyPrefs.asked(), isTrue);
    });
  });

  group('settings card', () {
    Future<FakeServer> openSettings(
      WidgetTester tester,
      FakeServer server, {
      bool signedIn = true,
    }) async {
      SharedPreferences.setMockInitialValues({NotifyPrefs.askedKey: true});
      if (signedIn) signedInBefore();
      await launch(tester, server: server);
      await tester.tap(find.text('Cài đặt'));
      await tester.pumpAndSettle();
      await tester.drag(
        find.byType(SingleChildScrollView).last,
        const Offset(0, -400),
      );
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byKey(const ValueKey('notify-card')));
      await tester.pumpAndSettle();
      return server;
    }

    String subtitle(WidgetTester tester, String id) {
      final tile = tester.widget<ListTile>(
        find.byKey(ValueKey('notify-row-$id')),
      );
      return (tile.subtitle! as Text).data!;
    }

    testWidgets('connect, send a test and turn off Telegram', (tester) async {
      mockOpenUrl(tester);
      final server = await openSettings(tester, FakeServer());
      expect(find.text('Cảnh báo qua Telegram'), findsOneWidget);
      expect(subtitle(tester, 'telegram'), 'Chưa kết nối');
      expect(find.byKey(const ValueKey('notify-test')), findsNothing);

      await tester.tap(find.byKey(const ValueKey('notify-on-telegram')));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const ValueKey('notify-otp-input')),
        '654321',
      );
      await tester.tap(find.byKey(const ValueKey('notify-verify-btn')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('notify-done')));
      await tester.pumpAndSettle();
      expect(subtitle(tester, 'telegram'), 'Đã liên kết Telegram · Lan');
      expect(
        find.byKey(const ValueKey('notify-linked-telegram')),
        findsOneWidget,
      );

      await tester.ensureVisible(find.byKey(const ValueKey('notify-test')));
      await tester.tap(find.byKey(const ValueKey('notify-test')));
      await tester.pumpAndSettle();
      expect(find.text('Đã gửi tin nhắn thử.'), findsOneWidget);
      expect(server.paths, contains('POST /api/notify/test'));
      // Chờ SnackBar tắt để không che nút.
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();
      await tester.ensureVisible(
        find.byKey(const ValueKey('notify-off-telegram')),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const ValueKey('notify-off-telegram')));
      await tester.pumpAndSettle();
      expect(server.paths, contains('DELETE /api/notify/link'));
      expect(subtitle(tester, 'telegram'), 'Chưa kết nối');
    });

    testWidgets('the account card is the first card in Settings', (
      tester,
    ) async {
      SharedPreferences.setMockInitialValues({NotifyPrefs.askedKey: true});
      await launch(tester, server: FakeServer());
      await tester.tap(find.text('Cài đặt'));
      await tester.pumpAndSettle();
      final account = tester.getTopLeft(
        find.byKey(const ValueKey('account-card')),
      );
      final theme = tester.getTopLeft(
        find.text(const AppStrings(AppLanguage.vi).preferencesTitle),
      );
      expect(account.dy, lessThan(theme.dy));
    });

    testWidgets('signed out: connecting Telegram asks to sign in first', (
      tester,
    ) async {
      mockOpenUrl(tester);
      final server = await openSettings(
        tester,
        FakeServer(),
        signedIn: false,
      );
      expect(find.byKey(const ValueKey('notify-need-login')), findsOneWidget);
      expect(server.paths, isNot(contains('GET /api/notify/channels')));
      await tester.tap(find.byKey(const ValueKey('notify-on-telegram')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('account-sheet')), findsOneWidget);
      expect(server.paths, isNot(contains('POST /api/notify/link')));

      // Chưa có tài khoản: chuyển sang đăng ký.
      await tester.ensureVisible(find.byKey(const ValueKey('login-to-register')));
      await tester.tap(find.byKey(const ValueKey('login-to-register')));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const ValueKey('register-name')),
        'Lê Văn D',
      );
      await tester.enterText(
        find.byKey(const ValueKey('register-email')),
        'levand@example.com',
      );
      await tester.enterText(
        find.byKey(const ValueKey('register-password')),
        'matkhau-moi-1',
      );
      await tester.enterText(
        find.byKey(const ValueKey('register-confirm')),
        'matkhau-moi-1',
      );
      await tester.ensureVisible(find.byKey(const ValueKey('register-terms')));
      await tester.tap(find.byKey(const ValueKey('register-terms')));
      await tester.pump();
      await tester.ensureVisible(find.byKey(const ValueKey('register-submit')));
      await tester.tap(find.byKey(const ValueKey('register-submit')));
      await tester.pumpAndSettle();
      expect(server.paths, contains('POST /api/account/register'));
      // Đăng ký xong chuyển sang màn Đăng nhập; nhập mật khẩu để đăng nhập.
      expect(find.byKey(const ValueKey('login-submit')), findsOneWidget);
      await tester.enterText(
        find.byKey(const ValueKey('login-password')),
        'matkhau-moi-1',
      );
      await tester.ensureVisible(find.byKey(const ValueKey('login-submit')));
      await tester.tap(find.byKey(const ValueKey('login-submit')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump(const Duration(milliseconds: 500));
      expect(find.byKey(const ValueKey('account-sheet')), findsNothing);
      await tester.pump(const Duration(milliseconds: 500));
      await tester.pump(const Duration(milliseconds: 500));
      expect(
        find.text('Liên kết Telegram để nhận cảnh báo nắng nóng'),
        findsOneWidget,
      );
      final post = server.requests.firstWhere(
        (r) => r.method == 'POST' && r.url.path == '/api/notify/link',
      );
      expect(post.headers['Authorization'], 'Bearer $validToken');
      await tester.enterText(
        find.byKey(const ValueKey('notify-otp-input')),
        '654321',
      );
      await tester.tap(find.byKey(const ValueKey('notify-verify-btn')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('notify-done')));
      await tester.pumpAndSettle();
      expect(subtitle(tester, 'telegram'), 'Đã liên kết Telegram · Lan');
      expect(find.byKey(const ValueKey('notify-need-login')), findsNothing);
    });

    testWidgets('channels without a bot say so', (tester) async {
      await openSettings(
        tester,
        FakeServer(
          channels: [
            {...tgOpen, 'available': false},
            zaloOff,
          ],
        ),
      );
      expect(subtitle(tester, 'telegram'), 'Máy chủ chưa cài bot');
      expect(find.textContaining('backend/.env'), findsOneWidget);
      expect(find.byKey(const ValueKey('notify-on-telegram')), findsNothing);
    });

    testWidgets('old server shows the error instead of the card rows', (
      tester,
    ) async {
      await openSettings(tester, FakeServer(channels: null));
      expect(find.byKey(const ValueKey('notify-row-telegram')), findsNothing);
      expect(find.text('không có'), findsOneWidget);
    });
  });
}

/// Lỗi mạng giả (MockClient ném lỗi bất kỳ).
class SocketExceptionLike implements Exception {
  const SocketExceptionLike();
}
