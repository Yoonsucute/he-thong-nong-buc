import 'dart:async';
import 'dart:ui' show DartPluginRegistrant;

import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:workmanager/workmanager.dart';

import '../models/sensor.dart';
import 'api_service.dart';

/// Thông báo cảnh báo nóng bức khi app đã đóng (Android).
///
/// Android cho tác vụ nền chạy tối thiểu 15 phút/lần. Mỗi lần: gọi /api/alerts,
/// lấy cảnh báo của trạm thật trong 20 phút gần nhất, gộp thành 1 thông báo.
/// Tối đa 1 thông báo mỗi 60 phút, trừ khi mức cảnh báo tăng lên.
class BackgroundAlerts {
  static const serverUrlKey = 'heatwatch_server_url';
  static const enabledKey = 'heatwatch_background_alerts';
  static const _lastAtKey = 'heatwatch_bg_last_notify_at';
  static const _lastLevelKey = 'heatwatch_bg_last_level';
  static const _lastAlertKey = 'heatwatch_bg_last_alert_at';
  static const _uiSettingsKey = 'heatwatch_ui_settings_v1';
  static const _taskName = 'heatwatch_alert_check';
  static const _channelId = 'heatwatch_heat_alerts';
  static const _notificationId = 3801;

  static const recentWindow = Duration(minutes: 20);
  static const repeatAfter = Duration(minutes: 60);

  static bool get supported =>
      !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  /// Gọi 1 lần khi mở app: đăng ký tác vụ nền (quyền thông báo xin tuần tự
  /// trong DashboardScreen để không đè lên hộp xin quyền vị trí / micro).
  static Future<void> setup() async {
    if (!supported) return;
    try {
      await Workmanager().initialize(alertCallbackDispatcher);
      final prefs = await SharedPreferences.getInstance();
      if (prefs.getBool(enabledKey) ?? true) {
        await _register();
      }
    } catch (error) {
      debugPrint('Không bật được thông báo nền: $error');
    }
  }

  static Future<bool> isEnabled() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getBool(enabledKey) ?? true;
  }

  static Future<void> setEnabled(bool enabled) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(enabledKey, enabled);
    if (!supported) return;
    if (enabled) {
      await _register();
      await requestPermission();
    } else {
      await Workmanager().cancelByUniqueName(_taskName);
    }
  }

  static Future<void> saveServerUrl(String url) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(serverUrlKey, url);
  }

  static Future<String?> savedServerUrl() async {
    final prefs = await SharedPreferences.getInstance();
    final value = prefs.getString(serverUrlKey);
    if (value == null) return null;
    try {
      final url = ApiService.normalizeUrl(value);
      return ApiService.isRetiredUrl(url) ? null : url;
    } on ApiException {
      return null;
    }
  }

  static Future<void> _register() => Workmanager().registerPeriodicTask(
    _taskName,
    _taskName,
    frequency: const Duration(minutes: 15),
    constraints: Constraints(networkType: NetworkType.connected),
    existingWorkPolicy: ExistingPeriodicWorkPolicy.keep,
  );

  static Future<void> requestPermission() async {
    if (!supported) return;
    try {
      final plugin = await _plugin();
      await plugin
          .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin
          >()
          ?.requestNotificationsPermission();
    } catch (_) {}
  }

  static Future<FlutterLocalNotificationsPlugin> _plugin() async {
    final plugin = FlutterLocalNotificationsPlugin();
    await plugin.initialize(
      settings: const InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
      ),
    );
    return plugin;
  }

  /// Địa chỉ chỉ vào được trong mạng nội bộ (Wi-Fi nhà).
  static bool isLanAddress(String url) {
    final host = Uri.tryParse(url)?.host ?? '';
    return RegExp(
      r'^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|127\.|localhost$)',
    ).hasMatch(host);
  }

  /// Chạy trong tác vụ nền: kiểm tra cảnh báo và hiện thông báo nếu cần.
  static Future<void> runCheck() async {
    final prefs = await SharedPreferences.getInstance();
    if (!(prefs.getBool(enabledKey) ?? true)) return;
    var url = prefs.getString(serverUrlKey);
    // Địa chỉ trong mạng nhà (192.168.x...) đã lưu từ bản cũ: ra ngoài không vào
    // được, nên bản phát hành dùng link công khai mặc định.
    if (kReleaseMode && url != null && isLanAddress(url)) url = null;
    if (url != null && ApiService.isRetiredUrl(url)) url = null;
    final api = ApiService(baseUrl: url);
    try {
      final results = await Future.wait<Object>([api.alerts(), api.devices()]);
      final alerts = results[0] as List<Reading>;
      final stations = results[1] as List<Station>;
      final ui = prefs.getStringList(_uiSettingsKey);
      final english = ui != null && ui.length > 1 && ui[1] == 'en';
      final lastAt = DateTime.tryParse(prefs.getString(_lastAtKey) ?? '');
      final lastAlert = DateTime.tryParse(prefs.getString(_lastAlertKey) ?? '');
      final decision = decideNotification(
        alerts: alerts,
        stations: stations,
        now: DateTime.now(),
        lastNotifiedAt: lastAt,
        lastLevel: prefs.getInt(_lastLevelKey) ?? 0,
        lastAlertAt: lastAlert,
        english: english,
      );
      await prefs.setInt(_lastLevelKey, decision.level);
      final notice = decision.notice;
      if (notice == null) return;
      final plugin = await _plugin();
      await plugin.show(
        id: _notificationId,
        title: notice.title,
        body: notice.body,
        notificationDetails: NotificationDetails(
          android: AndroidNotificationDetails(
            _channelId,
            english ? 'Heat alerts' : 'Cảnh báo nóng bức',
            channelDescription: english
                ? 'Heat index alerts from HeatWatch stations'
                : 'Cảnh báo chỉ số nóng bức từ các trạm HeatWatch',
            importance: Importance.high,
            priority: Priority.high,
          ),
        ),
      );
      await prefs.setString(_lastAtKey, DateTime.now().toIso8601String());
      await prefs.setString(_lastAlertKey, notice.newestAt.toIso8601String());
    } finally {
      api.close();
    }
  }
}

class AlertNotice {
  const AlertNotice(this.title, this.body, this.level, this.newestAt);
  final String title, body;
  final int level;
  final DateTime newestAt;
}

class AlertDecision {
  const AlertDecision(this.level, this.notice);

  /// Mức cảnh báo hiện tại (0 = không có), lưu lại để biết khi nào mức tăng.
  final int level;
  final AlertNotice? notice;
}

/// Quyết định có thông báo hay không. Tách riêng để kiểm thử.
AlertDecision decideNotification({
  required List<Reading> alerts,
  required List<Station> stations,
  required DateTime now,
  DateTime? lastNotifiedAt,
  int lastLevel = 0,
  DateTime? lastAlertAt,
  bool english = false,
}) {
  final virtualIds = {
    for (final s in stations)
      if (s.isVirtual) s.id,
  };
  final names = {for (final s in stations) s.id: s.name};
  final newestByDevice = <String, Reading>{};
  for (final a in alerts) {
    final at = a.createdAt;
    if (a.level < kAlertLevel ||
        at == null ||
        virtualIds.contains(a.deviceId)) {
      continue;
    }
    final age = now.difference(at);
    if (age.isNegative && age.abs() > const Duration(minutes: 5)) continue;
    if (age > BackgroundAlerts.recentWindow) continue;
    final known = newestByDevice[a.deviceId];
    if (known == null || known.createdAt!.isBefore(at)) {
      newestByDevice[a.deviceId] = a;
    }
  }
  if (newestByDevice.isEmpty) return const AlertDecision(0, null);

  final ranked = newestByDevice.values.toList()
    ..sort((a, b) => (b.heatIndex ?? 0).compareTo(a.heatIndex ?? 0));
  final level = ranked.map((e) => e.level).reduce((a, b) => a > b ? a : b);
  final newestAt = ranked
      .map((e) => e.createdAt!)
      .reduce((a, b) => a.isAfter(b) ? a : b);

  final hasNewData = lastAlertAt == null || newestAt.isAfter(lastAlertAt);
  final due =
      lastNotifiedAt == null ||
      now.difference(lastNotifiedAt) >= BackgroundAlerts.repeatAfter;
  if (!hasNewData || !(level > lastLevel || due)) {
    return AlertDecision(level, null);
  }

  final top = ranked.first;
  final name = names[top.deviceId] ?? stationLabel(top.deviceId);
  final hi = top.heatIndex!.toStringAsFixed(1);
  final others = ranked.length - 1;
  final String title, body;
  if (english) {
    title = level >= kDangerLevel ? 'Dangerous heat' : 'Heat: extreme caution';
    body =
        '$name: heat index $hi °C'
        '${others > 0 ? ' · $others more station${others > 1 ? 's' : ''}' : ''}';
  } else {
    title = level >= kDangerLevel
        ? 'Nóng bức nguy hiểm'
        : 'Nóng bức: rất thận trọng';
    body =
        '$name: chỉ số nóng ${hi.replaceAll('.', ',')} °C'
        '${others > 0 ? ' · thêm $others trạm' : ''}';
  }
  return AlertDecision(level, AlertNotice(title, body, level, newestAt));
}

@pragma('vm:entry-point')
void alertCallbackDispatcher() {
  Workmanager().executeTask((task, inputData) async {
    DartPluginRegistrant.ensureInitialized();
    try {
      await BackgroundAlerts.runCheck();
    } catch (error) {
      debugPrint('Kiểm tra cảnh báo nền lỗi: $error');
    }
    return true;
  });
}
