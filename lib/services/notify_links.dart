import 'package:shared_preferences/shared_preferences.dart';

/// Đã hỏi người dùng có muốn nhận cảnh báo qua Telegram/Zalo chưa. Liên kết
/// Telegram/Zalo nay gắn với tài khoản (xem account_session.dart), không còn
/// mã máy riêng.
class NotifyPrefs {
  static const askedKey = 'heatwatch_notify_asked';

  static Future<bool> asked() async =>
      (await SharedPreferences.getInstance()).getBool(askedKey) ?? false;

  static Future<void> markAsked() async =>
      (await SharedPreferences.getInstance()).setBool(askedKey, true);
}
