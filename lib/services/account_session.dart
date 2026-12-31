import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/account.dart';
import 'api_service.dart';

/// Phiên đăng nhập của app. Token lưu bằng flutter_secure_storage (Android:
/// Keystore), hết hạn sau 30 ngày ở máy chủ. Không đăng nhập vẫn dùng được mọi
/// chức năng; chỉ nhận cảnh báo qua Telegram/Zalo cần tài khoản.
class AccountSession extends ChangeNotifier {
  AccountSession({FlutterSecureStorage? storage})
    : _storage = storage ?? const FlutterSecureStorage();

  static const tokenKey = 'heatwatch_account_token';
  static const userKey = 'heatwatch_account_user_v1';

  final FlutterSecureStorage _storage;
  String? _token;
  AccountUser? _user;
  bool _restored = false;

  String? get token => _token;
  AccountUser? get user => _user;
  bool get signedIn => _token != null;

  /// Đã đọc xong token đã lưu (lần mở app).
  bool get restored => _restored;

  /// Đọc token đã lưu và hỏi máy chủ tài khoản còn hiệu lực không. Mất mạng
  /// thì giữ token, lần sau hỏi lại; máy chủ báo hết hạn thì đăng xuất.
  Future<void> restore(ApiService api) async {
    String? saved;
    try {
      saved = await _storage.read(key: tokenKey);
    } catch (_) {
      saved = null;
    }
    SharedPreferences? prefs;
    try {
      prefs = await SharedPreferences.getInstance();
      if (saved == null || saved.isEmpty) {
        saved = prefs.getString(tokenKey);
      }
      final cachedUser = prefs.getString(userKey);
      if (cachedUser != null && cachedUser.isNotEmpty) {
        final decoded = jsonDecode(cachedUser);
        if (decoded is Map) {
          _user = AccountUser.tryParse(Map<String, dynamic>.from(decoded));
        }
      }
    } catch (_) {}

    if (saved != null && saved.isNotEmpty) {
      _token = saved;
      try {
        _user = await api.me(saved);
        await _saveUserCache(prefs, _user);
      } on ApiException catch (error) {
        if (error.statusCode == 401) await clear(notify: false);
      } catch (_) {}
    } else {
      _user = null;
    }
    _restored = true;
    notifyListeners();
  }

  Future<void> _saveUserCache(SharedPreferences? prefs, AccountUser? u) async {
    if (prefs == null || u == null) return;
    try {
      await prefs.setString(
        userKey,
        jsonEncode({
          'uid': u.uid,
          'full_name': u.fullName,
          'email': u.email,
          'role': u.role,
          'email_verified': u.emailVerified,
          'phone_masked': u.phoneMasked,
          'must_change_password': u.mustChangePassword,
          'telegram_chat_id': u.telegramChatId,
          'telegram_name': u.telegramName,
          'avatar_version': u.avatarVersion,
        }),
      );
    } catch (_) {}
  }

  /// Làm mới thông tin tài khoản từ máy chủ (ví dụ sau khi xác minh email).
  Future<void> refresh(ApiService api) async {
    final token = _token;
    if (token == null) return;
    try {
      _user = await api.me(token);
      notifyListeners();
    } on ApiException catch (error) {
      if (error.statusCode == 401) await clear();
    } catch (_) {}
  }

  /// Tài khoản vừa đổi trên máy chủ (ví dụ đổi ảnh đại diện).
  Future<void> updateUser(AccountUser user) async {
    if (!signedIn) return;
    _user = user;
    notifyListeners();
    try {
      await _saveUserCache(await SharedPreferences.getInstance(), user);
    } catch (_) {}
  }

  Future<void> signIn(AccountAuth auth) async {
    _token = auth.token;
    _user = auth.user;
    try {
      await _storage.write(key: tokenKey, value: auth.token);
    } catch (_) {}
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(tokenKey, auth.token);
      await _saveUserCache(prefs, auth.user);
    } catch (_) {}
    notifyListeners();
  }

  /// Đăng xuất: báo máy chủ hủy phiên (lỗi mạng thì bỏ qua) rồi xóa trên máy.
  Future<void> signOut(ApiService api) async {
    final token = _token;
    if (token != null) {
      try {
        await api.logout(token);
      } catch (_) {}
    }
    await clear();
  }

  Future<void> clear({bool notify = true}) async {
    _token = null;
    _user = null;
    try {
      await _storage.delete(key: tokenKey);
    } catch (_) {}
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.remove(tokenKey);
      await prefs.remove(userKey);
    } catch (_) {}
    if (notify) notifyListeners();
  }

  /// Máy chủ báo token hết hạn / không hợp lệ thì đăng xuất trên máy.
  Future<bool> handleError(Object error) async {
    if (error is ApiException &&
        error.statusCode == 401 &&
        error.code == 'login_required') {
      await clear();
      return true;
    }
    return false;
  }
}
