import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

import 'server_routes.dart';

const directMicSupported = true;

class _Capture {
  final finish = Completer<bool>();
  final released = Completer<void>();
  bool cancelled = false;
  http.Client? client;
}

_Capture? _capture;

/// Ghi cả câu, kể cả phần âm thanh trước khi phát hiện người dùng lên tiếng.
/// Chỉ chuyển đoạn có giọng nói đến máy chủ chép lời.
Future<String?> recordAndTranscribe({
  required String sttUrl,
  void Function(String statusText)? onProgress,
}) async {
  await cancelDirectMic();
  final turn = _capture = _Capture();
  final recorder = AudioRecorder();
  File? file;
  StreamSubscription<Amplitude>? amplitude;
  final useWav = Platform.isAndroid;

  try {
    try {
      if (!await recorder.hasPermission()) return null;
      final dir = await getTemporaryDirectory();
      if (turn.cancelled) return '';
      final extension = useWav ? 'wav' : 'm4a';
      file = File(
        '${dir.path}${Platform.pathSeparator}heatwatch_stt_'
        '${DateTime.now().microsecondsSinceEpoch}.$extension',
      );

      await recorder.start(
        RecordConfig(
          encoder: useWav ? AudioEncoder.wav : AudioEncoder.aacLc,
          sampleRate: 16000,
          bitRate: 32000,
          numChannels: 1,
          androidConfig: const AndroidRecordConfig(
            audioSource: AndroidAudioSource.voiceRecognition,
          ),
        ),
        path: file.path,
      );

      var heardSpeech = false;
      var loudTicks = 0;
      var silentTicks = 0;
      var totalTicks = 0;
      amplitude = recorder
          .onAmplitudeChanged(const Duration(milliseconds: 120))
          .listen(
            (level) {
              if (turn.finish.isCompleted) return;
              totalTicks++;
              if (level.current > -43) {
                silentTicks = 0;
                loudTicks++;
                if (!heardSpeech && loudTicks >= 2) {
                  heardSpeech = true;
                  onProgress?.call('Đang nghe…');
                }
              } else {
                loudTicks = 0;
                silentTicks++;
              }
              if ((heardSpeech && silentTicks >= 9) ||
                  (!heardSpeech && totalTicks >= 66) ||
                  totalTicks >= 125) {
                turn.finish.complete(heardSpeech);
              }
            },
            onError: (Object error) {
              if (!turn.finish.isCompleted) turn.finish.completeError(error);
            },
          );

      final shouldSend = await turn.finish.future.timeout(
        const Duration(seconds: 16),
        onTimeout: () => heardSpeech,
      );
      final recordedPath = await recorder.stop();
      if (turn.cancelled || !shouldSend || recordedPath == null) return '';
      file = File(recordedPath);
    } finally {
      try {
        await amplitude?.cancel();
        await recorder.dispose();
      } finally {
        turn.released.complete();
      }
    }

    if (turn.cancelled || !await file.exists()) return '';
    final bytes = await file.readAsBytes();
    if (turn.cancelled || bytes.length < 1500) return '';

    onProgress?.call('Gemini đang chép lời…');
    final client = turn.client = RouteClient();
    final response = await client
        .post(
          Uri.parse(sttUrl),
          headers: {
            'Content-Type': useWav ? 'audio/wav' : 'audio/mp4',
            'ngrok-skip-browser-warning': 'true',
          },
          body: bytes,
        )
        .timeout(const Duration(seconds: 20));
    if (turn.cancelled) return '';
    if (response.statusCode != 200) return null;
    final data = jsonDecode(response.body);
    if (data is! Map || data['text'] is! String) return null;
    return (data['text'] as String).trim();
  } catch (_) {
    return turn.cancelled ? '' : null;
  } finally {
    turn.client?.close();
    try {
      if (file != null) await file.delete();
    } on FileSystemException {
      // Có thể trình ghi âm đã tự xóa tệp khi hủy.
    }
    if (identical(_capture, turn)) _capture = null;
  }
}

Future<void> cancelDirectMic() async {
  final turn = _capture;
  if (turn == null) return;
  turn.cancelled = true;
  turn.client?.close();
  if (!turn.finish.isCompleted) turn.finish.complete(false);
  await turn.released.future;
}
