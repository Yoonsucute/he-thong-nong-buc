import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';

import 'cloud_audio.dart';
import 'live_mic_stub.dart' if (dart.library.io) 'live_mic_native.dart';
import 'mic_recorder.dart';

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
  DeviceVoiceIO._() : _speech = SpeechToText(), _useNativeGemini = true;
  static final instance = DeviceVoiceIO._();

  /// Dùng trong test: bộ nhận dạng riêng, không phải bản dùng chung.
  @visibleForTesting
  DeviceVoiceIO.forTest(SpeechToText speech)
    : _speech = speech,
      _useNativeGemini = false;

  /// Chờ người dùng bắt đầu nói tối đa chừng này. Trước đây 3 giây im lặng
  /// tính từ lúc bật micro: nghe trợ lý chào xong, người dùng mở miệng sau
  /// 2–3 giây thì micro đã tắt ("Chưa nghe rõ") dù họ đang nói.
  static const waitForSpeech = Duration(seconds: 8);

  /// Đã nghe thấy chữ: im lặng chừng này coi như nói xong câu.
  static const pauseAfterWords = Duration(seconds: 3);

  final SpeechToText _speech;
  bool _heardWords = false;
  FlutterTts? _tts;
  int _speakingGeneration = 0;
  bool? _ready;
  String _lastWords = '';
  bool _finished = false;

  /// Lượt nghe hiện tại. Sự kiện trạng thái/lỗi là chung cho mọi lượt, nên
  /// chỉ nhận khi máy đã báo "đang nghe" cho lượt này ([_live]): sự kiện
  /// "xong" đến muộn của lượt trước (nghe câu gọi trợ lý) không làm hỏng lượt
  /// mới.
  int _session = 0;
  bool _live = false;
  bool _minListenElapsed = false;
  Timer? _minListenTimer;
  bool _preferServerStt = false;

  final bool _useNativeGemini;

  bool get usesGeminiConversation =>
      _useNativeGemini &&
      !kIsWeb &&
      defaultTargetPlatform == TargetPlatform.android;

  bool _allowServerFallback = true;
  bool _usingServerStt = false;
  static const serverSttUnavailable = 'server_stt_unavailable';
  String Function()? cloudSttUrl;
  void Function(String words, bool done)? _onWords;
  void Function(String error)? _onError;

  // Web Speech API dùng mã BCP 47 (vi-VN); Android/iOS dùng vi_VN.
  static String get _locale => kIsWeb ? 'vi-VN' : 'vi_VN';

  bool get _canUseServerStt =>
      !kIsWeb &&
      directMicSupported &&
      _allowServerFallback &&
      cloudSttUrl != null;

  void _triggerServerStt(
    int session, {
    bool live = false,
    bool Function(String)? wakePhraseMatches,
  }) {
    final url = cloudSttUrl?.call();
    if (session != _session) return;
    if (url == null) {
      _onError?.call(serverSttUnavailable);
      return;
    }
    _usingServerStt = true;
    _preferServerStt = true;
    _finished = false;
    void onPartial(String text) {
      if (session == _session && !_finished) _onWords?.call(text, false);
    }

    final recognition = live
        ? streamAndTranscribe(
            sttUrl: url,
            onPartial: onPartial,
            wakePhraseMatches: wakePhraseMatches,
          )
        : recordAndTranscribe(sttUrl: url, onProgress: onPartial);
    unawaited(
      recognition.then((text) {
        if (session != _session || _finished) return;
        _finished = true;
        if (text == null) {
          _onError?.call(
            wakePhraseMatches != null && wakeMicDenied
                ? 'permission_denied'
                : serverSttUnavailable,
          );
        } else {
          _onWords?.call(text, true);
        }
      }),
    );
  }

  void _finish({bool force = false}) {
    if (_finished || (!force && !_live)) return;
    _finished = true;
    _minListenTimer?.cancel();
    if (_lastWords.trim().isEmpty && !_minListenElapsed) {
      if (_canUseServerStt) {
        _triggerServerStt(_session);
        return;
      }
      _onError?.call('speech_unavailable');
      return;
    }
    _onWords?.call(_lastWords, true);
  }

  @override
  Future<bool> listen({
    required void Function(String words, bool done) onWords,
    required void Function(String error) onError,
    bool allowServerFallback = true,
    bool Function(String)? wakePhraseMatches,
  }) async {
    final session = ++_session;
    _live = false;
    _allowServerFallback = allowServerFallback;
    final useGemini = usesGeminiConversation;
    _usingServerStt = useGemini;
    // Lượt trước còn nghe (ví dụ đang nghe câu gọi): hủy, không lấy kết quả.
    await Future.wait([cancelDirectMic(), cancelLiveMic()]);
    if (_speech.isListening) {
      _finished = true;
      await _speech.cancel();
    }
    if (session != _session) return true;
    _onWords = onWords;
    _onError = onError;
    _lastWords = '';
    _finished = false;
    _heardWords = false;
    // Trên Android, máy chủ dùng Gemini Live cho cả lượt hỏi và câu gọi.
    if (useGemini) {
      if (session == _session) {
        _triggerServerStt(
          session,
          live: true,
          wakePhraseMatches: wakePhraseMatches,
        );
      }
      return true;
    }
    if (_preferServerStt && _canUseServerStt) {
      _triggerServerStt(session);
      return true;
    }
    _minListenElapsed = false;
    _minListenTimer?.cancel();
    _minListenTimer = Timer(const Duration(milliseconds: 500), () {
      if (session == _session) _minListenElapsed = true;
    });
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
              _finish(force: true);
            } else {
              // Lỗi của chính bộ nhận giọng nói (không có quyền micro, dịch
              // vụ không chạy...): lần sau dùng nhận dạng trên máy chủ.
              _preferServerStt = true;
              if (_finished) return;
              _finished = true;
              _minListenTimer?.cancel();
              if (_canUseServerStt) {
                _triggerServerStt(_session);
                return;
              }
              _onError?.call(error.errorMsg);
            }
          },
          onStatus: (status) {
            if (status == SpeechToText.listeningStatus) {
              _live = true;
            } else if (status == SpeechToText.doneStatus ||
                status == SpeechToText.notListeningStatus) {
              if (_live) {
                _finish();
              } else if (!_finished) {
                _preferServerStt = true;
                _finished = true;
                _minListenTimer?.cancel();
                if (_canUseServerStt) {
                  _triggerServerStt(_session);
                  return;
                }
                _onError?.call('speech_unavailable');
              }
            }
          },
        );
      }
    } catch (_) {
      _ready = false;
    }
    if (_ready != true) {
      _preferServerStt = true;
      if (_canUseServerStt) {
        _triggerServerStt(session);
        return true;
      }
      return false;
    }
    // Trình duyệt (Web Speech) báo "đã đang nghe" nếu lượt trước chưa tắt
    // hẳn: hủy, chờ một chút rồi thử lại, không để lỗi lọt ra ngoài.
    for (var attempt = 0; ; attempt++) {
      try {
        await _startListening(session);
        return true;
      } catch (_) {
        // Lượt mới hơn đã thay lượt này: không báo hỏng micro.
        if (session != _session) return true;
        if (attempt >= 2) return false;
        try {
          await _speech.cancel();
        } catch (_) {}
        await Future<void>.delayed(const Duration(milliseconds: 350));
        if (session != _session) return true;
      }
    }
  }

  Future<void> _startListening(int session) {
    return _speech.listen(
      onResult: (SpeechRecognitionResult result) {
        if (session != _session) return;
        _lastWords = result.recognizedWords;
        if (!_heardWords && _lastWords.trim().isNotEmpty) {
          // Người dùng đã bắt đầu nói: từ giờ im lặng 3 giây là xong câu.
          _heardWords = true;
          try {
            _speech.changePauseFor(pauseAfterWords);
          } catch (_) {
            // Lượt nghe vừa kết thúc: không cần đổi nữa.
          }
        }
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
        pauseFor: waitForSpeech,
      ),
    );
  }

  @override
  Future<void> stopListening() async {
    if (_usingServerStt) {
      _session++;
      _usingServerStt = false;
    }
    _minListenTimer?.cancel();
    await Future.wait([cancelDirectMic(), cancelLiveMic()]);
    if (_speech.isListening) await _speech.stop();
  }

  void finishConversationSpeech() => finishLiveMic();

  @override
  Future<void> speak(String text) async {
    if (text.trim().isEmpty) return;
    try {
      // Tránh nhận phần âm thanh còn dội lại qua loa ngay sau khi phát.
      await _playSpeech(text, ++_speakingGeneration);
    } finally {
      if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
        await Future<void>.delayed(const Duration(milliseconds: 350));
      }
    }
  }

  Future<void> _playSpeech(String text, int generation) async {
    try {
      // Đọc bằng giọng đúng tiếng của câu trả lời: người dùng nói tiếng Việt
      // thì trợ lý đáp và đọc tiếng Việt, nói tiếng Anh thì đọc tiếng Anh.
      final language = looksEnglish(text) ? 'en' : 'vi';
      await stopAudio();
      if (_tts != null) {
        try {
          await _tts!.stop();
        } catch (_) {}
      }
      if (generation != _speakingGeneration) return;
      // Trên trình duyệt: ưu tiên giọng máy chủ (/api/tts hỗ trợ cả vi và en)
      // để tự nhiên và tránh lỗi SpeechSynthesisErrorEvent của Web Speech API.
      if (kIsWeb && _cloud && await _speakFromServer(text, language)) return;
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
      // Chờ đọc xong mới trả về: trợ lý hỏi lại rồi mới bật micro, để micro
      // không nghe lẫn giọng của chính app.
      await tts.awaitSpeakCompletion(true);
      await tts.stop();
      if (generation != _speakingGeneration) return;
      if (!await _useVoiceFor(tts, language, femaleOnly: _cloud)) {
        if (generation != _speakingGeneration) return;
        // Trình duyệt không có giọng nữ tiếng này: đọc bằng giọng tạo ở máy chủ.
        if (await _speakFromServer(text, language)) return;
        if (generation != _speakingGeneration) return;
        // Máy chủ không đọc được: dùng giọng bất kỳ của tiếng đó nếu có.
        if (!await _useVoiceFor(tts, language, femaleOnly: false)) return;
      }
      await tts.setSpeechRate(kIsWeb ? speechRateWeb : speechRateDevice);
      await tts.setPitch(pitch);
      if (generation != _speakingGeneration) return;
      // Máy không có giọng đọc có thể không bao giờ báo xong: đặt giới hạn.
      await tts
          .speak(text)
          .timeout(
            Duration(seconds: 4 + text.length ~/ 8),
            onTimeout: () async {
              if (generation == _speakingGeneration) await tts.stop();
              return 0;
            },
          );
    } catch (_) {
      // Không có giọng đọc tiếng Việt: chỉ hiện chữ.
    }
  }

  /// Giọng trợ lý: nữ, tiếng Việt, cao hơn bình thường một chút cho trong
  /// và trẻ (kiểu trợ lý AI), nói nhanh vừa phải.
  static const pitch = 1.15;
  static const speechRateWeb = 1.05;
  static const speechRateDevice = 0.52;

  /// Địa chỉ tải câu trả lời đã đọc thành tiếng từ máy chủ (`/api/tts`),
  /// dùng trên web khi trình duyệt không có giọng nữ đúng tiếng.
  String Function(String text, String language)? cloudVoiceUrl;
  bool get _cloud => cloudAudioSupported && cloudVoiceUrl != null;

  Future<bool> _speakFromServer(String text, String language) async {
    final url = cloudVoiceUrl?.call(text, language);
    if (url == null || !cloudAudioSupported) return false;
    // Máy chủ cần vài giây để tạo giọng, cộng thời gian đọc câu.
    return playAudioUrl(url, timeout: Duration(seconds: 15 + text.length ~/ 8));
  }

  /// Giọng đã chọn cho từng tiếng ('vi', 'en', chỉ giọng nữ hay giọng bất
  /// kỳ); null = máy không có giọng như vậy.
  final _voiceFor = <String, Map<String, String>?>{};
  List<dynamic>? _voiceList;
  String? _activeVoice;

  /// Đặt giọng cho tiếng [language]. Trả về false khi máy có danh sách giọng
  /// nhưng không có giọng hợp: thà chỉ hiện chữ còn hơn để giọng tiếng Anh
  /// đọc sai câu tiếng Việt. [femaleOnly]: chỉ nhận giọng nữ (trên web, giọng
  /// khác thì để máy chủ đọc bằng giọng nữ).
  Future<bool> _useVoiceFor(
    FlutterTts tts,
    String language, {
    required bool femaleOnly,
  }) async {
    final key = femaleOnly ? '$language-female' : language;
    if (!_voiceFor.containsKey(key)) {
      final voices = _voiceList ??= await _voices(tts);
      if (voices.isEmpty) {
        if (femaleOnly) return false;
        // Không đọc được danh sách giọng: đặt ngôn ngữ, để máy tự chọn giọng.
        if (_activeVoice != language) {
          await tts.setLanguage(language == 'en' ? 'en-US' : 'vi-VN');
          _activeVoice = language;
        }
        return true;
      }
      _voiceFor[key] = femaleOnly
          ? pickFemaleVoice(voices, language)
          : pickVoice(voices, language);
    }
    final voice = _voiceFor[key];
    if (voice == null) return false;
    if (_activeVoice != voice['name']) {
      await tts.setLanguage(voice['locale']!);
      await tts.setVoice(voice);
      _activeVoice = voice['name'];
    }
    return true;
  }

  /// Danh sách giọng của máy. Chrome nạp giọng chậm: lần hỏi đầu thường trả về
  /// danh sách rỗng, nên trên web hỏi lại trong khoảng 2 giây.
  Future<List<dynamic>> _voices(FlutterTts tts) async {
    for (var attempt = 0; attempt < (kIsWeb ? 10 : 1); attempt++) {
      try {
        final voices = await tts.getVoices;
        if (voices is List && voices.isNotEmpty) return voices;
      } catch (_) {
        return const [];
      }
      await Future<void>.delayed(const Duration(milliseconds: 200));
    }
    return const [];
  }

  @override
  Future<void> stopSpeaking() async {
    _speakingGeneration++;
    await stopAudio();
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

/// Giọng nữ cho tiếng [language] ('vi' hoặc 'en'), hoặc null.
Map<String, String>? pickFemaleVoice(List<dynamic> voices, String language) =>
    language == 'vi'
    ? pickFemaleVietnameseVoice(voices)
    : pickFemaleEnglishVoice(voices);

/// Giọng cho tiếng [language] ('vi' hoặc 'en'): ưu tiên giọng nữ; máy chỉ có
/// giọng nam (ví dụ Windows chỉ cài "Microsoft An") thì vẫn dùng giọng đó.
Map<String, String>? pickVoice(List<dynamic> voices, String language) {
  return pickFemaleVoice(voices, language) ?? _anyVoice(voices, language);
}

Map<String, String>? _anyVoice(List<dynamic> voices, String language) {
  for (final raw in voices) {
    if (raw is! Map) continue;
    final name = '${raw['name'] ?? ''}';
    final locale = '${raw['locale'] ?? raw['lang'] ?? ''}';
    if (name.isNotEmpty && locale.toLowerCase().startsWith(language)) {
      return {'name': name, 'locale': locale};
    }
  }
  return null;
}

/// Giọng nữ tiếng Anh: Windows "Zira"/"Aria"/"Jenny", Mac/iPhone "Samantha",
/// Chrome "Google US English", Android "en-us-x-…" giọng nữ. Ưu tiên en-US.
Map<String, String>? pickFemaleEnglishVoice(List<dynamic> voices) {
  const female = [
    'zira',
    'aria',
    'jenny',
    'michelle',
    'samantha',
    'karen',
    'moira',
    'tessa',
    'google us english',
    'google uk english female',
    'en-us-x-sfg',
    'en-us-x-tpc',
    'en-us-x-iob',
  ];
  const male = ['david', 'mark', 'guy', 'daniel', 'alex', 'fred', 'male'];
  Map<String, String>? best;
  var bestScore = -1;
  for (final raw in voices) {
    if (raw is! Map) continue;
    final name = '${raw['name'] ?? ''}';
    final locale = '${raw['locale'] ?? raw['lang'] ?? ''}';
    final key = name.toLowerCase();
    final lang = locale.toLowerCase().replaceAll('_', '-');
    if (name.isEmpty || !lang.startsWith('en')) continue;
    final gender = '${raw['gender'] ?? ''}'.toLowerCase();
    final isFemale = gender == 'female' || female.any(key.contains);
    if (gender == 'male' || (!isFemale && male.any(key.contains))) continue;
    if (!isFemale) continue;
    var score = 1;
    if (lang == 'en-us') score += 2;
    if (key.contains('natural') || key.contains('online')) score += 1;
    if (score > bestScore) {
      bestScore = score;
      best = {'name': name, 'locale': locale};
    }
  }
  return best;
}

final _englishHints = RegExp(
  r"\b(the|to|in|at|is|it|its|what|whats|where|which|who|how|show|open|find|"
  r"route|directions?|navigate|weather|hello|hi|hey|thanks?|map|alerts?|"
  r"settings?|raining|rain|temperature|from|me|my|please|can|could|you|your|"
  r"i|am|are|was|hottest|hot|station|stations|go|get|take|stop|start|yes|no|"
  r"okay|cancel|help|now|today|tomorrow|there|here|far|left|right|turn|next|"
  r"again|another|sorry|checking|don't|isn't|i'm|let's|starting|started|"
  r"navigation|navigating|finding|found|minutes?|about|and|of|for|with|this|"
  r"that|will|not|there's|ok|stopped|stopping|done|arrived|ahead)\b",
);
final _vietnameseHints = RegExp(
  r'\b(toi|minh|ban|cho|den|di|duong|nao|gi|khong|ko|co|o|tai|tu|xem|mo|'
  r'tim|tram|nong|mua|thoi tiet|bao nhieu|bao xa|dau|nhe|nha|oi|la|cua|voi|'
  r'giup|chao|xin|cam on|duoc|roi|sao|may|gio|hom nay|ngay mai|dan|dung|tat|'
  r'bat|nhat|nhu|the nao|vay|canh bao|cai dat|ban do|nhiet do|re|trai|phai|'
  r'tiep|nua|khac|dinh vi|vi tri|bay gio)\b',
);

/// Câu tiếng Anh: không có chữ có dấu và nhiều từ tiếng Anh hơn từ tiếng
/// Việt không dấu. Dùng để chọn giọng đọc đúng tiếng của câu.
bool looksEnglish(String text) {
  final hasNonAscii = text.runes.any(
    (c) => c > 0x7F && !(c >= 0x2000 && c <= 0x206F),
  );
  if (hasNonAscii) return false;
  final plain = text.toLowerCase();
  return _englishHints.allMatches(plain).length >
      _vietnameseHints.allMatches(plain).length;
}
