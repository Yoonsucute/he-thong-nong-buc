import 'dart:math';

import 'package:shared_preferences/shared_preferences.dart';

/// Mã riêng của máy này để máy chủ biết chat Telegram/Zalo nào thuộc máy nào,
/// và đã hỏi người dùng có muốn nhận cảnh báo qua Telegram/Zalo chưa.
class NotifyPrefs {
  static const clientIdKey = 'heatwatch_notify_client_id';
  static const askedKey = 'heatwatch_notify_asked';

  static String _newId(Random random) {
    const chars = 'abcdefghijklmnopqrstuvwxyz0123456789';
    return [
      for (var i = 0; i < 32; i++) chars[random.nextInt(chars.length)],
    ].join();
  }

  static Future<String> clientId({Random? random}) async {
    final prefs = await SharedPreferences.getInstance();
    final saved = prefs.getString(clientIdKey);
    if (saved != null && RegExp(r'^[A-Za-z0-9_-]{8,64}$').hasMatch(saved)) {
      return saved;
    }
    final id = _newId(random ?? Random.secure());
    await prefs.setString(clientIdKey, id);
    return id;
  }

  static Future<bool> asked() async =>
      (await SharedPreferences.getInstance()).getBool(askedKey) ?? false;

  static Future<void> markAsked() async =>
      (await SharedPreferences.getInstance()).setBool(askedKey, true);
}
