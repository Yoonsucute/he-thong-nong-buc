import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/l10n/app_strings.dart';
import 'package:he_thong_nong_buc/models/account.dart';
import 'package:he_thong_nong_buc/services/account_session.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/widgets/account_sheet.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const token = 'tok_abcdefghijklmnopqrstuvwxyz0123456789';
const newToken = 'tok_moi_abcdefghijklmnopqrstuvwxyz0123';

/// Máy chủ tài khoản giả: một tài khoản 0912345678 / matkhau-123.
class AccountServer {
  final requests = <http.Request>[];
  bool mustChange = false;
  String password = 'matkhau-123';

  List<String> get paths => [
    for (final r in requests) '${r.method} ${r.url.path}',
  ];

  Map<String, Object?> auth(String t, {bool change = false}) => {
    'token': t,
    'user': {'phone_masked': '091****678', 'must_change_password': change},
  };

  http.Response reply(Object body, [int status = 200]) => http.Response(
    jsonEncode(body),
    status,
    headers: {'content-type': 'application/json; charset=utf-8'},
  );

  ApiService api() => ApiService(
    baseUrl: 'http://account.test',
    client: MockClient((request) async {
      requests.add(request);
      final body = request.body.isEmpty
          ? const <String, dynamic>{}
          : jsonDecode(request.body) as Map<String, dynamic>;
      switch (request.url.path) {
        case '/api/account/login':
          if (body['phone'] != '0912345678' || body['password'] != password) {
            return reply({
              'error': 'Số điện thoại hoặc mật khẩu không đúng.',
              'code': 'wrong_credentials',
            }, 401);
          }
          return reply(auth(token, change: mustChange));
        case '/api/account/password':
          password = '${body['new_password']}';
          mustChange = false;
          return reply(auth(newToken));
        case '/api/account/forgot':
          return reply({
            'message':
                'Nếu số này có tài khoản, mã đã được gửi qua Telegram/Zalo '
                'đã liên kết.',
          });
        case '/api/account/me':
          if (request.headers['Authorization'] != 'Bearer $token') {
            return reply({
              'error': 'Phiên đăng nhập đã hết hạn.',
              'code': 'login_required',
            }, 401);
          }
          return reply(auth(token)['user']!);
        case '/api/account/logout':
          return reply({'ok': true});
      }
      return reply({'error': 'không có'}, 404);
    }),
  );
}

Widget host(
  ApiService api,
  AccountSession session, {
  AppLanguage language = AppLanguage.vi,
}) => AppScope(
  controller: AppSettingsController(language: language),
  child: MaterialApp(
    home: Scaffold(
    body: SingleChildScrollView(
      padding: const EdgeInsets.all(16),
        child: AccountCard(api: api, session: session),
      ),
    ),
  ),
);

Future<void> fill(WidgetTester tester, String key, String text) =>
    tester.enterText(find.byKey(ValueKey(key)), text);

Future<void> submit(WidgetTester tester) async {
  await tester.tap(find.byKey(const ValueKey('account-submit')));
  await tester.pumpAndSettle();
}

void main() {
  setUp(() => FlutterSecureStorage.setMockInitialValues({}));

  test('the token from the server must look like a token', () {
    expect(
      AccountAuth.tryParse({
        'token': token,
        'user': {'phone_masked': '091****678'},
      })?.user.phoneMasked,
      '091****678',
    );
    expect(AccountAuth.tryParse({'token': 'ngắn', 'user': {}}), isNull);
    expect(AccountAuth.tryParse({'token': token}), isNull);
  });

  testWidgets('sign in, see the hidden number, sign out', (tester) async {
    final server = AccountServer();
    final session = AccountSession();
    await tester.pumpWidget(host(server.api(), session));
    expect(find.byKey(const ValueKey('account-open-login')), findsOneWidget);
    expect(find.byKey(const ValueKey('account-logout')), findsNothing);

    await tester.tap(find.byKey(const ValueKey('account-open-login')));
    await tester.pumpAndSettle();
    await fill(tester, 'account-phone', '0912345678');
    await fill(tester, 'account-password', 'sai-mat-khau');
    await submit(tester);
    // Sai: báo chung một câu, chưa đăng nhập.
    expect(
      find.text('Số điện thoại hoặc mật khẩu không đúng.'),
      findsOneWidget,
    );
    expect(session.signedIn, isFalse);

    await fill(tester, 'account-password', 'matkhau-123');
    await submit(tester);
    expect(find.byKey(const ValueKey('account-sheet')), findsNothing);
    expect(session.signedIn, isTrue);
    expect(find.textContaining('091****678'), findsOneWidget);
    // Số đầy đủ không hiện ở đâu.
    expect(find.textContaining('0912345678'), findsNothing);
    expect(
      await const FlutterSecureStorage().read(key: AccountSession.tokenKey),
      token,
    );

    await tester.tap(find.byKey(const ValueKey('account-logout')));
    await tester.pumpAndSettle();
    expect(server.paths, contains('POST /api/account/logout'));
    expect(session.signedIn, isFalse);
    expect(
      await const FlutterSecureStorage().read(key: AccountSession.tokenKey),
      isNull,
    );
    expect(find.byKey(const ValueKey('account-open-login')), findsOneWidget);
  });

  testWidgets('register checks the two passwords before asking the server', (
    tester,
  ) async {
    final server = AccountServer();
    final session = AccountSession();
    await tester.pumpWidget(host(server.api(), session));
    await tester.tap(find.byKey(const ValueKey('account-open-register')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('account-confirm')), findsOneWidget);
    await fill(tester, 'account-phone', '0987654321');
    await fill(tester, 'account-password', 'ngan');
    await fill(tester, 'account-confirm', 'ngan');
    await submit(tester);
    expect(find.byKey(const ValueKey('account-error')), findsOneWidget);
    await fill(tester, 'account-password', 'matkhau-dai-1');
    await fill(tester, 'account-confirm', 'matkhau-dai-2');
    await submit(tester);
    expect(find.byKey(const ValueKey('account-error')), findsOneWidget);
    expect(server.paths, isEmpty);
  });

  testWidgets('a temporary password must be changed before going on', (
    tester,
  ) async {
    final server = AccountServer()
      ..mustChange = true
      ..password = 'Tam-12345678';
    final session = AccountSession();
    late bool done;
    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (context) => TextButton(
            onPressed: () async => done = await showAccountSheet(
              context,
              api: server.api(),
              session: session,
            ),
            child: const Text('mở'),
          ),
        ),
      ),
    );
    await tester.tap(find.text('mở'));
    await tester.pumpAndSettle();
    await fill(tester, 'account-phone', '0912345678');
    await fill(tester, 'account-password', 'Tam-12345678');
    await submit(tester);
    // Chưa xong: phải đặt mật khẩu mới.
    expect(find.byKey(const ValueKey('account-sheet')), findsOneWidget);
    expect(find.byKey(const ValueKey('account-phone')), findsNothing);
    await fill(tester, 'account-password', 'matkhau-moi-9');
    await fill(tester, 'account-confirm', 'matkhau-moi-9');
    await submit(tester);
    expect(find.byKey(const ValueKey('account-sheet')), findsNothing);
    expect(done, isTrue);
    final change = server.requests.last;
    expect(change.url.path, '/api/account/password');
    expect(change.headers['Authorization'], 'Bearer $token');
    expect(jsonDecode(change.body)['current_password'], 'Tam-12345678');
    expect(session.token, newToken);
  });

  testWidgets('closing the sheet with a temporary password signs out', (
    tester,
  ) async {
    final server = AccountServer()..mustChange = true;
    final session = AccountSession();
    bool? done;
    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (context) => TextButton(
            onPressed: () async => done = await showAccountSheet(
              context,
              api: server.api(),
              session: session,
            ),
            child: const Text('mở'),
          ),
        ),
      ),
    );
    await tester.tap(find.text('mở'));
    await tester.pumpAndSettle();
    await fill(tester, 'account-phone', '0912345678');
    await fill(tester, 'account-password', 'matkhau-123');
    await submit(tester);
    Navigator.of(
      tester.element(find.byKey(const ValueKey('account-sheet'))),
    ).pop();
    await tester.pumpAndSettle();
    expect(done, isFalse);
    expect(session.signedIn, isFalse);
  });

  testWidgets('forgot password shows the same message for any number', (
    tester,
  ) async {
    final server = AccountServer();
    await tester.pumpWidget(host(server.api(), AccountSession()));
    await tester.tap(find.byKey(const ValueKey('account-open-login')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('account-forgot')));
    await tester.pumpAndSettle();
    await fill(tester, 'account-phone', '0900000000');
    await submit(tester);
    expect(find.textContaining('Nếu số này có tài khoản'), findsOneWidget);
    // Bước sau: nhập mã 6 số và mật khẩu mới hai lần.
    expect(find.byKey(const ValueKey('account-code')), findsOneWidget);
    expect(find.byKey(const ValueKey('account-confirm')), findsOneWidget);
    expect(jsonDecode(server.requests.single.body), {'phone': '0900000000'});
  });

  test('a saved token that the server no longer accepts is forgotten', () async {
    FlutterSecureStorage.setMockInitialValues({
      AccountSession.tokenKey: 'tok_cu_da_het_han_abcdefghijklmnop',
    });
    final session = AccountSession();
    await session.restore(AccountServer().api());
    expect(session.signedIn, isFalse);
    expect(
      await const FlutterSecureStorage().read(key: AccountSession.tokenKey),
      isNull,
    );

    FlutterSecureStorage.setMockInitialValues({AccountSession.tokenKey: token});
    final again = AccountSession();
    await again.restore(AccountServer().api());
    expect(again.signedIn, isTrue);
    expect(again.user?.phoneMasked, '091****678');
  });

  testWidgets('in English, server problems and messages are in English', (
    tester,
  ) async {
    final server = AccountServer();
    await tester.pumpWidget(
      host(server.api(), AccountSession(), language: AppLanguage.en),
    );
    await tester.tap(find.byKey(const ValueKey('account-open-login')));
    await tester.pumpAndSettle();
    await fill(tester, 'account-phone', '0912345678');
    await fill(tester, 'account-password', 'sai-mat-khau');
    await submit(tester);
    expect(find.text('Wrong phone number or password.'), findsOneWidget);
    expect(find.textContaining('không đúng'), findsNothing);

    await tester.tap(find.byKey(const ValueKey('account-forgot')));
    await tester.pumpAndSettle();
    await fill(tester, 'account-phone', '0900000000');
    await submit(tester);
    expect(find.textContaining('If this number has an account'), findsOneWidget);
    expect(find.textContaining('Nếu số này'), findsNothing);
  });

  test('every account problem the server can send has English words', () {
    const en = AppStrings(AppLanguage.en);
    for (final code in [
      'invalid_phone',
      'invalid_password',
      'phone_taken',
      'too_many_attempts',
      'wrong_credentials',
      'account_locked',
      'wrong_password',
      'too_many_requests',
      'invalid_code',
      'login_required',
      'password_change_required',
    ]) {
      final text = en.accountProblem(
        ApiException('tiếng Việt', statusCode: 400, code: code),
      );
      expect(text, isNot('tiếng Việt'), reason: code);
      expect(text, isNot(contains('ế')), reason: code);
    }
    // Tiếng Việt: giữ nguyên câu của máy chủ.
    expect(
      const AppStrings(AppLanguage.vi).accountProblem(
        const ApiException('Câu của máy chủ.', code: 'wrong_password'),
      ),
      'Câu của máy chủ.',
    );
  });
}
