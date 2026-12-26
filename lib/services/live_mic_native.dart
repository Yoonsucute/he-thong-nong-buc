import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:record/record.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _LiveMicTurn {
  final result = Completer<String?>();
  final released = Completer<void>();
  final pending = <Uint8List>[];
  WebSocket? socket;
  int pendingBytes = 0;
  bool ending = false;
  bool finishRequested = false;

  void complete(String? text) {
    if (!result.isCompleted) result.complete(text);
  }
}

_LiveMicTurn? _turn;

Future<void> _connect(
  _LiveMicTurn turn,
  String sttUrl,
  void Function(String) onPartial,
  void Function() onEnding,
  bool Function(String)? wakePhraseMatches,
) async {
  try {
    final url = Uri.parse(sttUrl);
    final socket = await WebSocket.connect(
      url
          .replace(
            scheme: url.scheme == 'https' ? 'wss' : 'ws',
            path: '${url.path}/live',
            queryParameters: wakePhraseMatches == null
                ? null
                : {'mode': 'wake'},
          )
          .toString(),
      headers: const {'ngrok-skip-browser-warning': 'true'},
    ).timeout(const Duration(seconds: 4));
    if (turn.result.isCompleted) {
      await socket.close();
      return;
    }
    turn.socket = socket;
    // Mạng 4G đổi trạm/mất sóng làm kết nối chết mà không báo đóng: không có
    // ping thì lượt nghe câu gọi chờ mãi, câu gọi chỉ chạy được lần đầu. Ping
    // 5 giây/lần, không có hồi âm thì đóng kết nối (onDone) để nghe lại.
    socket.pingInterval = const Duration(seconds: 5);
    socket.listen(
      (message) {
        if (turn.result.isCompleted || message is! String) return;
        final Object? decoded;
        try {
          decoded = jsonDecode(message);
        } on FormatException {
          turn.complete(null);
          return;
        }
        if (decoded is! Map || decoded['text'] is! String) return;
        final text = decoded['text'] as String;
        switch (decoded['type']) {
          case 'speech':
            onPartial('Đang nghe…');
          case 'partial':
            if (text.isNotEmpty) onPartial(text);
          case 'ending':
            turn.ending = true;
            onEnding();
          case 'final':
            if (wakePhraseMatches == null || wakePhraseMatches(text)) {
              turn.complete(text);
            }
          case 'error':
            turn.complete(null);
        }
      },
      onError: (Object _) => turn.complete(null),
      onDone: () => turn.complete(null),
      cancelOnError: true,
    );
    for (final chunk in turn.pending) {
      socket.add(chunk);
    }
    turn.pending.clear();
    if (turn.finishRequested) socket.add('end');
  } catch (_) {
    turn.complete(null);
  }
}

const _wakeMicAskedKey = 'wake_mic_asked';

/// Lượt nghe câu gọi gần nhất hỏng vì chưa có quyền micro.
bool wakeMicDenied = false;

/// Câu gọi trợ lý chạy ngầm nên chỉ tự hỏi quyền micro một lần. Hộp xin quyền
/// làm app tạm ẩn rồi hiện lại; nếu lần hiện lại nào cũng hỏi tiếp thì người
/// đã từ chối bị kẹt trong vòng lặp xin quyền và tải lại dữ liệu.
Future<bool> _wakeMicAllowed(AudioRecorder recorder) async {
  final prefs = await SharedPreferences.getInstance();
  final ask = !(prefs.getBool(_wakeMicAskedKey) ?? false);
  if (ask) await prefs.setBool(_wakeMicAskedKey, true);
  return recorder.hasPermission(request: ask);
}

/// Người dùng tự bấm "Thử lại" hoặc bật câu gọi: được hỏi quyền thêm một lần.
Future<void> allowWakeMicPrompt() async {
  final prefs = await SharedPreferences.getInstance();
  await prefs.remove(_wakeMicAskedKey);
}

Future<String?> streamAndTranscribe({
  required String sttUrl,
  required void Function(String text) onPartial,
  bool Function(String)? wakePhraseMatches,
}) async {
  await cancelLiveMic();
  final turn = _turn = _LiveMicTurn();
  final recorder = AudioRecorder();
  StreamSubscription<Uint8List>? audio;
  Future<void>? stop;
  Future<void> stopRecording() async {
    try {
      await recorder.stop();
    } catch (_) {
      // The device can stop the stream first if its microphone is interrupted.
    }
  }

  try {
    final allowed = wakePhraseMatches != null
        ? await _wakeMicAllowed(recorder)
        : await recorder.hasPermission();
    wakeMicDenied = wakePhraseMatches != null && !allowed;
    if (!allowed) return null;
    if (turn.result.isCompleted) return '';
    unawaited(
      _connect(turn, sttUrl, onPartial, () {
        unawaited(stop ??= stopRecording());
      }, wakePhraseMatches),
    );
    final pcm = await recorder.startStream(
      const RecordConfig(
        encoder: AudioEncoder.pcm16bits,
        sampleRate: 16000,
        numChannels: 1,
        streamBufferSize: 3200,
        noiseSuppress: true,
        echoCancel: true,
        androidConfig: AndroidRecordConfig(
          audioSource: AndroidAudioSource.voiceCommunication,
        ),
      ),
    );
    audio = pcm.listen(
      (chunk) {
        if (turn.result.isCompleted || turn.ending) return;
        final socket = turn.socket;
        if (socket != null) {
          socket.add(chunk);
        } else if (turn.pendingBytes + chunk.length <= 128000) {
          turn.pending.add(chunk);
          turn.pendingBytes += chunk.length;
        } else {
          turn.complete(null);
        }
      },
      onError: (Object _) => turn.complete(null),
      onDone: () {
        if (!turn.ending) turn.complete(null);
      },
    );
    if (wakePhraseMatches != null) return await turn.result.future;
    return await turn.result.future.timeout(
      const Duration(seconds: 25),
      onTimeout: () => null,
    );
  } catch (_) {
    return null;
  } finally {
    turn.complete(null);
    try {
      await audio?.cancel();
      await stop;
      await recorder.dispose();
    } finally {
      turn.released.complete();
      if (identical(_turn, turn)) _turn = null;
      final socket = turn.socket;
      if (socket != null) unawaited(socket.close());
    }
  }
}

/// End the current turn and allow the server to return a verified transcript.
void finishLiveMic() {
  final turn = _turn;
  if (turn == null || turn.result.isCompleted || turn.finishRequested) return;
  turn.finishRequested = true;
  turn.ending = true;
  turn.socket?.add('end');
}

Future<void> cancelLiveMic() async {
  final turn = _turn;
  if (turn == null) return;
  turn.complete('');
  await turn.released.future;
}
