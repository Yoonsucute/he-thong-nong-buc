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

  /// Lượt nghe hiện tại. Sự kiện trạng thái/lỗi là chung cho mọi lượt, nên
  /// chỉ nhận khi máy đã báo "đang nghe" cho lượt này ([_live]): sự kiện
  /// "xong" đến muộn của lượt trước (nghe câu gọi trợ lý) không làm hỏng lượt
  /// mới.
  int _session = 0;
  bool _live = false;
  void Function(String words, bool done)? _onWords;
  void Function(String error)? _onError;

  // Web Speech API dùng mã BCP 47 (vi-VN); Android/iOS dùng vi_VN.
  static String get _locale => kIsWeb ? 'vi-VN' : 'vi_VN';

  void _finish() {
    if (_finished || !_live) return;
    _finished = true;
    _onWords?.call(_lastWords, true);
  }

  @override
  Future<bool> listen({
    required void Function(String words, bool done) onWords,
    required void Function(String error) onError,
  }) async {
    final session = ++_session;
    _live = false;
    // Lượt trước còn nghe (ví dụ đang nghe câu gọi): hủy, không lấy kết quả.
    if (_speech.isListening) {
      _finished = true;
      await _speech.cancel();
    }
    _onWords = onWords;
    _onError = onError;
    _lastWords = '';
    _finished = false;
    try {
      // Lần trước hỏng (micro bị chặn, chưa cấp quyền) thì thử lại: người
      // dùng có thể vừa cho phép micro.
      if (_ready != true) {
        _ready = await _speech.initialize(
          onError: (error) {
            // Hết giờ mà chưa nghe thấy gì: kết thúc bằng chữ đang có.
            if (error.errorMsg.contains('no_match') ||
                error.errorMsg.contains('speech_timeout') ||
                error.errorMsg.contains('no-speech')) {
              _finish();
            } else {
              if (_finished || !_live) return;
              _finished = true;
              _onError?.call(error.errorMsg);
            }
          },
          onStatus: (status) {
            if (status == SpeechToText.listeningStatus) {
              _live = true;
            } else if (status == SpeechToText.doneStatus ||
                status == SpeechToText.notListeningStatus) {
              _finish();
            }
          },
        );
      }
    } catch (_) {
      _ready = false;
    }
    if (_ready != true) return false;
    await _speech.listen(
      onResult: (SpeechRecognitionResult result) {
        if (session != _session) return;
        _lastWords = result.recognizedWords;
        if (result.finalResult) {
          _live = true;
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
      final fresh = _tts == null;
      final tts = _tts ??= FlutterTts();
      if (fresh && !kIsWeb && defaultTargetPlatform == TargetPlatform.iOS) {
        // iPhone: vẫn đọc hướng dẫn khi tắt màn hình, nhạc đang mở chỉ nhỏ lại.
        await tts.setSharedInstance(true);
        await tts.setIosAudioCategory(
          IosTextToSpeechAudioCategory.playback,
          [
            IosTextToSpeechAudioCategoryOptions.duckOthers,
            IosTextToSpeechAudioCategoryOptions.mixWithOthers,
          ],
          IosTextToSpeechAudioMode.voicePrompt,
        );
      }
      if (fresh) await _useFemaleVoice(tts);
      await tts.setSpeechRate(kIsWeb ? speechRateWeb : speechRateDevice);
      await tts.setPitch(pitch);
      // Chờ đọc xong mới trả về: trợ lý hỏi lại rồi mới bật micro, để micro
      // không nghe lẫn giọng của chính app.
      await tts.awaitSpeakCompletion(true);
      await tts.stop();
      // Máy không có giọng đọc có thể không bao giờ báo xong: đặt giới hạn.
      await tts
          .speak(text)
          .timeout(Duration(seconds: 4 + text.length ~/ 8), onTimeout: () => 0);
    } catch (_) {
      // Không có giọng đọc tiếng Việt: chỉ hiện chữ.
    }
  }

  /// Giọng trợ lý: nữ, tiếng Việt, cao hơn bình thường một chút cho trong
  /// và trẻ (kiểu trợ lý AI), nói nhanh vừa phải.
  static const pitch = 1.15;
  static const speechRateWeb = 1.05;
  static const speechRateDevice = 0.52;

  Future<void> _useFemaleVoice(FlutterTts tts) async {
    await tts.setLanguage('vi-VN');
    try {
      final voices = await tts.getVoices;
      final voice = pickFemaleVietnameseVoice(voices is List ? voices : []);
      if (voice != null) await tts.setVoice(voice);
    } catch (_) {
      // Không đọc được danh sách giọng: dùng giọng tiếng Việt mặc định.
    }
  }

  @override
  Future<void> stopSpeaking() async {
    try {
      await _tts?.stop();
    } catch (_) {}
  }
}

/// Chọn giọng nữ tiếng Việt tốt nhất trong danh sách giọng của máy.
///
/// Tên giọng nữ đã biết: Edge "Microsoft HoaiMy Online (Natural)", Chrome
/// "Google Tiếng Việt", iPhone "Linh", Android "vi-vn-x-gft-…". Giọng nam đã
/// biết (NamMinh, Microsoft An) bị loại. Ưu tiên giọng tự nhiên/online.
/// Trả về {'name', 'locale'} cho FlutterTts.setVoice, hoặc null.
Map<String, String>? pickFemaleVietnameseVoice(List<dynamic> voices) {
  const female = [
    'hoaimy',
    'hoài my',
    'hoai my',
    'linh',
    'google tiếng việt',
    'google tieng viet',
    'vi-vn-x-gft',
    'vi-vn-standard-a',
    'vi-vn-standard-c',
    'vi-vn-wavenet-a',
    'vi-vn-wavenet-c',
  ];
  const male = [
    'namminh',
    'nam minh',
    'microsoft an',
    'vi-vn-x-vid',
    'vi-vn-x-vie',
  ];
  Map<String, String>? best;
  var bestScore = -1;
  for (final raw in voices) {
    if (raw is! Map) continue;
    final name = '${raw['name'] ?? ''}';
    final locale = '${raw['locale'] ?? raw['lang'] ?? ''}';
    final key = name.toLowerCase();
    final lang = locale.toLowerCase().replaceAll('_', '-');
    if (name.isEmpty || !(lang.startsWith('vi') || key.startsWith('vi-'))) {
      continue;
    }
    final gender = '${raw['gender'] ?? ''}'.toLowerCase();
    if (gender == 'male' || male.any(key.contains)) continue;
    var score = 1;
    if (gender == 'female') score += 4;
    if (female.any(key.contains)) score += 4;
    if (key.contains('natural') ||
        key.contains('online') ||
        key.contains('neural') ||
        key.contains('network')) {
      score += 2;
    }
    if (score > bestScore) {
      bestScore = score;
      best = {'name': name, 'locale': locale};
    }
  }
  return best;
}
