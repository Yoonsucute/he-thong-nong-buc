import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/services/app_updater_io.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('plugins.flutter.io/path_provider');
  final messenger =
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
  final apk = List<int>.generate(1000, (i) => i % 251);
  late Directory cache;
  late List<String?> ranges;

  setUp(() async {
    cache = await Directory.systemTemp.createTemp('hw_update');
    ranges = [];
    messenger.setMockMethodCallHandler(channel, (_) async => cache.path);
  });
  tearDown(() async {
    messenger.setMockMethodCallHandler(channel, null);
    await cache.delete(recursive: true);
  });

  /// Máy chủ ngắt kết nối sau [cut] byte mỗi lần.
  http.Client server(int cut, {bool ranged = true}) =>
      MockClient.streaming((request, _) async {
        final range = request.headers['Range'];
        ranges.add(range);
        final from = ranged && range != null
            ? int.parse(range.substring(6, range.length - 1))
            : 0;
        final end = (from + cut).clamp(0, apk.length);
        return http.StreamedResponse(
          Stream.value(apk.sublist(from, end)),
          ranged && range != null ? 206 : 200,
        );
      });

  Future<String> download(http.Client client, {int size = 1000}) =>
      downloadApkToCache(
        'http://localhost/api/app/download',
        'heatwatch-1.0.6-b13.apk',
        onProgress: (_, _) {},
        reuseSize: size,
        client: client,
        retryDelay: Duration.zero,
      );

  test('a dropped connection continues from the missing bytes', () async {
    final path = await download(server(991));
    expect(await File(path).readAsBytes(), apk);
    expect(ranges, [null, 'bytes=991-']);
  });

  test('a finished file is reused without the network', () async {
    await download(server(1000));
    await download(server(1000));
    expect(ranges, [null]);
  });

  test('server without range support restarts instead of corrupting', () async {
    await download(
      server(400),
    ).then((p) => File(p).writeAsBytes(apk.sublist(0, 400)));
    final path = await download(server(1000, ranged: false));
    expect(await File(path).readAsBytes(), apk);
  });

  test(
    'no progress at all reports an error but keeps the partial file',
    () async {
      final dir = Directory('${cache.path}${Platform.pathSeparator}updates')
        ..createSync();
      final part = File(
        '${dir.path}${Platform.pathSeparator}heatwatch-1.0.6-b13.apk',
      )..writeAsBytesSync(apk.sublist(0, 600));
      await expectLater(download(server(0)), throwsA(isA<HttpException>()));
      expect(part.lengthSync(), 600);
    },
  );
}
