import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:he_thong_nong_buc/l10n/app_strings.dart';
import 'package:he_thong_nong_buc/models/account.dart';
import 'package:he_thong_nong_buc/services/account_session.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/widgets/account_sheet.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const token = 'tok_abcdefghijklmnopqrstuvwxyz0123456789';
const newToken = 'tok_moi_abcdefghijklmnopqrstuvwxyz0123';

/// Máy chủ tài khoản giả: email user@example.com / matkhau-123.
class AccountServer {
  final requests = <http.Request>[];
  String password = 'matkhau-123';
  String fullName = 'Nguyễn Văn A';
  String email = 'user@example.com';
  bool verified = false;
  int codesSent = 0;

  List<String> get paths => [
    for (final r in requests) '${r.method} ${r.url.path}',
  ];

  Map<String, Object?> auth(String t) => {
    'token': t,
    'user': {
      'uid': 'uid-123',
      'full_name': fullName,
      'email': email,
      'role': 'user',
      'email_verified': verified,
      'phone_masked': '',
      'must_change_password': false,
    },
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
        case '/api/account/register':
          if (body['email'] == email) {
            return reply({
              'error': 'Email này đã được đăng ký. Hãy đăng nhập.',
              'code': 'email_taken',
            }, 409);
          }
          email = '${body['email']}'.trim().toLowerCase();
          fullName = '${body['full_name']}'.trim();
          password = '${body['password']}';
          return reply({...auth(token), 'verification_sent': true}, 201);
        case '/api/account/login':
          if ('${body['email']}'.trim().toLowerCase() != email ||
              body['password'] != password) {
            return reply({
              'error': 'Email hoặc mật khẩu không đúng.',
              'code': 'wrong_credentials',
            }, 401);
          }
          return reply(auth(token));
        case '/api/account/google':
          return reply({
            'error':
                'Đăng nhập bằng Google chưa được cấu hình trên máy chủ. Vui lòng dùng Email và mật khẩu.',
            'code': 'google_not_configured',
          }, 501);
        case '/api/account/password':
          password = '${body['new_password']}';
          return reply(auth(newToken));
        case '/api/account/forgot':
          return reply({
            'message':
                'Nếu email này đã được đăng ký, liên kết đặt lại mật khẩu đã được gửi tới hộp thư của bạn.',
          });
        case '/api/account/me':
          if (request.headers['Authorization'] != 'Bearer $token') {
            return reply({
              'error': 'Phiên đăng nhập đã hết hạn.',
              'code': 'login_required',
            }, 401);
          }
          return reply(auth(token)['user']!);
        case '/api/account/email-code':
          codesSent++;
          return reply({'sent': true, 'retry_after': 30});
        case '/api/account/verify-email-code':
          if (body['code'] != '123456') {
            return reply({
              'error': 'Mã không đúng hoặc đã hết hạn.',
              'code': 'invalid_code',
            }, 400);
          }
          verified = true;
          return reply({'verified': true, 'user': auth(token)['user']});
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

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});
  });

  test('the token from the server must look like a token', () {
    expect(
      AccountAuth.tryParse({
        'token': token,
        'user': {'email': 'user@example.com', 'role': 'user'},
      })?.user.email,
      'user@example.com',
    );
    expect(AccountAuth.tryParse({'token': 'ngắn', 'user': {}}), isNull);
    expect(AccountAuth.tryParse({'token': token}), isNull);
  });

  testWidgets('sign in with email, see name, sign out', (tester) async {
    final server = AccountServer();
    final session = AccountSession();
    await tester.pumpWidget(host(server.api(), session));
    expect(find.byKey(const ValueKey('account-open-login')), findsOneWidget);
    expect(find.byKey(const ValueKey('account-logout')), findsNothing);

    await tester.tap(find.byKey(const ValueKey('account-open-login')));
    await tester.pumpAndSettle();
    await fill(tester, 'login-email', 'user@example.com');
    await fill(tester, 'login-password', 'sai-mat-khau');
    await tester.tap(find.byKey(const ValueKey('login-submit')));
    await tester.pumpAndSettle();
    expect(find.text('Email hoặc mật khẩu không đúng.'), findsOneWidget);
    expect(session.signedIn, isFalse);

    await fill(tester, 'login-password', 'matkhau-123');
    await tester.tap(find.byKey(const ValueKey('login-submit')));
    await tester.pumpAndSettle();
    expect(session.signedIn, isTrue);
    expect(find.textContaining('Nguyễn Văn A'), findsOneWidget);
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

  testWidgets('verify email with a 6-digit code and 30 s resend', (
    tester,
  ) async {
    final server = AccountServer();
    final session = AccountSession();
    await session.signIn(AccountAuth.tryParse(server.auth(token))!);
    await tester.pumpWidget(host(server.api(), session));
    await tester.tap(find.byKey(const ValueKey('account-verify-email')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.byKey(const ValueKey('email-verify-page')), findsOneWidget);
    expect(server.codesSent, 1);
    final resend = find.byKey(const ValueKey('email-code-resend'));
    expect(tester.widget<TextButton>(resend).onPressed, isNull);

    // Sai mã: ở lại trang và báo lỗi.
    await fill(tester, 'email-code', '000000');
    await tester.pump();
    await tester.tap(find.byKey(const ValueKey('email-code-confirm')));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.textContaining('Mã không đúng'), findsOneWidget);
    expect(find.byKey(const ValueKey('email-verify-page')), findsOneWidget);

    // Hết 30 giây thì gửi lại được.
    for (var i = 0; i < 31; i++) {
      await tester.pump(const Duration(seconds: 1));
    }
    expect(find.text('Gửi lại mã'), findsOneWidget);
    await tester.tap(resend);
    await tester.pump(const Duration(milliseconds: 500));
    expect(server.codesSent, 2);

    // Đúng mã: quay về và hiện Đã xác minh.
    await fill(tester, 'email-code', '123456');
    await tester.pump();
    await tester.tap(find.byKey(const ValueKey('email-code-confirm')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('email-verify-page')), findsNothing);
    expect(
      find.byKey(const ValueKey('account-email-verified')),
      findsOneWidget,
    );
  });

  testWidgets('register validates email, password length, match, and terms', (
    tester,
  ) async {
    final server = AccountServer();
    final session = AccountSession();
    await tester.pumpWidget(host(server.api(), session));
    await tester.tap(find.byKey(const ValueKey('account-open-register')));
    await tester.pumpAndSettle();

    await fill(tester, 'register-name', 'Lê Thị C');
    await fill(tester, 'register-email', 'khong-hop-le');
    await tester.pump();
    expect(find.textContaining('Email không hợp lệ'), findsOneWidget);

    await fill(tester, 'register-email', 'lethic@example.com');
    await fill(tester, 'register-password', 'ngan');
    await tester.pump();
    expect(find.text('Mật khẩu tối thiểu 8 ký tự.'), findsOneWidget);

    await fill(tester, 'register-password', 'matkhau-123');
    await fill(tester, 'register-confirm', 'khac-1234');
    await tester.pump();
    expect(find.textContaining('chưa khớp'), findsOneWidget);

    await fill(tester, 'register-confirm', 'matkhau-123');
    await tester.pump();
    expect(find.byIcon(Icons.check_circle_rounded), findsNWidgets(4));

    await tester.ensureVisible(find.byKey(const ValueKey('register-submit')));
    await tester.tap(find.byKey(const ValueKey('register-submit')));
    await tester.pumpAndSettle();
    // Chưa tick đồng ý điều khoản: không gọi server.
    expect(server.paths, isEmpty);

    await tester.ensureVisible(find.byKey(const ValueKey('register-terms')));
    await tester.tap(find.byKey(const ValueKey('register-terms')));
    await tester.pump();
    await tester.ensureVisible(find.byKey(const ValueKey('register-submit')));
    await tester.tap(find.byKey(const ValueKey('register-submit')));
    await tester.pumpAndSettle();

    expect(server.paths, contains('POST /api/account/register'));
    // Đăng ký xong chuyển sang màn Đăng nhập với email đã điền sẵn.
    expect(find.byKey(const ValueKey('login-submit')), findsOneWidget);
    expect(session.signedIn, isFalse);
  });

  testWidgets('forgot password dialog sends email reset link', (tester) async {
    final server = AccountServer();
    final session = AccountSession();
    await tester.pumpWidget(host(server.api(), session));
    await tester.tap(find.byKey(const ValueKey('account-open-login')));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const ValueKey('login-forgot')));
    await tester.pumpAndSettle();
    await fill(tester, 'forgot-email', 'user@example.com');
    await tester.tap(find.byKey(const ValueKey('forgot-submit')));
    await tester.pumpAndSettle();

    expect(server.paths, contains('POST /api/account/forgot'));
    expect(find.byKey(const ValueKey('auth-message')), findsOneWidget);
  });

  testWidgets(
    'session restore keeps signed-in state and clears expired token',
    (tester) async {
      final server = AccountServer();
      FlutterSecureStorage.setMockInitialValues({
        AccountSession.tokenKey: 'tok_cu_da_het_han_abcdefghijklmnop',
      });
      final expired = AccountSession();
      await expired.restore(server.api());
      expect(expired.signedIn, isFalse);

      FlutterSecureStorage.setMockInitialValues({
        AccountSession.tokenKey: token,
      });
      final valid = AccountSession();
      await valid.restore(server.api());
      expect(valid.signedIn, isTrue);
      expect(valid.user?.email, 'user@example.com');
    },
  );

  testWidgets('login screen language toggle switches VI to English', (
    tester,
  ) async {
    final server = AccountServer();
    final session = AccountSession();
    await tester.pumpWidget(host(server.api(), session));
    await tester.tap(find.byKey(const ValueKey('account-open-login')));
    await tester.pumpAndSettle();

    // Bắt đầu tiếng Việt.
    expect(find.text('Đăng nhập'), findsWidgets);
    expect(find.text('Quên mật khẩu?'), findsOneWidget);

    // Bấm EN ngay trên màn đăng nhập (chưa cần đăng nhập để vào Cài đặt).
    expect(find.byKey(const ValueKey('auth-language-toggle')), findsOneWidget);
    await tester.tap(find.text('EN'));
    await tester.pumpAndSettle();

    expect(find.text('Đăng nhập'), findsNothing);
    expect(find.text('Sign in'), findsWidgets);
    expect(find.text('Forgot password?'), findsOneWidget);
    expect(find.text("Don't have an account? "), findsOneWidget);
  });
}
