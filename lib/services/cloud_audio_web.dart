import 'dart:async';
import 'dart:js_interop';

import 'package:web/web.dart' as web;

/// Trình duyệt phát được file âm thanh giọng đọc tải từ máy chủ.
const cloudAudioSupported = true;

web.HTMLAudioElement? _audio;
Completer<bool>? _playing;

/// Phát [url] và chờ đọc xong. Trả về false khi không tải hoặc không phát
/// được (máy chủ lỗi, mất mạng, trình duyệt chặn tự phát âm thanh).
Future<bool> playAudioUrl(String url, {required Duration timeout}) async {
  stopAudio();
  final audio = web.HTMLAudioElement()..src = url;
  final done = Completer<bool>();
  _audio = audio;
  _playing = done;
  void finish(bool ok) {
    if (!done.isCompleted) done.complete(ok);
  }

  audio.addEventListener('ended', ((web.Event _) => finish(true)).toJS);
  audio.addEventListener('error', ((web.Event _) => finish(false)).toJS);
  try {
    await audio.play().toDart;
  } catch (_) {
    finish(false);
  }
  final ok = await done.future.timeout(timeout, onTimeout: () => false);
  if (identical(_audio, audio)) {
    if (!ok) audio.pause();
    _audio = null;
    _playing = null;
  }
  return ok;
}

/// Ngừng đọc ngay (người dùng bấm mic, gõ chữ hoặc tắt trợ lý).
Future<void> stopAudio() async {
  _audio?.pause();
  _audio = null;
  // Bị ngắt lời vẫn coi như đã đọc xong: không đọc lại bằng giọng khác.
  final playing = _playing;
  _playing = null;
  if (playing != null && !playing.isCompleted) playing.complete(true);
}
