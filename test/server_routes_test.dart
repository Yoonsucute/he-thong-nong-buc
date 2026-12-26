import 'dart:async';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:he_thong_nong_buc/services/api_service.dart';
import 'package:he_thong_nong_buc/services/server_routes.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const _a = 'a.test', _b = 'b.test';

/// Mạng giả có hai đường, mỗi đường một trạng thái:
/// ok | down | blocked | slow (máy chủ tính lâu) | hang (không trả lời).
class _Net {
  final state = {_a: 'ok', _b: 'ok'};
  final calls = <String>[];
  var now = DateTime(2026, 12, 26);

  late final routes = ServerRoutes(
    routes: const ['https://$_a', 'https://$_b'],
    newClient: client,
    now: () => now,
    slowAfter: const Duration(milliseconds: 40),
    probeTimeout: const Duration(milliseconds: 40),
  );
  late final api = RouteClient(inner: client(), routes: routes);

  http.Client client() => MockClient((r) async {
    final probe = r.url.path == '/api/assistant/status';
    if (!probe) calls.add('${r.method} ${r.url.host} ${r.body}'.trim());
    switch (state[r.url.host]) {
      case 'down':
        throw const SocketException('mất mạng');
      case 'blocked':
        return http.Response(
          '<html>',
          403,
          headers: {'ngrok-error-code': 'ERR_NGROK_725'},
        );
      case 'hang':
        await Completer<void>().future;
      case 'slow' when !probe:
        await Future<void>.delayed(const Duration(milliseconds: 120));
    }
    return http.Response('{"host":"${r.url.host}"}', 200);
  });

  Future<String> get() async =>
      (await api.get(Uri.parse('https://$_a/api/devices?x=1'))).body;
}

void main() {
  test('Bình thường đi đường chính, địa chỉ khác không bị đổi', () async {
    final net = _Net();
    expect(await net.get(), contains(_a));
    expect(net.routes.resolve('http://192.168.1.24:5000'), contains('192.168'));
    await net.api.get(Uri.parse('https://khac.test/x'));
    expect(net.calls, ['GET $_a', 'GET khac.test']);
  });

  for (final broken in ['down', 'blocked', 'hang']) {
    test('Đường chính $broken: tự sang đường phụ và ở lại đó', () async {
      final net = _Net()..state[_a] = broken;
      expect(await net.get(), contains(_b));
      expect(net.routes.active, 'https://$_b');
      net.calls.clear();
      expect(await net.get(), contains(_b));
      expect(net.calls, ['GET $_b']);
    });

    test(
      'Đang ở đường phụ mà đường phụ $broken: quay về đường chính',
      () async {
        final net = _Net()..state[_a] = 'down';
        await net.get();
        net.state
          ..[_a] = 'ok'
          ..[_b] = broken;
        expect(await net.get(), contains(_a));
        expect(net.routes.active, 'https://$_a');
      },
    );
  }

  test('Máy chủ chỉ trả lời chậm: chờ tiếp, không đổi đường', () async {
    final net = _Net()..state[_a] = 'slow';
    expect(await net.get(), contains(_a));
    expect(net.calls, ['GET $_a']);
  });

  test('Cả hai đường đứt: báo lỗi, có lại đường nào thì dùng được', () async {
    final net = _Net()
      ..state[_a] = 'down'
      ..state[_b] = 'blocked';
    await expectLater(net.get(), throwsA(isA<SocketException>()));
    net.state[_b] = 'ok';
    expect(await net.get(), contains(_b));
  });

  test('Sau 5 phút tự trở về đường chính khi đã chạy lại', () async {
    final net = _Net()..state[_a] = 'down';
    await net.get();
    net.state[_a] = 'ok';
    net.now = net.now.add(const Duration(minutes: 6));
    await net.get();
    await Future<void>.delayed(const Duration(milliseconds: 20));
    expect(net.routes.active, 'https://$_a');
  });

  test('Gửi dữ liệu: chọn đường sống trước, chỉ gửi đúng một lần', () async {
    final net = _Net()..state[_a] = 'down';
    final uri = Uri.parse('https://$_a/api/account/register');
    final resp = await net.api.post(uri, body: 'x');
    expect(resp.body, contains(_b));
    expect(net.calls, ['POST $_b x']);
  });

  test('Gửi dữ liệu mà đứt giữa chừng: không tự gửi lại', () async {
    final net = _Net();
    await net.get();
    net.calls.clear();
    net.state[_a] = 'down';
    final uri = Uri.parse('https://$_a/api/account/register');
    await expectLater(net.api.post(uri, body: 'x'), throwsA(anything));
    expect(net.calls, ['POST $_a x']);
    // Bấm lại thì đi đường còn sống.
    await Future<void>.delayed(const Duration(milliseconds: 20));
    expect((await net.api.post(uri, body: 'x')).body, contains(_b));
  });

  test('Ngrok chặn trước khi tới máy chủ: gửi lại được đường kia', () async {
    final net = _Net();
    await net.get();
    net.state[_a] = 'blocked';
    final uri = Uri.parse('https://$_a/api/account/login');
    expect((await net.api.post(uri, body: 'x')).body, contains(_b));
  });

  test('App dùng Tailscale trước, ngrok dự phòng', () {
    expect(ServerRoutes.shared.routes, [
      ServerRoutes.tailscale,
      ServerRoutes.ngrok,
    ]);
    final api = ApiService(baseUrl: ServerRoutes.ngrok);
    expect(api.baseUrl, ServerRoutes.tailscale);
    api.close();
    final lan = ApiService(baseUrl: 'http://192.168.1.24:5000');
    expect(lan.baseUrl, 'http://192.168.1.24:5000');
    lan.close();
  });
}
