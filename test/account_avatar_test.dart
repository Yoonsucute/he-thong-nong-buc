import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/models/account.dart';
import 'package:he_thong_nong_buc/services/account_session.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/widgets/account_avatar.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  testWidgets('user picks a profile photo, then removes it', (tester) async {
    SharedPreferences.setMockInitialValues({});
    FlutterSecureStorage.setMockInitialValues({});
    const token = 'tok_abcdefghijklmnopqrstuvwxyz0123456789';
    final sent = <http.Request>[];
    final api = ApiService(
      baseUrl: 'http://account.test',
      client: MockClient((request) async {
        sent.add(request);
        return http.Response(
          jsonEncode({
            'user': {
              'full_name': 'Lan',
              'email': 'lan@example.com',
              'avatar_version': request.method == 'POST' ? 'v1' : null,
            },
          }),
          200,
        );
      }),
    );
    addTearDown(api.close);
    final session = AccountSession();
    addTearDown(session.dispose);
    await session.signIn(
      const AccountAuth(
        token: token,
        user: AccountUser(fullName: 'Lan', email: 'lan@example.com'),
      ),
    );
    final bytes = Uint8List.fromList([0xff, 0xd8, 0xff, 1, 2]);
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: AnimatedBuilder(
            animation: session,
            builder: (_, _) => AccountAvatar(
              api: api,
              session: session,
              pickImage: (_) async => bytes,
            ),
          ),
        ),
      ),
    );
    expect(find.text('L'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('account-avatar')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('avatar-remove')), findsNothing);
    await tester.tap(find.byKey(const ValueKey('avatar-gallery')));
    await tester.pumpAndSettle();
    expect(sent.single.url.path, '/api/account/avatar');
    expect(sent.single.headers['Authorization'], 'Bearer $token');
    expect(base64Decode(jsonDecode(sent.single.body)['image']), bytes);
    expect(session.user!.avatarVersion, 'v1');

    await tester.tap(find.byKey(const ValueKey('account-avatar')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('avatar-remove')));
    await tester.pumpAndSettle();
    expect(sent.last.method, 'DELETE');
    expect(session.user!.avatarVersion, isNull);
  });
}
