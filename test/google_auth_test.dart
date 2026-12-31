import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/l10n/app_strings.dart';
import 'package:he_thong_nong_buc/screens/auth_screens.dart';
import 'package:he_thong_nong_buc/services/account_session.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

const _channel = MethodChannel('plugins.flutter.io/google_sign_in');
const _token = 'tok_abcdefghijklmnopqrstuvwxyz0123456789';

void main() {
  late List<http.Request> requests;
  late AccountSession session;

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});
    requests = [];
    session = AccountSession();
  });

  void mockGoogle(Future<Object?> Function() signIn) {
    final messenger =
        TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(_channel, (call) async {
      switch (call.method) {
        case 'signIn':
          return signIn();
        case 'getTokens':
          return {'idToken': 'google-id-token', 'accessToken': 'x'};
      }
      return null;
    });
    addTearDown(() => messenger.setMockMethodCallHandler(_channel, null));
  }

  Future<void> open(WidgetTester tester, {required bool register}) async {
    final api = ApiService(
      baseUrl: 'http://account.test',
      client: MockClient((request) async {
        requests.add(request);
        return http.Response(
          jsonEncode({
            'token': _token,
            'user': {
              'uid': 'uid-9',
              'full_name': 'Google User',
              'email': 'moi@example.com',
              'role': 'user',
              'email_verified': true,
            },
          }),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      }),
    );
    await tester.pumpWidget(
      AppScope(
        controller: AppSettingsController(language: AppLanguage.vi),
        child: MaterialApp(
          home: register
              ? RegisterPage(api: api, session: session)
              : LoginPage(api: api, session: session),
        ),
      ),
    );
    final button = find.byKey(
      ValueKey(register ? 'register-google' : 'login-google'),
    );
    await tester.ensureVisible(button);
    await tester.tap(button);
    await tester.pumpAndSettle();
  }

  testWidgets('register page signs up with Google', (tester) async {
    mockGoogle(
      () async => {
        'id': '1',
        'email': 'moi@example.com',
        'displayName': 'Google User',
      },
    );
    await open(tester, register: true);
    expect(requests.single.url.path, '/api/account/google');
    expect(jsonDecode(requests.single.body), {'id_token': 'google-id-token'});
    expect(session.signedIn, isTrue);
    expect(find.byKey(const ValueKey('auth-error')), findsNothing);
  });

  testWidgets('closing the Google account picker shows no error', (
    tester,
  ) async {
    mockGoogle(() async => null);
    await open(tester, register: true);
    expect(requests, isEmpty);
    expect(session.signedIn, isFalse);
    expect(find.byKey(const ValueKey('auth-error')), findsNothing);
  });

  for (final register in [true, false]) {
    testWidgets('signing key error is readable (register: $register)', (
      tester,
    ) async {
      mockGoogle(
        () async => throw PlatformException(
          code: 'sign_in_failed',
          message: 'd1.d: 10: ',
        ),
      );
      await open(tester, register: register);
      expect(find.textContaining('(mã 10)'), findsOneWidget);
      expect(find.textContaining('PlatformException'), findsNothing);
      expect(session.signedIn, isFalse);
    });
  }
}
