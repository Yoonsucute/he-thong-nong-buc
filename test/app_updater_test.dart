import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/services/app_updater.dart';
import 'package:he_thong_nong_buc/theme/app_theme.dart';
import 'package:he_thong_nong_buc/widgets/update_dialog.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  group('AppUpdater version comparison & check', () {
    test('web build version comes from version.json', () async {
      Future<InstalledAppVersion?> read(String body, [int status = 200]) =>
          AppUpdater.webVersion(
            base: Uri.parse('http://app.test/?api=http://x.test'),
            client: MockClient((request) async {
              expect(request.url.toString(), 'http://app.test/version.json');
              return http.Response(body, status);
            }),
          );
      final version = await read('{"version":"1.0.6","build_number":"14"}');
      expect(version?.version, '1.0.6');
      expect(version?.build, 14);
      expect(await read('<html>'), isNull);
      expect(await read('{}'), isNull);
      expect(await read('', 404), isNull);
    });

    test('isNewer compares build number first then semantic version', () {
      const local = InstalledAppVersion(version: '1.0.0', build: 1);
      const newerBuild = AppReleaseInfo(
        version: '1.0.0',
        build: 2,
        filename: 'a.apk',
        sizeBytes: 100,
        sha256: 'abc',
        changelog: '',
        mandatory: false,
        downloadPath: '/api/app/download',
      );
      const sameBuild = AppReleaseInfo(
        version: '1.0.0',
        build: 1,
        filename: 'a.apk',
        sizeBytes: 100,
        sha256: 'abc',
        changelog: '',
        mandatory: false,
        downloadPath: '/api/app/download',
      );
      const newerSemver = AppReleaseInfo(
        version: '1.1.0',
        build: 1,
        filename: 'a.apk',
        sizeBytes: 100,
        sha256: 'abc',
        changelog: '',
        mandatory: false,
        downloadPath: '/api/app/download',
      );

      expect(AppUpdater.isNewer(newerBuild, local), isTrue);
      expect(AppUpdater.isNewer(sameBuild, local), isFalse);
      expect(AppUpdater.isNewer(newerSemver, local), isTrue);
    });

    test('check() returns release when server build is higher', () async {
      final client = MockClient((req) async {
        expect(req.url.path, '/api/app/version');
        return http.Response(
          jsonEncode({
            'available': true,
            'version': '1.0.2',
            'build': 2,
            'filename': 'heatwatch-1.0.2-b2.apk',
            'size_bytes': 12000000,
            'sha256': 'deadbeef',
            'changelog': 'Cập nhật giao diện bản đồ',
            'mandatory': false,
            'download_url': '/api/app/download',
          }),
          200,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      });
      final api = ApiService(baseUrl: 'http://127.0.0.1:5000', client: client);
      final res = await AppUpdater.check(api, client: client);
      expect(res.update, isNotNull);
      expect(res.update!.version, '1.0.2');
      expect(res.update!.build, 2);
      api.close();
    });
  });

  group('AppUpdateScreen', () {
    testWidgets(
      'shows changelog, downloads with progress, and triggers install',
      (tester) async {
        var installedPath = '';
        var installedSha = '';
        const release = AppReleaseInfo(
          version: '1.0.2',
          build: 2,
          filename: 'heatwatch-1.0.2-b2.apk',
          sizeBytes: 10 * 1024 * 1024,
          sha256: 'abc123',
          changelog: 'Sửa lỗi và cải thiện dẫn đường.',
          mandatory: false,
          downloadPath: '/api/app/download',
        );

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.dark(),
            home: Scaffold(
              body: AppUpdateScreen(
                api: ApiService(baseUrl: 'http://127.0.0.1:5000'),
                current: const InstalledAppVersion(version: '1.0.0', build: 1),
                release: release,
                onDownload: (onProgress) async {
                  onProgress(5 * 1024 * 1024, 10 * 1024 * 1024);
                  return '/cache/updates/heatwatch-1.0.2-b2.apk';
                },
                onInstall: (path, sha) async {
                  installedPath = path;
                  installedSha = sha;
                  return const InstallResult(status: 'launched');
                },
              ),
            ),
          ),
        );

        expect(find.text('Đã có bản cập nhật mới'), findsOneWidget);
        expect(find.text('v1.0.2 (2)'), findsOneWidget);
        expect(find.text('Sửa lỗi và cải thiện dẫn đường.'), findsOneWidget);

        await tester.tap(find.byKey(const ValueKey('app-update-start')));
        await tester.pumpAndSettle();

        expect(installedPath, '/cache/updates/heatwatch-1.0.2-b2.apk');
        expect(installedSha, 'abc123');
        expect(
          find.byKey(const ValueKey('app-update-install')),
          findsOneWidget,
        );
      },
    );

    Widget gate(AppReleaseInfo? update) => MaterialApp(
      theme: AppTheme.dark(),
      builder: (_, child) => UpdateGate(
        api: ApiService(baseUrl: 'http://127.0.0.1:5000'),
        check: () async => (
          current: const InstalledAppVersion(version: '1.0.0', build: 1),
          update: update,
        ),
        child: child!,
      ),
      home: const Scaffold(body: Text('Trong app')),
    );

    testWidgets('a new version blocks the app with no way to skip', (
      tester,
    ) async {
      await tester.pumpWidget(
        gate(
          const AppReleaseInfo(
            version: '1.0.7',
            build: 12,
            filename: 'a.apk',
            sizeBytes: 1,
            sha256: 'x',
            changelog: '',
            // Máy chủ không đánh dấu bắt buộc thì app vẫn bắt cập nhật.
            mandatory: false,
            downloadPath: '/api/app/download',
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('app-update-screen')), findsOneWidget);
      expect(find.byKey(const ValueKey('app-update-start')), findsOneWidget);
      expect(find.text('Để sau'), findsNothing);
      expect(find.text('Trong app'), findsNothing);
      await tester.binding.handlePopRoute();
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('app-update-screen')), findsOneWidget);
    });

    testWidgets('no new version goes straight into the app', (tester) async {
      await tester.pumpWidget(gate(null));
      await tester.pumpAndSettle();
      expect(find.text('Trong app'), findsOneWidget);
      expect(find.byKey(const ValueKey('app-update-screen')), findsNothing);
    });
  });
}
