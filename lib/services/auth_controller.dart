import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api_service.dart';

/// Tài khoản đang đăng nhập (bản sao từ MySQL trên máy chủ).
class UserAccount {
  UserAccount({
    required this.displayName,
    required this.email,
    this.id = 0,
    this.role = 'user',
    this.avatarBytes,
    this.presetAvatarIndex = 0,
    this.birthYear,
    Map<String, dynamic>? settings,
    List<Map<String, dynamic>>? recentPlaces,
  }) : settings = settings ?? {},
       recentPlaces = recentPlaces ?? [];

  final int id;
  String displayName;
  String email;
  String role;
  Uint8List? avatarBytes;
  int presetAvatarIndex;
  int? birthYear;
  Map<String, dynamic> settings;
  List<Map<String, dynamic>> recentPlaces;

  bool get isAdmin => role == 'admin';

  int? get age => birthYear == null ? null : DateTime.now().year - birthYear!;

  /// Công tắc "Cảnh báo theo độ tuổi" trong Cài đặt (mặc định tắt).
  bool get ageAlertsEnabled => settings['age_alerts'] == true;

  /// Tuổi dùng để cá nhân hoá cảnh báo; null = cảnh báo chuẩn.
  int? get alertAge => ageAlertsEnabled ? age : null;

  factory UserAccount.fromServer(Map<String, dynamic> json) {
    Uint8List? avatar;
    final b64 = json['avatar'];
    if (b64 is String && b64.isNotEmpty) {
      try {
        avatar = base64Decode(b64);
      } catch (_) {}
    }
    final places = <Map<String, dynamic>>[];
    final rawPlaces = json['recent_places'];
    if (rawPlaces is List) {
      for (final item in rawPlaces) {
        if (item is Map) places.add(Map<String, dynamic>.from(item));
      }
    }
    final rawSettings = json['settings'];
    return UserAccount(
      id: json['id'] is int ? json['id'] as int : 0,
      displayName: '${json['display_name'] ?? 'Người dùng'}',
      email: '${json['email'] ?? ''}',
      role: '${json['role'] ?? 'user'}',
      avatarBytes: avatar,
      presetAvatarIndex: json['preset_avatar'] is int
          ? json['preset_avatar'] as int
          : 0,
      birthYear: json['birth_year'] is int ? json['birth_year'] as int : null,
      settings: rawSettings is Map
          ? Map<String, dynamic>.from(rawSettings)
          : {},
      recentPlaces: places,
    );
  }
}

/// Đăng nhập qua máy chủ Flask + MySQL. Trên máy chỉ lưu token phiên,
/// mọi dữ liệu tài khoản nằm trong cơ sở dữ liệu, mỗi tài khoản một luồng riêng.
class AuthController extends ChangeNotifier {
  static const _tokenKey = 'heatwatch_app_token_v2';
  // Kho tài khoản cũ lưu trên máy (có mật khẩu dạng chữ) -> xoá khi khởi động.
  static const _legacyKeys = [
    'heatwatch_auth_accounts_v1',
    'heatwatch_auth_current_email_v1',
  ];

  AuthController({bool startLoggedIn = false, ApiService? api})
    : _api = api ?? ApiService(),
      _offline = startLoggedIn,
      _initialized = startLoggedIn {
    if (startLoggedIn) {
      // Chế độ chạy thử/kiểm thử: không gọi máy chủ.
      _currentUser = UserAccount(
        displayName: 'Lê Đức Tiến',
        email: 'leductienhtyn@gmail.com',
        role: 'admin',
      );
    }
  }

  final ApiService _api;
  final bool _offline;
  String? _token;
  UserAccount? _currentUser;
  bool _initialized;
  String? _restoreError;

  UserAccount? get currentUser => _currentUser;
  bool get isLoggedIn => _currentUser != null;
  bool get initialized => _initialized;

  /// Lỗi khi khôi phục phiên (vd. máy chủ chưa chạy), hiển thị ở màn đăng nhập.
  String? get restoreError => _restoreError;
  ApiService get api => _api;

  Future<void> restoreSession() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      for (final key in _legacyKeys) {
        await prefs.remove(key);
      }
      final token = prefs.getString(_tokenKey);
      if (token != null && token.isNotEmpty) {
        try {
          _currentUser = UserAccount.fromServer(await _api.me(token));
          _token = token;
        } on ApiException catch (e) {
          if (e.statusCode == 401) {
            await prefs.remove(_tokenKey);
          } else {
            _restoreError = e.message;
          }
        }
      }
    } catch (_) {
      // Bộ nhớ máy chưa sẵn sàng: giữ trạng thái chưa đăng nhập.
    } finally {
      _initialized = true;
      notifyListeners();
    }
  }

  Future<void> _saveToken(String? token) async {
    _token = token;
    try {
      final prefs = await SharedPreferences.getInstance();
      if (token == null) {
        await prefs.remove(_tokenKey);
      } else {
        await prefs.setString(_tokenKey, token);
      }
    } catch (_) {}
  }

  Future<String?> _startSession(Future<Map<String, dynamic>> call) async {
    try {
      final data = await call;
      await _saveToken('${data['token']}');
      _currentUser = UserAccount.fromServer(
        Map<String, dynamic>.from(data['user'] as Map),
      );
      _restoreError = null;
      notifyListeners();
      return null;
    } on ApiException catch (e) {
      return e.message;
    }
  }

  Future<String?> login(
    String email,
    String password, {
    bool isVi = true,
  }) async {
    if (email.trim().isEmpty || password.isEmpty) {
      return isVi
          ? 'Vui lòng nhập đầy đủ email và mật khẩu.'
          : 'Please enter both email and password.';
    }
    return _startSession(_api.login(email, password));
  }

  static final _emailRe = RegExp(r'^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$');

  Future<String?> register({
    required String displayName,
    required String email,
    required String password,
    required String confirmPassword,
    int? birthYear,
    bool isVi = true,
  }) async {
    if (displayName.trim().isEmpty ||
        email.trim().isEmpty ||
        password.isEmpty) {
      return isVi
          ? 'Vui lòng nhập đầy đủ họ tên, email và mật khẩu.'
          : 'Please fill in all required fields.';
    }
    if (!_emailRe.hasMatch(email.trim())) {
      return isVi
          ? 'Email không hợp lệ. Dùng email thật để nhận mã khi quên mật khẩu.'
          : 'Please enter a valid email address.';
    }
    if (password.length < 6) {
      return isVi
          ? 'Mật khẩu phải có ít nhất 6 ký tự.'
          : 'Password must be at least 6 characters.';
    }
    if (password != confirmPassword) {
      return isVi
          ? 'Mật khẩu xác nhận không khớp.'
          : 'Password confirmation does not match.';
    }
    final yearError = birthYearError(birthYear, isVi: isVi);
    if (yearError != null) return yearError;
    return _startSession(
      _api.register(displayName, email, password, birthYear: birthYear),
    );
  }

  static String? birthYearError(int? year, {bool isVi = true}) {
    final now = DateTime.now().year;
    if (year == null || year < now - 120 || year > now - 1) {
      return isVi
          ? 'Vui lòng nhập năm sinh hợp lệ (ví dụ 1999).'
          : 'Please enter a valid birth year (e.g. 1999).';
    }
    return null;
  }

  /// Gửi thay đổi của chính tài khoản đang đăng nhập lên máy chủ.
  Future<String?> _update(Map<String, dynamic> changes) async {
    final token = _token;
    if (_currentUser == null) return 'Chưa đăng nhập.';
    if (_offline || token == null) {
      notifyListeners();
      return null;
    }
    try {
      _currentUser = UserAccount.fromServer(
        await _api.updateMe(token, changes),
      );
      notifyListeners();
      return null;
    } on ApiException catch (e) {
      if (e.statusCode == 401) await _expire();
      return e.message;
    }
  }

  Future<void> _expire() async {
    await _saveToken(null);
    _currentUser = null;
    notifyListeners();
  }

  Future<String?> updateProfile({
    required String displayName,
    required String email,
    int? birthYear,
  }) {
    final user = _currentUser;
    if (user != null && _offline) {
      user.displayName = displayName.trim();
      user.email = email.trim();
      user.birthYear = birthYear;
    }
    return _update({
      'display_name': displayName.trim(),
      'email': email.trim(),
      'birth_year': birthYear,
    });
  }

  /// Bật/tắt cảnh báo cá nhân hoá theo độ tuổi (lưu riêng từng tài khoản).
  Future<String?> setAgeAlerts(bool enabled) {
    final user = _currentUser;
    if (user == null) return Future.value(null);
    user.settings = {...user.settings, 'age_alerts': enabled};
    notifyListeners();
    return _update({
      'settings': {'age_alerts': enabled},
    });
  }

  Future<String?> updateAvatarBytes(Uint8List bytes) {
    if (_offline) _currentUser?.avatarBytes = bytes;
    return _update({'avatar': base64Encode(bytes)});
  }

  Future<String?> updatePresetAvatar(int index) {
    if (_offline) {
      _currentUser
        ?..avatarBytes = null
        ..presetAvatarIndex = index;
    }
    return _update({'avatar': null, 'preset_avatar': index});
  }

  /// Lưu cài đặt giao diện/ngôn ngữ riêng của tài khoản.
  Future<String?> updateSettings({String? theme, String? language}) {
    final user = _currentUser;
    if (user == null) return Future.value(null);
    final changes = <String, dynamic>{'theme': ?theme, 'language': ?language};
    user.settings = {...user.settings, ...changes};
    return _update({'settings': changes});
  }

  /// Lưu danh sách địa điểm đã tìm của riêng tài khoản.
  Future<String?> saveRecentPlaces(List<Map<String, dynamic>> places) {
    final user = _currentUser;
    if (user == null) return Future.value(null);
    user.recentPlaces = places;
    return _update({'recent_places': places});
  }

  Future<String?> changePassword({
    required String currentPassword,
    required String newPassword,
    required String confirmPassword,
    bool isVi = true,
  }) async {
    if (_currentUser == null) {
      return isVi ? 'Chưa đăng nhập.' : 'Not signed in.';
    }
    if (currentPassword.isEmpty ||
        newPassword.isEmpty ||
        confirmPassword.isEmpty) {
      return isVi
          ? 'Vui lòng nhập đầy đủ các trường mật khẩu.'
          : 'Please fill in all password fields.';
    }
    if (newPassword.length < 6) {
      return isVi
          ? 'Mật khẩu mới cần ít nhất 6 ký tự.'
          : 'New password must be at least 6 characters.';
    }
    if (newPassword != confirmPassword) {
      return isVi
          ? 'Xác nhận mật khẩu mới không khớp.'
          : 'Password confirmation does not match.';
    }
    final token = _token;
    if (_offline || token == null) return null;
    try {
      await _api.changePassword(token, currentPassword, newPassword);
      return null;
    } on ApiException catch (e) {
      return e.message;
    }
  }

  /// Bước 3 quên mật khẩu: đặt mật khẩu mới bằng mã đã xác minh OTP.
  Future<String?> resetPassword({
    required String email,
    required String resetToken,
    required String newPassword,
    required String confirmPassword,
    bool isVi = true,
  }) async {
    if (newPassword.length < 6) {
      return isVi
          ? 'Mật khẩu mới cần ít nhất 6 ký tự.'
          : 'New password must be at least 6 characters.';
    }
    if (newPassword != confirmPassword) {
      return isVi
          ? 'Xác nhận mật khẩu mới không khớp.'
          : 'Password confirmation does not match.';
    }
    try {
      await _api.resetPassword(email, resetToken, newPassword);
      return null;
    } on ApiException catch (e) {
      return e.message;
    }
  }

  Future<void> logout() async {
    final token = _token;
    _currentUser = null;
    notifyListeners();
    await _saveToken(null);
    if (token != null && !_offline) {
      try {
        await _api.logout(token);
      } catch (_) {}
    }
  }
}

class AuthScope extends InheritedNotifier<AuthController> {
  const AuthScope({
    super.key,
    required AuthController controller,
    required super.child,
  }) : super(notifier: controller);

  static AuthController? maybeOf(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<AuthScope>()?.notifier;

  /// Đọc không đăng ký phụ thuộc (dùng được trong initState).
  static AuthController? read(BuildContext context) =>
      context.getInheritedWidgetOfExactType<AuthScope>()?.notifier;
}
