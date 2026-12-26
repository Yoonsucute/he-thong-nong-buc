import 'dart:async';
import 'dart:convert';

import 'package:flutter/widgets.dart' show ImageProvider, NetworkImage;
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import '../models/account.dart';
import '../models/assistant.dart';
import '../models/sensor.dart';
import '../models/rain_route.dart';
import '../models/notify.dart';
import '../models/weather.dart';
import 'package:latlong2/latlong.dart';
import 'server_routes.dart';

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode, this.code});
  final String message;

  /// Mã lỗi máy chủ (ví dụ "weather_unavailable": không có trạm gần đó).
  final String? code;

  /// Mã HTTP khi máy chủ trả lỗi (null nếu mất kết nối).
  final int? statusCode;
  @override
  String toString() => message;
}

class ApiService {
  ApiService({String? baseUrl, http.Client? client})
    : configuredUrl = normalizeUrl(baseUrl ?? defaultBaseUrl),
      _client = client ?? RouteClient();

  static String get defaultBaseUrl {
    const configured = String.fromEnvironment('API_BASE_URL');
    if (configured.isNotEmpty) return configured;
    if (kIsWeb) {
      final fromQuery = Uri.base.queryParameters['api']?.trim() ?? '';
      if (fromQuery.isNotEmpty) {
        try {
          return normalizeUrl(fromQuery);
        } on ApiException {
          // Bỏ qua tham số không hợp lệ, dùng mặc định bên dưới.
        }
      }
    }
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      // Điện thoại mang đi khắp nơi: bản phát hành luôn vào máy chủ qua link
      // công khai cố định, không phụ thuộc Wi-Fi nhà.
      if (kReleaseMode) return publicUrl;
      return 'http://10.0.2.2:5000';
    }
    return 'http://127.0.0.1:5000';
  }

  /// Địa chỉ dự phòng khi không vào được [defaultBaseUrl] (ví dụ điện thoại
  /// không cùng Wi-Fi với máy tính thì dùng link công khai).
  static String get fallbackBaseUrl =>
      const String.fromEnvironment('API_FALLBACK_URL');

  /// Link công khai chính (Tailscale Funnel). Đứt thì [ServerRoutes] tự chuyển
  /// sang ngrok.
  static const publicUrl = ServerRoutes.tailscale;

  /// Link ngrok là link chính đến bản b14, nay chỉ là đường dự phòng. Máy nâng
  /// cấp từ bản cũ còn lưu link này nên phải bỏ qua để dùng đường chính.
  static bool isRetiredUrl(String url) =>
      Uri.tryParse(url.trim())?.host == Uri.parse(ServerRoutes.ngrok).host;

  /// Máy chủ ở [url] có trả lời trong [timeout] không.
  static Future<bool> reachable(
    String url, {
    Duration timeout = const Duration(milliseconds: 1500),
  }) async {
    final client = RouteClient();
    try {
      final resp = await client
          .get(
            Uri.parse('${normalizeUrl(url)}/api/assistant/status'),
            headers: const {'ngrok-skip-browser-warning': 'true'},
          )
          .timeout(timeout);
      return resp.statusCode == 200;
    } catch (_) {
      return false;
    } finally {
      client.close();
    }
  }

  static String normalizeUrl(String value) {
    final clean = value.trim().replaceFirst(RegExp(r'/+$'), '');
    final uri = Uri.tryParse(clean);
    if (uri == null ||
        !['http', 'https'].contains(uri.scheme) ||
        uri.host.isEmpty ||
        uri.hasQuery ||
        uri.hasFragment ||
        uri.userInfo.isNotEmpty ||
        (uri.path.isNotEmpty && uri.path != '/')) {
      throw const ApiException(
        'Nhập địa chỉ máy chủ, ví dụ http://192.168.1.10:5000',
      );
    }
    return clean;
  }

  /// Địa chỉ máy chủ đã chọn, không đổi khi chuyển đường.
  final String configuredUrl;

  /// Địa chỉ đang thực sự dùng (đổi khi chuyển giữa hai đường công khai).
  String get baseUrl => ServerRoutes.shared.resolve(configuredUrl);
  final http.Client _client;
  void close() => _client.close();

  /// Token đăng nhập gửi kèm (chỉ các API tài khoản và Telegram/Zalo cần).
  static Map<String, String> _auth(String? token) => {
    'ngrok-skip-browser-warning': 'true',
    if (token != null) 'Authorization': 'Bearer $token',
  };

  Future<dynamic> _get(
    String path, [
    Map<String, String>? query,
    Duration timeout = const Duration(seconds: 12),
    String? token,
  ]) async {
    try {
      final response = await _client
          .get(
            Uri.parse('$baseUrl$path').replace(queryParameters: query),
            headers: _auth(token),
          )
          .timeout(timeout);
      dynamic body;
      try {
        body = jsonDecode(utf8.decode(response.bodyBytes));
      } on FormatException {
        throw const ApiException('Máy chủ trả về dữ liệu không hợp lệ.');
      }
      if (response.statusCode < 200 || response.statusCode >= 300) {
        throw ApiException(
          body is Map
              ? '${body['error'] ?? 'Không thể tải dữ liệu.'}'
              : 'Máy chủ trả về lỗi ${response.statusCode}.',
          statusCode: response.statusCode,
          code: body is Map && body['code'] is String
              ? body['code'] as String
              : null,
        );
      }
      return body;
    } on ApiException {
      rethrow;
    } on TimeoutException {
      // Máy chủ vẫn chạy nhưng trả lời chậm: đừng bảo người dùng kiểm tra Wi-Fi.
      throw const ApiException(
        'Máy chủ phản hồi quá lâu. Vui lòng thử lại sau ít phút.',
      );
    } catch (_) {
      throw const ApiException(
        'Không kết nối được máy chủ. Kiểm tra địa chỉ và mạng Wi-Fi.',
      );
    }
  }

  Future<List<Station>> devices() async {
    final data = await _get('/api/devices');
    if (data is! List) {
      throw const ApiException('Danh sách điểm đo không hợp lệ.');
    }
    return data
        .map((e) => Station.fromJson(Map<String, dynamic>.from(e as Map)))
        .where((e) => e.enabled)
        .toList();
  }

  /// Thời gian chờ /api/weather và /api/environment (máy chủ đọc số đo trạm
  /// trong MySQL, không gọi dịch vụ thời tiết bên ngoài).
  static const weatherTimeout = Duration(seconds: 30);

  Future<LocalWeather> weather(LatLng point) async {
    final latitude = point.latitude.toStringAsFixed(2);
    final longitude = point.longitude.toStringAsFixed(2);
    final data = await _get('/api/weather', {
      'point': '$latitude,$longitude',
    }, weatherTimeout);
    try {
      return LocalWeather.fromJson(data as Map<String, dynamic>);
    } catch (_) {
      throw const ApiException('Dữ liệu thời tiết không hợp lệ.');
    }
  }

  Future<Map<String, dynamic>> environment(
    LatLng point, {
    double? heatIndex,
  }) async {
    final latitude = point.latitude.toStringAsFixed(2);
    final longitude = point.longitude.toStringAsFixed(2);
    // Cảnh báo nóng bức là cảnh báo chung cho mọi người.
    final query = <String, String>{'point': '$latitude,$longitude'};
    if (heatIndex != null) {
      query['heat_index'] = heatIndex.toStringAsFixed(1);
    }
    final data = await _get('/api/environment', query, weatherTimeout);
    if (data is! Map) {
      throw const ApiException('Dữ liệu môi trường không hợp lệ.');
    }
    return Map<String, dynamic>.from(data);
  }

  Future<List<Map<String, dynamic>>> geocode(
    String query, {
    LatLng? near,
  }) async {
    final data = await _get('/api/rain-route/geocode', {
      'q': query,
      if (near != null) 'near': '${near.latitude},${near.longitude}',
    });
    if (data is! Map || data['results'] is! List) {
      throw const ApiException('Không đọc được địa chỉ.');
    }
    return (data['results'] as List)
        .map((r) => Map<String, dynamic>.from(r as Map))
        .toList();
  }

  Future<RainPlan> rainRoute(
    LatLng start,
    LatLng end,
    String vehicle,
    DateTime? departure,
  ) async {
    final data = await _get('/api/rain-route', {
      'start': '${start.latitude},${start.longitude}',
      'end': '${end.latitude},${end.longitude}',
      'vehicle': vehicle,
      'departure': departure?.toUtc().toIso8601String() ?? 'now',
    }, const Duration(seconds: 80));
    try {
      final plan = RainPlan(Map<String, dynamic>.from(data as Map));
      if (plan.routes.isEmpty ||
          !plan.routes.any((r) => r.id == plan.shortestId) ||
          plan.routes.any(
            (r) =>
                r.geometry.length < 2 ||
                r.segments.any(
                  (s) =>
                      s.start < 0 ||
                      s.end <= s.start ||
                      s.end >= r.geometry.length,
                ),
          )) {
        throw const FormatException();
      }
      return plan;
    } catch (_) {
      throw const ApiException('Dữ liệu tuyến đường không hợp lệ.');
    }
  }

  Future<List<Reading>> history(String id, {int hours = 24}) async {
    final now = DateTime.now().toUtc();
    final data = await _get('/api/sensor/history', {
      'device_id': id,
      'limit': '200',
      'start': now.subtract(Duration(hours: hours)).toIso8601String(),
      'end': now.toIso8601String(),
    });
    if (data is! List) throw const ApiException('Lịch sử đo không hợp lệ.');
    final rows = data
        .map((e) => Reading.fromJson(Map<String, dynamic>.from(e as Map)))
        .toList();
    rows.sort(
      (a, b) => (a.createdAt ?? DateTime(1970)).compareTo(
        b.createdAt ?? DateTime(1970),
      ),
    );
    return rows;
  }

  Future<Forecast> forecast(String id) async {
    final data = await _get('/api/sensor/forecast', {'device_id': id});
    if (data is! Map || data['forecast_next_5_hours'] is! List) {
      throw const ApiException('Kết quả dự báo không hợp lệ.');
    }
    final values = data['forecast_next_5_hours'] as List;
    if (values.length != 5 || values.any((e) => number(e) == null)) {
      throw const ApiException('Máy chủ chưa trả về đủ 5 giờ dự báo hợp lệ.');
    }
    return Forecast.fromJson(Map<String, dynamic>.from(data));
  }

  Future<List<Reading>> alerts() async {
    final data = await _get('/api/alerts', {'limit': '100'});
    if (data is! List) {
      throw const ApiException('Danh sách cảnh báo không hợp lệ.');
    }
    return data
        .map((e) => Reading.fromJson(Map<String, dynamic>.from(e as Map)))
        .toList();
  }

  /// Địa chỉ file âm thanh câu [text] do máy chủ đọc bằng giọng nữ tiếng
  /// [language] ('vi'/'en'): dùng khi trình duyệt không có giọng tiếng Việt.
  String voiceUrl(String text, String language) => Uri.parse(
    '$baseUrl/api/tts',
  ).replace(queryParameters: {'text': text, 'lang': language}).toString();

  /// Địa chỉ gửi âm thanh micro trực tiếp lên máy chủ để nhận dạng tiếng Việt
  /// khi điện thoại không có Google Speech Services (ví dụ ROM Xiaomi nội địa).
  String sttUrl() => '$baseUrl/api/stt';

  /// Gửi câu nói đã nhận dạng cho trợ lý; máy chủ trả về một thao tác.
  Future<AssistantCommand> assistant(
    String text, {
    Map<String, dynamic>? context,
    String? session,
  }) async {
    dynamic body;
    int status;
    try {
      final response = await _client
          .post(
            Uri.parse('$baseUrl/api/assistant'),
            headers: const {
              'Content-Type': 'application/json',
              'ngrok-skip-browser-warning': 'true',
            },
            body: jsonEncode({
              'text': text,
              'context': ?context,
              'session': ?session,
            }),
          )
          .timeout(const Duration(seconds: 30));
      status = response.statusCode;
      body = jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      throw const ApiException('Máy chủ trả về dữ liệu không hợp lệ.');
    } catch (_) {
      throw const ApiException(
        'Không kết nối được máy chủ. Kiểm tra địa chỉ và mạng Wi-Fi.',
      );
    }
    if (status < 200 || status >= 300) {
      throw ApiException(
        body is Map
            ? '${body['error'] ?? 'Trợ lý đang bận.'}'
            : 'Máy chủ trả về lỗi $status.',
        statusCode: status,
      );
    }
    try {
      return AssistantCommand.fromJson(Map<String, dynamic>.from(body as Map));
    } catch (_) {
      throw const ApiException('Trợ lý trả về thao tác không hợp lệ.');
    }
  }

  /// POST/DELETE gửi JSON; lỗi trả về câu báo của máy chủ.
  Future<Map<String, dynamic>> _send(
    String method,
    String path,
    Map<String, dynamic> body, {
    String? token,
  }) async {
    dynamic data;
    int status;
    try {
      final request = http.Request(method, Uri.parse('$baseUrl$path'))
        ..headers['Content-Type'] = 'application/json'
        ..headers.addAll(_auth(token))
        ..body = jsonEncode(body);
      final response = await http.Response.fromStream(
        await _client.send(request).timeout(const Duration(seconds: 20)),
      );
      status = response.statusCode;
      data = jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      throw const ApiException('Máy chủ trả về dữ liệu không hợp lệ.');
    } on TimeoutException {
      throw const ApiException(
        'Máy chủ phản hồi quá lâu. Vui lòng thử lại sau ít phút.',
      );
    } catch (_) {
      throw const ApiException(
        'Không kết nối được máy chủ. Kiểm tra địa chỉ và mạng Wi-Fi.',
      );
    }
    if (status < 200 || status >= 300 || data is! Map) {
      throw ApiException(
        data is Map
            ? '${data['error'] ?? 'Máy chủ trả về lỗi $status.'}'
            : 'Máy chủ trả về lỗi $status.',
        statusCode: status,
        code: data is Map && data['code'] is String
            ? data['code'] as String
            : null,
      );
    }
    return Map<String, dynamic>.from(data);
  }

  // ---------------------------------------------------------------------------
  // Tài khoản (số điện thoại + mật khẩu). Chỉ cần cho cảnh báo qua Telegram/Zalo.
  // ---------------------------------------------------------------------------

  /// Kênh nào máy chủ đã cài bot (không cần đăng nhập).
  Future<List<NotifyChannel>> accountConfig() async {
    final data = await _get('/api/account/config');
    final rows = data is Map ? data['channels'] : null;
    if (rows is! List) {
      throw const ApiException('Máy chủ trả về dữ liệu không hợp lệ.');
    }
    return [
      for (final row in rows)
        if (row is Map) NotifyChannel.fromJson(Map<String, dynamic>.from(row)),
    ];
  }

  AccountAuth _parseAuth(Map<String, dynamic> data) {
    final auth = AccountAuth.tryParse(data);
    if (auth == null) {
      throw const ApiException('Máy chủ trả về dữ liệu không hợp lệ.');
    }
    return auth;
  }

  Future<AccountAuth> register(
    String phone,
    String password,
    String confirm,
  ) async => _parseAuth(
    await _send('POST', '/api/account/register', {
      'phone': phone,
      'password': password,
      'password_confirm': confirm,
    }),
  );

  Future<AccountAuth> registerWithEmail({
    required String fullName,
    required String email,
    required String password,
    required String confirm,
    required bool termsAccepted,
  }) async => _parseAuth(
    await _send('POST', '/api/account/register', {
      'full_name': fullName,
      'email': email,
      'password': password,
      'password_confirm': confirm,
      'terms_accepted': termsAccepted,
    }),
  );

  Future<AccountAuth> login(String phone, String password) async => _parseAuth(
    await _send('POST', '/api/account/login', {
      'phone': phone,
      'password': password,
    }),
  );

  Future<AccountAuth> loginWithEmail(String email, String password) async =>
      _parseAuth(
        await _send('POST', '/api/account/login', {
          'email': email,
          'password': password,
        }),
      );

  Future<AccountAuth> loginWithGoogle(String idToken) async => _parseAuth(
    await _send('POST', '/api/account/google', {'id_token': idToken}),
  );

  Future<String> forgotPasswordEmail(String email) async {
    final data = await _send('POST', '/api/account/forgot', {'email': email});
    return '${data['message'] ?? ''}';
  }

  /// Xin mã 6 số gửi về email đã đăng ký. [wait]: số giây trước khi được gửi
  /// lại; [user] khác null khi email đã xác minh từ trước.
  Future<({bool sent, int wait, AccountUser? user})> sendEmailCode(
    String token,
  ) async {
    final data = await _send(
      'POST',
      '/api/account/email-code',
      const {},
      token: token,
    );
    return (
      sent: data['sent'] == true,
      wait: (data['retry_after'] as num?)?.toInt() ?? 0,
      user: data['verified'] == true ? _userOf(data) : null,
    );
  }

  Future<AccountUser> verifyEmailCode(String token, String code) async =>
      _userOf(
        await _send('POST', '/api/account/verify-email-code', {
          'code': code,
        }, token: token),
      );

  /// Ảnh đại diện của người đang đăng nhập; [version] đổi thì tải ảnh mới.
  ImageProvider avatarImage(String token, String version) => NetworkImage(
    '$baseUrl/api/account/avatar?v=$version',
    headers: _auth(token),
  );

  Future<AccountUser> setAvatar(String token, Uint8List bytes) async => _userOf(
    await _send('POST', '/api/account/avatar', {
      'image': base64Encode(bytes),
    }, token: token),
  );

  Future<AccountUser> removeAvatar(String token) async => _userOf(
    await _send('DELETE', '/api/account/avatar', const {}, token: token),
  );

  AccountUser _userOf(Map<String, dynamic> data) {
    final raw = data['user'];
    final user = raw is Map
        ? AccountUser.tryParse(Map<String, dynamic>.from(raw))
        : null;
    if (user == null) {
      throw const ApiException('Máy chủ trả về dữ liệu không hợp lệ.');
    }
    return user;
  }

  Future<void> logout(String token) =>
      _send('POST', '/api/account/logout', const {}, token: token);

  Future<AccountUser> me(String token) async {
    final data = await _get(
      '/api/account/me',
      null,
      const Duration(seconds: 12),
      token,
    );
    final user = data is Map
        ? AccountUser.tryParse(Map<String, dynamic>.from(data))
        : null;
    if (user == null) {
      throw const ApiException('Máy chủ trả về dữ liệu không hợp lệ.');
    }
    return user;
  }

  /// Đổi mật khẩu: mọi phiên cũ hết hiệu lực, máy chủ trả phiên mới.
  Future<AccountAuth> changePassword(
    String token,
    String current,
    String password,
    String confirm,
  ) async => _parseAuth(
    await _send('POST', '/api/account/password', {
      'current_password': current,
      'new_password': password,
      'new_password_confirm': confirm,
    }, token: token),
  );

  Future<void> deleteAccount(String token, String password) =>
      _send('DELETE', '/api/account', {'password': password}, token: token);

  /// Xin mã đặt lại mật khẩu qua bot đã liên kết; trả câu báo chung của máy chủ.
  Future<String> forgotPassword(String phone) async {
    final data = await _send('POST', '/api/account/forgot', {'phone': phone});
    return '${data['message'] ?? ''}';
  }

  Future<String> resetPassword(
    String phone,
    String code,
    String password,
    String confirm,
  ) async {
    final data = await _send('POST', '/api/account/reset', {
      'phone': phone,
      'code': code,
      'new_password': password,
      'new_password_confirm': confirm,
    });
    return '${data['message'] ?? ''}';
  }

  /// Kênh nhắn cảnh báo (Telegram, Zalo) và tài khoản đã kết nối kênh nào.
  Future<List<NotifyChannel>> notifyChannels(String token) async {
    final data = await _get(
      '/api/notify/channels',
      null,
      const Duration(seconds: 12),
      token,
    );
    final rows = data is Map ? data['channels'] : null;
    if (rows is! List) {
      throw const ApiException('Máy chủ trả về dữ liệu không hợp lệ.');
    }
    return [
      for (final row in rows)
        if (row is Map) NotifyChannel.fromJson(Map<String, dynamic>.from(row)),
    ];
  }

  /// Xin link_token mở bot Telegram (hoặc gửi lại mã nếu resend=true).
  Future<NotifyLink> notifyLink(
    String channel,
    String token, {
    bool resend = false,
  }) async {
    final data = await _send('POST', '/api/notify/link', {
      'channel': channel,
      if (resend) 'resend': true,
    }, token: token);
    final link = NotifyLink.tryParse(data);
    if (link == null) {
      throw const ApiException('Máy chủ trả về dữ liệu không hợp lệ.');
    }
    return link;
  }

  /// Xác nhận mã 6 số nhận từ bot Telegram.
  Future<Map<String, dynamic>> notifyVerify(String code, String token) =>
      _send('POST', '/api/notify/verify', {'code': code}, token: token);

  /// Gửi yêu cầu hỗ trợ từ màn hình Cài đặt.
  Future<Map<String, dynamic>> submitSupport({
    required String category,
    required String description,
    String? token,
  }) => _send('POST', '/api/support', {
    'category': category,
    'description': description,
  }, token: token);

  /// Trạng thái mã: pending, linked, expired, replaced.
  Future<NotifyLinkStatus> notifyLinkStatus(String code, String token) async {
    final data = await _get(
      '/api/notify/link/$code',
      null,
      const Duration(seconds: 12),
      token,
    );
    return NotifyLinkStatus.fromJson(
      data is Map ? Map<String, dynamic>.from(data) : const {},
    );
  }

  Future<void> notifyUnlink(String channel, String token) =>
      _send('DELETE', '/api/notify/link', {'channel': channel}, token: token);

  Future<void> notifyTest(String token) =>
      _send('POST', '/api/notify/test', const {}, token: token);

  /// Luồng Server-Sent Events (SSE) nhận cảnh báo nóng bức trực tiếp từ Flask.
  Stream<Reading> alertStream() {
    final controller = StreamController<Reading>();
    final sseClient = RouteClient();
    StreamSubscription<String>? lineSub;

    () async {
      try {
        final request =
            http.Request('GET', Uri.parse('$baseUrl/api/alerts/stream'))
              ..headers['Accept'] = 'text/event-stream'
              ..headers['Cache-Control'] = 'no-cache';
        final response = await sseClient
            .send(request)
            .timeout(const Duration(seconds: 15));
        if (response.statusCode < 200 || response.statusCode >= 300) {
          throw ApiException('SSE lỗi ${response.statusCode}');
        }
        String currentEvent = '';
        final dataLines = <String>[];
        lineSub = response.stream
            .transform(utf8.decoder)
            .transform(const LineSplitter())
            .listen(
              (line) {
                if (line.isEmpty) {
                  if (currentEvent == 'alert' && dataLines.isNotEmpty) {
                    try {
                      final raw = jsonDecode(dataLines.join('\n'));
                      if (raw is Map) {
                        controller.add(
                          Reading.fromJson(Map<String, dynamic>.from(raw)),
                        );
                      }
                    } catch (_) {}
                  }
                  currentEvent = '';
                  dataLines.clear();
                } else if (line.startsWith('event:')) {
                  currentEvent = line.substring(6).trim();
                } else if (line.startsWith('data:')) {
                  dataLines.add(line.substring(5).trim());
                }
              },
              onError: (Object error, StackTrace st) {
                if (!controller.isClosed) controller.addError(error, st);
              },
              onDone: () {
                if (!controller.isClosed) controller.close();
              },
              cancelOnError: true,
            );
      } catch (error, st) {
        if (!controller.isClosed) {
          controller.addError(error, st);
          await controller.close();
        }
      }
    }();

    controller.onCancel = () async {
      await lineSub?.cancel();
      sseClient.close();
    };
    return controller.stream;
  }
}
