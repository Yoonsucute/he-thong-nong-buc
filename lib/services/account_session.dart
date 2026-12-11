import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../models/account.dart';
import 'api_service.dart';

/// Phiên đăng nhập của app. Token lưu bằng flutter_secure_storage (Android:
/// Keystore), hết hạn sau 30 ngày ở máy chủ. Không đăng nhập vẫn dùng được mọi
/// chức năng; chỉ nhận cảnh báo qua Telegram/Zalo cần tài khoản.
class AccountSession extends ChangeNotifier {
  AccountSession({FlutterSecureStorage? storage})
    : _storage = storage ?? const FlutterSecureStorage();

  static const tokenKey = 'heatwatch_account_token';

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
    if (saved != null && saved.isNotEmpty) {
      _token = saved;
      try {
        _user = await api.me(saved);
      } on ApiException catch (error) {
        if (error.statusCode == 401) await clear(notify: false);
      }
    }
    _restored = true;
    notifyListeners();
  }

  Future<void> signIn(AccountAuth auth) async {
    _token = auth.token;
    _user = auth.user;
    try {
      await _storage.write(key: tokenKey, value: auth.token);
    } catch (_) {
      // Không lưu được (trình duyệt chặn...): phiên chỉ còn tới khi đóng app.
    }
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
