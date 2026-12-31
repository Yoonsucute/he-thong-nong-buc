import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:vosk_flutter_fixed/vosk_flutter.dart';

/// Nhận giọng nói tiếng Việt OFFLINE ngay trên điện thoại bằng Vosk.
///
/// Dùng cho máy Android không có bộ nhận giọng nói Google (ví dụ Xiaomi bản
/// Trung Quốc chỉ có XiaoAi): chữ hiện ngay khi người dùng đang nói, nói xong
/// là có kết quả, không phải gửi âm thanh lên máy chủ.
class VoskStt {
  VoskStt._();
  static final instance = VoskStt._();

  static const modelAsset = 'assets/models/vosk-model-small-vn-0.4.zip';
  static const sampleRate = 16000;

  /// Chỉ Android (thư viện có sẵn bản chạy trên Android).
  static bool get supported =>
      !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  Future<bool>? _setup;
  SpeechService? _service;
  bool _running = false;
  Future<void> _operation = Future.value();
  void Function(String text, bool done)? _sink;

  /// Nạp model (lần đầu giải nén ~vài giây) và mở micro của Vosk.
  Future<bool> ready() => _setup ??= _prepare();

  Future<bool> _prepare() async {
    if (!supported) return false;
    try {
      final vosk = VoskFlutterPlugin.instance();
      final path = await ModelLoader().loadFromAssets(modelAsset);
      final model = await vosk.createModel(path);
      final recognizer = await vosk.createRecognizer(
        model: model,
        sampleRate: sampleRate,
      );
      final service = await vosk.initSpeechService(recognizer);
      service.onPartial().listen(
        (raw) => _emit(_read(raw, 'partial'), false),
        onError: (Object _) {},
      );
      service.onResult().listen(
        (raw) => _emit(_read(raw, 'text'), true),
        onError: (Object _) {},
      );
      _service = service;
      return true;
    } catch (_) {
      return false;
    }
  }

  static String _read(String raw, String key) {
    try {
      final data = jsonDecode(raw);
      if (data is Map && data[key] is String) {
        return (data[key] as String).trim();
      }
    } catch (_) {}
    return '';
  }

  void _emit(String text, bool done) {
    if (!_running) return;
    _sink?.call(text, done);
  }

  /// Bắt đầu nghe; [onText] nhận chữ đang nói (done = false) và cả câu khi
  /// người dùng ngừng nói (done = true, có thể rỗng nếu chỉ là tiếng ồn).
  Future<bool> start(
    void Function(String text, bool done) onText, {
    required void Function() onError,
  }) {
    final operation = _operation.then((_) => _start(onText, onError));
    _operation = operation.then((_) {});
    return operation;
  }

  Future<bool> _start(
    void Function(String text, bool done) onText,
    void Function() onError,
  ) async {
    if (!await ready()) return false;
    final service = _service!;
    _sink = onText;
    try {
      if (_running) {
        await service.reset();
        return true;
      }
      final ok = await service.start(
        onRecognitionError: (Object _) {
          if (_running && _sink != null) onError();
        },
      );
      _running = ok != false;
      return _running;
    } catch (_) {
      _running = false;
      return false;
    }
  }

  /// Tắt micro của Vosk (không lấy kết quả dở dang).
  Future<void> stop() {
    _sink = null;
    return _operation = _operation.then((_) => _stop());
  }

  Future<void> _stop() async {
    _sink = null;
    if (!_running) return;
    _running = false;
    try {
      await _service?.cancel();
    } catch (_) {}
  }
}
