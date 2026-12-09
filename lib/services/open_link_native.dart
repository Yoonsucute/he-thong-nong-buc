import 'package:flutter/services.dart';

const _channel = MethodChannel('heatwatch/system');

/// Mở đường dẫn bằng ứng dụng phù hợp (Telegram, Zalo, trình duyệt).
Future<bool> openExternalUrl(String url) async {
  try {
    return await _channel.invokeMethod<bool>('openUrl', {'url': url}) ?? false;
  } on MissingPluginException {
    return false;
  } on PlatformException {
    return false;
  }
}
