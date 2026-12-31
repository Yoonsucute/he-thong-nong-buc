import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/services/background_alerts.dart';
import 'package:he_thong_nong_buc/theme/app_theme.dart';
import 'package:he_thong_nong_buc/widgets/settings_panel.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  testWidgets('Cài đặt có nút Cần hỗ trợ, gửi yêu cầu tới /api/support', (
    tester,
  ) async {
    final sent = <Map<String, dynamic>>[];
    final api = ApiService(
      baseUrl: 'http://support.test',
      client: MockClient((request) async {
        if (request.url.path == '/api/support') {
          sent.add(jsonDecode(request.body) as Map<String, dynamic>);
          return http.Response(
            jsonEncode({'id': 1, 'status': 'Mới'}),
            201,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }
        return http.Response('{}', 404);
      }),
    );
    tester.view.physicalSize = const Size(1080, 4000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: Scaffold(
          body: SingleChildScrollView(
            child: SettingsPanel(
              serverUrl: 'http://support.test',
              onOpenServerSettings: () {},
              api: api,
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    final button = find.byKey(const ValueKey('settings-support'));
    expect(button, findsOneWidget);
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('support-dialog')), findsOneWidget);

    // Mô tả trống thì không gửi.
    await tester.tap(find.byKey(const ValueKey('support-submit-btn')));
    await tester.pumpAndSettle();
    expect(find.text('Vui lòng nhập mô tả.'), findsOneWidget);
    expect(sent, isEmpty);

    await tester.enterText(
      find.byKey(const ValueKey('support-description')),
      'Không nhận được cảnh báo',
    );
    await tester.tap(find.byKey(const ValueKey('support-submit-btn')));
    await tester.pumpAndSettle();

    expect(sent, [
      {'category': 'Lỗi app', 'description': 'Không nhận được cảnh báo'},
    ]);
    expect(find.byKey(const ValueKey('support-dialog')), findsNothing);
    expect(
      find.text('Đã gửi yêu cầu hỗ trợ. Quản trị viên sẽ sớm phản hồi!'),
      findsOneWidget,
    );
  });

  testWidgets('Cài đặt không còn dòng Kết nối máy chủ', (
    tester,
  ) async {
    var opened = 0;
    tester.view.physicalSize = const Size(1080, 4000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: Scaffold(
          body: SingleChildScrollView(
            child: SettingsPanel(
              serverUrl: 'https://vi-du.ngrok-free.dev',
              onOpenServerSettings: () => opened++,
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byKey(const ValueKey('settings-server')), findsNothing);
    expect(find.text('https://vi-du.ngrok-free.dev'), findsNothing);
    expect(opened, 0);
  });

  test('Nhận ra địa chỉ Wi-Fi nhà để không dùng khi ở xa', () {
    expect(BackgroundAlerts.isLanAddress('http://192.168.1.24:5000'), isTrue);
    expect(BackgroundAlerts.isLanAddress('http://10.0.2.2:5000'), isTrue);
    expect(BackgroundAlerts.isLanAddress('http://172.20.0.5:5000'), isTrue);
    expect(BackgroundAlerts.isLanAddress(ApiService.publicUrl), isFalse);
  });

  test('Nâng cấp từ b14: bỏ link ngrok đã lưu, giữ địa chỉ tự nhập', () async {
    SharedPreferences.setMockInitialValues({
      BackgroundAlerts.serverUrlKey:
          'https://epiphloedal-lovably-charise.ngrok-free.dev',
    });
    expect(await BackgroundAlerts.savedServerUrl(), isNull);
    await BackgroundAlerts.saveServerUrl(ApiService.publicUrl);
    expect(await BackgroundAlerts.savedServerUrl(), ApiService.publicUrl);
    await BackgroundAlerts.saveServerUrl('http://192.168.1.24:5000');
    expect(
      await BackgroundAlerts.savedServerUrl(),
      'http://192.168.1.24:5000',
    );
  });
}
