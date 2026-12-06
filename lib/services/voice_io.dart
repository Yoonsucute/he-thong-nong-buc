import 'package:flutter/foundation.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';

/// Micro và loa của trợ lý: nhận dạng giọng nói tiếng Việt và đọc câu trả lời.
abstract class VoiceIO {
  /// Bắt đầu nghe. [onWords] nhận chữ nhận dạng được; `done` = true khi
  /// người dùng ngừng nói. Trả về false nếu thiết bị không nhận giọng nói.
  Future<bool> listen({
    required void Function(String words, bool done) onWords,
    required void Function(String error) onError,
  });
  Future<void> stopListening();
  Future<void> speak(String text);
  Future<void> stopSpeaking();
}

class DeviceVoiceIO implements VoiceIO {
  DeviceVoiceIO._();
  static final instance = DeviceVoiceIO._();

  final _speech = SpeechToText();
  FlutterTts? _tts;
  bool? _ready;
  String _lastWords = '';
  bool _finished = false;
  void Function(String words, bool done)? _onWords;
  void Function(String error)? _onError;

  // Web Speech API dùng mã BCP 47 (vi-VN); Android/iOS dùng vi_VN.
  static String get _locale => kIsWeb ? 'vi-VN' : 'vi_VN';

  void _finish() {
    if (_finished) return;
    _finished = true;
    _onWords?.call(_lastWords, true);
  }

  @override
  Future<bool> listen({
    required void Function(String words, bool done) onWords,
    required void Function(String error) onError,
  }) async {
    _onWords = onWords;
    _onError = onError;
    _lastWords = '';
    _finished = false;
    try {
      _ready ??= await _speech.initialize(
        onError: (error) {
          // Hết giờ mà chưa nghe thấy gì: kết thúc bằng chữ đang có.
          if (error.errorMsg.contains('no_match') ||
              error.errorMsg.contains('speech_timeout') ||
              error.errorMsg.contains('no-speech')) {
            _finish();
          } else {
            _finished = true;
            _onError?.call(error.errorMsg);
          }
        },
        onStatus: (status) {
          if (status == SpeechToText.doneStatus ||
              status == SpeechToText.notListeningStatus) {
            _finish();
          }
        },
      );
    } catch (_) {
      _ready = false;
    }
    if (_ready != true) return false;
    await _speech.listen(
      onResult: (SpeechRecognitionResult result) {
        _lastWords = result.recognizedWords;
        if (result.finalResult) {
          _finish();
        } else {
          _onWords?.call(_lastWords, false);
        }
      },
      listenOptions: SpeechListenOptions(
        localeId: _locale,
        partialResults: true,
        cancelOnError: true,
        listenMode: ListenMode.confirmation,
        listenFor: const Duration(seconds: 20),
        pauseFor: const Duration(seconds: 3),
      ),
    );
    return true;
  }

  @override
  Future<void> stopListening() async {
    if (_speech.isListening) await _speech.stop();
  }

  @override
  Future<void> speak(String text) async {
    if (text.trim().isEmpty) return;
    try {
      final tts = _tts ??= FlutterTts();
      await tts.setLanguage('vi-VN');
      await tts.setSpeechRate(kIsWeb ? 1.0 : 0.5);
      await tts.stop();
      await tts.speak(text);
    } catch (_) {
      // Không có giọng đọc tiếng Việt: chỉ hiện chữ.
    }
  }

  @override
  Future<void> stopSpeaking() async {
    try {
      await _tts?.stop();
    } catch (_) {}
  }
}
