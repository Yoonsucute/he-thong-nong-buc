import 'dart:async';

import 'package:shared_preferences/shared_preferences.dart';

import 'voice_io.dart';

/// Bỏ dấu tiếng Việt, chữ thường, gộp khoảng trắng.
String _plain(String text) {
  const from =
      'àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ';
  const to =
      'aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd';
  final out = StringBuffer();
  for (final ch in text.toLowerCase().split('')) {
    final i = from.indexOf(ch);
    out.write(i >= 0 ? to[i] : ch);
  }
  return out
      .toString()
      .replaceAll(RegExp(r"[^a-z0-9 ]"), ' ')
      .replaceAll(RegExp(r'\s+'), ' ')
      .trim();
}

/// "HeatWatch" theo cách máy nhận dạng giọng nói tiếng Việt hay viết ra:
/// heatwatch, heat watch, hít oát, hít quát, hit wat, hích goát…
const _name =
    r'(heat ?watch(es)?|heat ?wat|hit ?(watch|wat|oat|oac|quat|goat|woat|uat|wach|wash|what)|'
    r'hich ?(watch|oat|quat|goat)|hit wot|it watch|heat what)';

/// Câu gọi: "xin chào HeatWatch", "chào HeatWatch", "hey/hi/hello/ok
/// HeatWatch", "HeatWatch ơi", "alo HeatWatch".
final _wake = RegExp(
  '^(.*?\\b)?(xin chao|chao|hey|hay|hi|hello|ok|okay|alo|e|ê)\\s+$_name\\b(\\s+oi\\b)?'
  '|^(.*?\\b)?$_name\\s+oi\\b',
);

/// Câu nghe được có phải câu gọi trợ lý không. Phải thì trả về phần nói sau
/// câu gọi (rỗng nếu chỉ gọi, ví dụ "xin chào HeatWatch thời tiết ở Huế" →
/// "thời tiết ở Huế"); không phải thì trả về null.
String? matchWakePhrase(String heard) {
  final plain = _plain(heard);
  final match = _wake.firstMatch(plain);
  if (match == null) return null;
  // Cắt phần sau câu gọi trên chữ gốc (giữ dấu): đếm số từ đã khớp.
  final wakeWords = plain
      .substring(0, match.end)
      .split(' ')
      .where((w) => w.isNotEmpty)
      .length;
  final words = heard
      .trim()
      .split(RegExp(r'\s+'))
      .where((w) => _plain(w).isNotEmpty)
      .toList();
  if (wakeWords >= words.length) return '';
  return words
      .sublist(wakeWords)
      .join(' ')
      .replaceFirst(RegExp(r'^[,.!?…\s]+'), '')
      .trim();
}

/// Bật/tắt câu gọi "Xin chào HeatWatch" (mặc định bật), lưu trên máy.
class WakeWordPrefs {
  static const key = 'heatwatch_wake_word_v1';

  static Future<bool> enabled() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getBool(key) ?? true;
    } catch (_) {
      return true;
    }
  }

  static Future<void> setEnabled(bool value) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool(key, value);
    } catch (_) {
      // Không lưu được: chỉ đổi trong lần mở app này.
    }
  }
}

/// Nghe câu gọi "Xin chào HeatWatch" khi app đang mở trên màn hình.
///
/// Nghe từng lượt bằng micro của trợ lý; nghe được câu gọi thì gọi [onWake]
/// với phần nói sau câu gọi và tự dừng (màn hình chính bật lại sau khi tắt
/// trợ lý). Không phải câu gọi thì nghe lượt mới. Máy không nhận giọng nói
/// hoặc micro bị chặn thì dừng hẳn, không hỏi lại liên tục.
class WakeWordListener {
  WakeWordListener({
    required this.voice,
    required this.onWake,
    this.gap = const Duration(milliseconds: 300),
    this.errorBackoff = const Duration(seconds: 3),
    this.maxErrors = 3,
  });

  final VoiceIO voice;
  final void Function(String rest) onWake;

  /// Nghỉ giữa hai lượt nghe.
  final Duration gap;

  /// Nghỉ lâu hơn sau một lần lỗi (mất mạng…).
  final Duration errorBackoff;

  /// Lỗi liên tiếp chừng này lần thì thôi nghe.
  final int maxErrors;

  bool _running = false;
  int _generation = 0;
  Completer<void>? _turn;
  Timer? _pause;
  Completer<void>? _pauseDone;

  bool get running => _running;

  /// Bắt đầu nghe câu gọi (đang nghe rồi thì thôi).
  void start() {
    if (_running) return;
    _running = true;
    unawaited(_loop(++_generation));
  }

  /// Dừng nghe; chờ lượt đang nghe kết thúc hẳn để micro rảnh cho trợ lý.
  Future<void> stop() async {
    if (!_running) return;
    _running = false;
    _generation++;
    _endPause();
    final turn = _turn;
    await voice.stopListening();
    if (turn != null && !turn.isCompleted) {
      await turn.future.timeout(const Duration(seconds: 1), onTimeout: () {});
    }
  }

  /// Dừng hẳn khi màn hình đóng: không chờ lượt đang nghe.
  void dispose() {
    _running = false;
    _generation++;
    _endPause();
    unawaited(voice.stopListening());
  }

  /// Nghỉ giữa hai lượt; dừng thì thôi nghỉ ngay (không để đồng hồ chạy).
  Future<void> _wait(Duration duration) {
    final done = _pauseDone = Completer<void>();
    _pause = Timer(duration, () {
      if (!done.isCompleted) done.complete();
    });
    return done.future;
  }

  void _endPause() {
    _pause?.cancel();
    final done = _pauseDone;
    if (done != null && !done.isCompleted) done.complete();
  }

  Future<void> _loop(int generation) async {
    var errors = 0;
    bool alive() => _running && generation == _generation;
    while (alive()) {
      final turn = _turn = Completer<void>();
      String? heard;
      var failed = false;
      final started = await voice.listen(
        onWords: (words, done) {
          if (!done || turn.isCompleted) return;
          heard = words;
          turn.complete();
        },
        onError: (error) {
          if (turn.isCompleted) return;
          failed = true;
          turn.complete();
        },
      );
      if (!started) {
        if (!turn.isCompleted) turn.complete();
        if (generation == _generation) _running = false;
        return;
      }
      await turn.future;
      if (!alive()) return;
      if (failed) {
        errors++;
        if (errors >= maxErrors) {
          _running = false;
          return;
        }
        await _wait(errorBackoff);
        continue;
      }
      errors = 0;
      final rest = heard == null ? null : matchWakePhrase(heard!);
      if (rest != null) {
        _running = false;
        onWake(rest);
        return;
      }
      await _wait(gap);
    }
  }
}
