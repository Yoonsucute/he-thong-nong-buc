import 'dart:async';

import 'package:http/http.dart' as http;

/// Hai đường công khai cùng dẫn tới một máy chủ HeatWatch. Đường đang dùng bị
/// đứt (hết băng thông, mất dịch vụ) thì app tự chuyển sang đường kia.
class ServerRoutes {
  ServerRoutes({
    this.routes = const [tailscale, ngrok],
    http.Client Function()? newClient,
    DateTime Function()? now,
    this.slowAfter = const Duration(seconds: 4),
    this.probeTimeout = const Duration(seconds: 4),
  }) : _newClient = newClient ?? http.Client.new,
       _now = now ?? DateTime.now,
       _active = routes.first;

  /// Đường chính: không bị khóa theo hạn mức 1 GB/tháng như ngrok miễn phí.
  /// (ROUTE_MAIN/ROUTE_BACKUP chỉ dùng khi build bản thử ngắt đường.)
  static const tailscale = String.fromEnvironment(
    'ROUTE_MAIN',
    defaultValue: 'https://heatwatch.tail74c864.ts.net',
  );
  static const ngrok = String.fromEnvironment(
    'ROUTE_BACKUP',
    defaultValue: 'https://epiphloedal-lovably-charise.ngrok-free.dev',
  );

  /// Dùng chung cho cả app để mọi chức năng cùng đi một đường.
  static final shared = ServerRoutes();

  /// Đang chạy đường phụ thì cứ bấy lâu lại thử về đường chính.
  static const _retryPrimary = Duration(minutes: 5);

  /// Vừa có trả lời trong khoảng này thì coi như đường còn tốt.
  static const _fresh = Duration(seconds: 30);

  final List<String> routes;
  final Duration slowAfter, probeTimeout;
  final http.Client Function() _newClient;
  final DateTime Function() _now;

  String _active;
  DateTime? _okAt, _leftPrimaryAt;
  Future<bool>? _picking;

  String get active => _active;

  bool contains(String url) {
    final host = Uri.tryParse(url.trim())?.host ?? '';
    return host.isNotEmpty && routes.any((r) => Uri.parse(r).host == host);
  }

  /// Địa chỉ thật để gọi: một trong hai đường công khai thì trả đường đang
  /// dùng, địa chỉ khác (Wi-Fi nhà, máy ảo) giữ nguyên.
  String resolve(String url) => contains(url) ? _active : url;

  /// Hai địa chỉ có cùng là một máy chủ không.
  bool same(String a, String b) => a == b || (contains(a) && contains(b));

  Uri _on(String route, Uri uri) {
    final base = Uri.parse(route);
    return uri.replace(
      scheme: base.scheme,
      host: base.host,
      port: base.hasPort ? base.port : null,
    );
  }

  void _use(String route) {
    if (route == _active) return;
    _active = route;
    _okAt = null;
    _leftPrimaryAt = route == routes.first ? null : _now();
  }

  void _worked(String route) {
    if (route == _active) _okAt = _now();
  }

  /// Lỗi do chính ngrok trả (hết hạn mức, đường hầm tắt): yêu cầu chưa tới máy
  /// chủ nên gửi lại đường khác không bị làm hai lần.
  static bool _blocked(http.BaseResponse r) =>
      r.headers.containsKey('ngrok-error-code');

  Future<bool> _probe(String route) async {
    final client = _newClient();
    try {
      final resp = await client
          .get(
            Uri.parse('$route/api/assistant/status'),
            headers: const {'ngrok-skip-browser-warning': 'true'},
          )
          .timeout(probeTimeout);
      return resp.statusCode == 200 &&
          !_blocked(resp) &&
          resp.body.trimLeft().startsWith('{');
    } catch (_) {
      return false;
    } finally {
      client.close();
    }
  }

  /// Hỏi cả hai đường cùng lúc rồi chọn: ưu tiên đường đang dùng nếu còn sống.
  /// Trả về false khi không đường nào vào được (giữ nguyên đường đang dùng).
  Future<bool> pick() => _picking ??= _pick().whenComplete(() {
    _picking = null;
  });

  Future<bool> _pick() async {
    final order = [_active, ...routes.where((r) => r != _active)];
    final probes = [for (final r in order) _probe(r)];
    for (var i = 0; i < order.length; i++) {
      if (await probes[i]) {
        _use(order[i]);
        _okAt = _now();
        return true;
      }
    }
    return false;
  }

  void _maybeReturnToPrimary() {
    final left = _leftPrimaryAt;
    if (left == null || _now().difference(left) < _retryPrimary) return;
    _leftPrimaryAt = _now();
    unawaited(
      _probe(routes.first).then((ok) {
        if (ok) _use(routes.first);
      }),
    );
  }
}

/// Bộ gọi mạng của app: yêu cầu tới máy chủ công khai được gửi qua đường đang
/// chạy, đứt thì tự thử đường kia. Yêu cầu tới địa chỉ khác đi thẳng.
class RouteClient extends http.BaseClient {
  RouteClient({http.Client? inner, ServerRoutes? routes})
    : _inner = inner ?? http.Client(),
      _routes = routes ?? ServerRoutes.shared;

  final http.Client _inner;
  final ServerRoutes _routes;

  @override
  void close() => _inner.close();

  http.Request _copy(http.Request r, String route) =>
      http.Request(r.method, _routes._on(route, r.url))
        ..headers.addAll(r.headers)
        ..followRedirects = r.followRedirects
        ..maxRedirects = r.maxRedirects
        ..persistentConnection = r.persistentConnection
        ..bodyBytes = r.bodyBytes;

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    if (request is! http.Request || !_routes.contains('${request.url}')) {
      return _inner.send(request);
    }
    _routes._maybeReturnToPrimary();
    return request.method == 'GET' || request.method == 'HEAD'
        ? _read(request)
        : _write(request);
  }

  Future<http.StreamedResponse> _sendOn(http.Request r, String route) async {
    final resp = await _inner.send(_copy(r, route));
    if (!ServerRoutes._blocked(resp)) _routes._worked(route);
    return resp;
  }

  /// Chỉ đọc dữ liệu nên gửi lại thoải mái.
  Future<http.StreamedResponse> _read(http.Request request) async {
    final first = _routes.active;
    final pending = _sendOn(request, first);
    http.StreamedResponse? resp;
    try {
      resp = await pending.timeout(_routes.slowAfter);
      if (!ServerRoutes._blocked(resp)) return resp;
    } on TimeoutException {
      // Chậm có thể chỉ do máy chủ đang tính: đường còn sống thì chờ tiếp.
      await _routes.pick();
      if (_routes.active == first) return pending;
      pending.ignore();
      return _sendOn(request, _routes.active);
    } catch (_) {
      if (!await _switchFrom(first)) rethrow;
      return _sendOn(request, _routes.active);
    }
    if (!await _switchFrom(first)) return resp;
    unawaited(resp.stream.drain<void>().catchError((Object _) {}));
    return _sendOn(request, _routes.active);
  }

  /// Đăng ký, gửi mã...: không gửi lại khi không chắc máy chủ đã nhận chưa, mà
  /// thử đường trước khi gửi.
  Future<http.StreamedResponse> _write(http.Request request) async {
    final okAt = _routes._okAt;
    if (okAt == null || _routes._now().difference(okAt) > ServerRoutes._fresh) {
      await _routes.pick();
    }
    final first = _routes.active;
    final http.StreamedResponse resp;
    try {
      resp = await _sendOn(request, first);
    } catch (_) {
      // Lần bấm sau sẽ đi đường còn sống.
      unawaited(_routes.pick());
      rethrow;
    }
    if (!ServerRoutes._blocked(resp) || !await _switchFrom(first)) return resp;
    unawaited(resp.stream.drain<void>().catchError((Object _) {}));
    return _sendOn(request, _routes.active);
  }

  /// [route] vừa hỏng: có đường khác dùng được không.
  Future<bool> _switchFrom(String route) async {
    if (_routes.active != route) return true; // Yêu cầu khác đã chuyển rồi.
    return await _routes.pick() && _routes.active != route;
  }
}
