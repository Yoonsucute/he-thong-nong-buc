import 'dart:async';
import 'dart:ui' show ImageFilter;

import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../models/assistant.dart';
import '../services/voice_io.dart';
import '../theme/app_theme.dart';
import 'assistant_avatar.dart';

/// Mở trợ lý AI kiểu trợ lý giọng nói của điện thoại: màn hình mờ tối đi, ảnh
/// đại diện trợ lý nhảy lên rồi nói, lời nói hiện thành chữ to. Dưới cùng là
/// nút X (tắt trợ lý) và nút "Hỏi HeatWatch" (bấm để nói).
///
/// Có [greeting] thì trợ lý chào trước (hiện chữ và đọc to), [reminder] thì
/// đọc lại câu hỏi đang dở (không thêm chữ mới); đọc xong thì tự nghe. Không có
/// cả hai thì nghe ngay. Người dùng chỉ cần nói; nút bàn phím để gõ khi cần.
/// Câu nói gửi cho [ask].
///
/// Câu trả lời chỉ để trò chuyện thì trợ lý ở lại, đọc lên, và nếu vừa hỏi lại
/// ("Bạn muốn đi đến đâu?") thì tự nghe tiếp. Lệnh cần app làm (tìm đường, mở
/// tab, dẫn đường…) thì trợ lý thu lại và trả về để màn hình chính làm.
///
/// Có [question] (người dùng gọi "Xin chào trợ lý AI, thời tiết ở Huế") thì
/// trợ lý nhảy lên rồi trả lời luôn câu đó, không chào.
///
/// Bấm X, chạm vào chỗ trống hoặc nút Quay lại: trợ lý ngừng nói, ngừng nghe,
/// trả về null. Người dùng đã nói ít nhất một câu (gọi "Xin chào trợ lý AI"
/// cũng tính) mà sau đó im lặng
/// [assistantIdleClose] thì trợ lý cũng tự tắt như vậy.
Future<AssistantCommand?> showVoiceAssistant(
  BuildContext context, {
  required Future<AssistantCommand> Function(String text) ask,
  required VoiceIO voice,
  AssistantConversation? conversation,
  String? greeting,
  String? reminder,
  String? question,
  bool calledByVoice = false,
}) async {
  final command = await showGeneralDialog<AssistantCommand>(
    context: context,
    barrierDismissible: true,
    barrierLabel: AppStrings.of(context).assistantClose,
    barrierColor: Colors.black.withValues(alpha: .45),
    transitionDuration: const Duration(milliseconds: 320),
    pageBuilder: (_, _, _) => VoiceAssistantSheet(
      ask: ask,
      voice: voice,
      conversation: conversation,
      greeting: greeting,
      reminder: reminder,
      question: question,
      calledByVoice: calledByVoice,
    ),
    // Nền mờ dần như trợ lý của điện thoại.
    transitionBuilder: (context, animation, _, child) => BackdropFilter(
      filter: ImageFilter.blur(
        sigmaX: 10 * animation.value,
        sigmaY: 10 * animation.value,
      ),
      child: FadeTransition(opacity: animation, child: child),
    ),
  );
  // Tắt mà không có lệnh: im lặng luôn, không đọc nốt câu đang dở.
  if (command == null) await voice.stopSpeaking();
  return command;
}

enum _Phase { listening, thinking, speaking, idle }

/// Người dùng đã nói câu đầu tiên mà sau đó im lặng chừng này (tính từ lúc
/// trợ lý nói xong và bắt đầu nghe) thì trợ lý tự tắt.
const assistantIdleClose = Duration(seconds: 6);

class VoiceAssistantSheet extends StatefulWidget {
  const VoiceAssistantSheet({
    super.key,
    required this.ask,
    required this.voice,
    this.conversation,
    this.greeting,
    this.reminder,
    this.question,
    this.calledByVoice = false,
  });
  final Future<AssistantCommand> Function(String text) ask;
  final VoiceIO voice;

  /// Câu chào khi mở: hiện chữ và đọc to, rồi nghe.
  final String? greeting;

  /// Câu hỏi đang chờ trả lời: chỉ đọc lại (chữ đã có), rồi nghe.
  final String? reminder;

  /// Câu người dùng nói ngay sau câu gọi: trả lời luôn.
  final String? question;

  /// Mở bằng câu gọi "Xin chào trợ lý AI": câu gọi là câu đầu tiên người
  /// dùng nói, nên im lặng [assistantIdleClose] sau đó là tự tắt. Bấm nút mở
  /// thì chờ người dùng nói câu đầu.
  final bool calledByVoice;

  /// Hội thoại dùng chung với màn hình chính; null thì trợ lý tự tạo.
  final AssistantConversation? conversation;

  @override
  State<VoiceAssistantSheet> createState() => _VoiceAssistantSheetState();
}

class _VoiceAssistantSheetState extends State<VoiceAssistantSheet>
    with TickerProviderStateMixin {
  /// Chỉ hiện vài câu gần nhất, như phụ đề.
  static const shownTurns = 4;
  static const maxInputChars = 300;

  final _typed = TextEditingController();
  final _typedFocus = FocusNode();
  final _scroll = ScrollController();
  late final AssistantConversation _chat =
      widget.conversation ?? AssistantConversation();

  /// Vòng sáng quanh ảnh đại diện khi đang nghe.
  late final AnimationController _pulse = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 900),
  );

  /// Ảnh đại diện nhảy lên khi mở.
  late final AnimationController _jump = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 650),
  );
  _Phase _phase = _Phase.idle;
  String _words = '';
  String? _message;
  bool _micUnavailable = false;
  bool _typing = false;

  /// Người dùng đã nói (hoặc gõ) ít nhất một câu trong lần mở này (kể cả
  /// câu gọi "Xin chào trợ lý AI").
  late bool _spoke = widget.calledByVoice;

  /// Đếm [assistantIdleClose] im lặng sau câu đầu tiên; hết giờ thì tắt.
  Timer? _idle;

  /// Người dùng bấm "Xong" khi đang nghe: không nghe lại tự động.
  bool _stoppedByUser = false;

  /// Nghỉ ngắn giữa hai lượt nghe im lặng.
  Timer? _again;

  @override
  void initState() {
    super.initState();
    _chat.addListener(_scrollToEnd);
    final jumped = _jump.forward();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (!mounted) return;
      _scrollToEnd();
      final greeting = widget.greeting?.trim() ?? '';
      final reminder = widget.reminder?.trim() ?? '';
      final question = widget.question?.trim() ?? '';
      if (question.isNotEmpty) {
        await jumped.orCancel.catchError((_) {});
        if (_open) unawaited(_ask(question));
        return;
      }
      if (greeting.isEmpty && reminder.isEmpty) {
        // Gọi để hỏi tiếp: câu hỏi vừa được đọc, nghe ngay.
        unawaited(_listen());
        return;
      }
      // Mở lại nhiều lần: không chép thêm câu chào giống hệt câu cuối.
      final last = _chat.turns.isEmpty ? null : _chat.turns.last;
      final repeated =
          last != null && !last.fromUser && last.text.trim() == greeting;
      if (greeting.isNotEmpty && !repeated) {
        _chat.addAssistant(greeting, awaiting: _chat.awaiting);
      }
      setState(() => _phase = _Phase.speaking);
      // Nhảy lên xong rồi mới nói.
      await jumped.orCancel.catchError((_) {});
      if (!_open || _phase != _Phase.speaking) return;
      unawaited(_speakThenListen(greeting.isNotEmpty ? greeting : reminder));
    });
  }

  /// Trợ lý nói trước (chữ đã hiện), nói xong thì nghe. Người dùng bấm nút
  /// hỏi hoặc nút bàn phím giữa chừng thì ngắt lời ngay.
  Future<void> _speakThenListen(String text) async {
    setState(() => _phase = _Phase.speaking);
    await widget.voice.speak(text);
    if (!_open || _phase != _Phase.speaking) return;
    if (_micUnavailable) {
      setState(() => _phase = _Phase.idle);
    } else {
      await _listen();
    }
  }

  @override
  void dispose() {
    _idle?.cancel();
    _again?.cancel();
    _chat.removeListener(_scrollToEnd);
    if (widget.conversation == null) _chat.dispose();
    unawaited(widget.voice.stopListening());
    _pulse.dispose();
    _jump.dispose();
    _typed.dispose();
    _typedFocus.dispose();
    _scroll.dispose();
    super.dispose();
  }

  /// Danh sách xếp ngược (câu mới nhất ở đáy, vị trí 0): luôn thấy câu mới.
  void _scrollToEnd() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients && _scroll.offset != 0) _scroll.jumpTo(0);
    });
  }

  /// Trợ lý còn mở. Người dùng tắt (nút X, chạm chỗ trống, nút Quay lại) thì
  /// không nghe, không nói thêm nữa dù câu đang đọc vừa kết thúc.
  bool get _open => mounted && (ModalRoute.of(context)?.isActive ?? true);

  Future<void> _listen() async {
    // Không chặn khi lần trước micro hỏng: người dùng vừa cho phép micro
    // thì bấm nút hỏi là thử lại được, không phải mở lại app.
    if (!_open) return;
    final s = AppStrings.of(context);
    _stoppedByUser = false;
    // Sau câu đầu tiên: bắt đầu đếm giờ im lặng (nghe lại sau một lượt im
    // lặng thì đếm tiếp, không đếm lại từ đầu).
    if (_spoke) _idle ??= Timer(assistantIdleClose, _closeIdle);
    final began = DateTime.now();
    setState(() {
      _phase = _Phase.listening;
      _words = '';
      _message = null;
    });
    _pulse.repeat(reverse: true);
    final started = await widget.voice.listen(
      onWords: (words, done) {
        if (!mounted || _phase != _Phase.listening) return;
        final voice = widget.voice;
        setState(() => _words = words);
        // Người dùng đang nói: thôi đếm giờ im lặng.
        if (words.trim().isNotEmpty) _stopIdle();
        if (!done) return;
        _pulse.stop();
        if (words.trim().isEmpty) {
          if (voice is DeviceVoiceIO && voice.usesGeminiConversation) {
            _closeIdle();
            return;
          }
          if (_idle != null && !_stoppedByUser) {
            // Còn trong giờ chờ: nghe tiếp, không báo "chưa nghe rõ".
            unawaited(_listenAgain(began));
            return;
          }
          setState(() {
            _phase = _Phase.idle;
            _message = s.voiceNotHeard;
          });
        } else {
          unawaited(_ask(words));
        }
      },
      onError: (error) {
        if (!mounted || _phase != _Phase.listening) return;
        _pulse.stop();
        if (error == DeviceVoiceIO.serverSttUnavailable) {
          _stopIdle();
          setState(() {
            _phase = _Phase.idle;
            _words = '';
            _message = s.voiceServerUnavailable;
          });
          return;
        }
        final blocked = RegExp(
          'permission|not-allowed|not_allowed|service-not-allowed|audio-capture|speech_unavailable|speech-unavailable|insufficient',
          caseSensitive: false,
        ).hasMatch(error);
        if (!blocked && _idle != null && !_stoppedByUser) {
          unawaited(_listenAgain(began));
          return;
        }
        // Micro bị chặn hoặc dịch vụ giọng nói máy không hỗ trợ: mở sẵn ô gõ chữ.
        _stopIdle();
        setState(() {
          _phase = _Phase.idle;
          _words = '';
          _micUnavailable = blocked;
          if (blocked) _typing = true;
          _message = blocked ? s.voiceMicBlocked : s.voiceNotHeard;
        });
      },
    );
    if (!mounted) return;
    if (started) {
      _micUnavailable = false;
    } else {
      _pulse.stop();
      _stopIdle();
      setState(() {
        _phase = _Phase.idle;
        _micUnavailable = true;
        _message = s.voiceUnavailable;
        // Không nói được thì mở sẵn ô gõ chữ.
        _typing = true;
      });
    }
  }

  Future<void> _ask(String text) async {
    final clean = text.trim();
    if (clean.isEmpty || _phase == _Phase.thinking) return;
    if (clean.length > maxInputChars) {
      await widget.voice.stopListening();
      _pulse.stop();
      setState(() {
        _phase = _Phase.idle;
        _words = '';
        _message = AppStrings.of(context).voiceTooLong;
      });
      return;
    }
    _spoke = true;
    _stopIdle();
    await widget.voice.stopListening();
    await widget.voice.stopSpeaking();
    _pulse.stop();
    _typed.clear();
    _chat.addUser(clean);
    setState(() {
      _phase = _Phase.thinking;
      _words = '';
      _message = null;
    });
    final AssistantCommand command;
    try {
      command = await widget.ask(clean);
    } catch (error) {
      _chat.removePendingUser(clean);
      if (!mounted) return;
      setState(() {
        _phase = _Phase.idle;
        _message = '$error';
      });
      return;
    }
    // Người dùng đã tắt trợ lý trong lúc chờ: bỏ câu trả lời, không làm lệnh.
    if (!mounted || !_open) return;
    _chat.addAssistant(
      command.reply,
      awaiting: command.awaiting,
      // Giờ đi quá 5 giờ dự báo, hoặc chưa biết nơi đi: nhớ chuyến đi, lượt
      // sau chỉ cần nói giờ (hoặc nơi đang đứng).
      trip: command.pendingTrip,
      place: command.mentionedPlace,
    );
    if (!command.isConversation) {
      Navigator.of(context).pop(command);
      return;
    }
    // Trò chuyện: đọc câu trả lời; nếu trợ lý vừa hỏi lại thì nghe tiếp.
    setState(() => _phase = _Phase.speaking);
    await widget.voice.speak(command.reply);
    if (!_open || _phase != _Phase.speaking) return;
    // Nói xong thì nghe tiếp (người dùng đang gõ chữ thì chỉ nghe khi trợ lý
    // vừa hỏi lại); im lặng [assistantIdleClose] thì tự tắt.
    if (!_micUnavailable && (command.awaiting.isNotEmpty || !_typing)) {
      await _listen();
    } else {
      setState(() => _phase = _Phase.idle);
    }
  }

  /// Nút "Hỏi HeatWatch": đang nghe thì gửi ngay, đang nói thì ngắt lời để
  /// nghe, đang rảnh thì nghe.
  Future<void> _toggleMic() async {
    if (_phase == _Phase.listening) {
      _stoppedByUser = true;
      _stopIdle();
      final voice = widget.voice;
      if (voice is DeviceVoiceIO && voice.usesGeminiConversation) {
        voice.finishConversationSpeech();
      } else {
        await voice.stopListening();
      }
      return;
    }
    if (_phase == _Phase.speaking) {
      await widget.voice.stopSpeaking();
      if (!mounted) return;
    }
    if (_phase == _Phase.idle || _phase == _Phase.speaking) await _listen();
  }

  /// Nút bàn phím: chuyển sang gõ chữ. Dừng nghe, dừng nói.
  void _showKeyboard() {
    // Đang gõ chữ: không tự tắt.
    _stopIdle();
    if (_phase == _Phase.speaking) unawaited(widget.voice.stopSpeaking());
    if (_phase == _Phase.listening) unawaited(widget.voice.stopListening());
    _pulse.stop();
    setState(() {
      if (_phase != _Phase.thinking) _phase = _Phase.idle;
      _words = '';
      _typing = true;
    });
    _typedFocus.requestFocus();
  }

  /// Một lượt nghe vừa xong mà im lặng: nghe lượt mới. Lượt kết thúc quá
  /// nhanh (máy báo xong ngay) thì nghỉ một chút để không quay vòng liên tục.
  Future<void> _listenAgain(DateTime began) async {
    if (DateTime.now().difference(began) < const Duration(seconds: 1)) {
      final rested = Completer<void>();
      _again?.cancel();
      _again = Timer(const Duration(milliseconds: 600), rested.complete);
      await rested.future;
    }
    if (!_open || _phase != _Phase.listening || _idle == null) return;
    await _listen();
  }

  void _stopIdle() {
    _idle?.cancel();
    _idle = null;
  }

  /// Hết [assistantIdleClose] mà người dùng không nói gì thêm: tắt trợ lý.
  void _closeIdle() {
    _idle = null;
    if (!_open || _phase != _Phase.listening) return;
    _close();
  }

  /// Nút X: tắt trợ lý. Ngừng nghe, ngừng nói rồi thu lại.
  void _close() {
    _stopIdle();
    _pulse.stop();
    _phase = _Phase.idle;
    unawaited(widget.voice.stopListening());
    unawaited(widget.voice.stopSpeaking());
    Navigator.of(context).pop();
  }

  /// Một câu như phụ đề: câu của trợ lý chữ to kèm ảnh đại diện nhỏ, câu của
  /// người dùng chữ nhạt bên phải.
  Widget _caption(ChatTurn turn) {
    if (turn.fromUser) {
      return Align(
        alignment: Alignment.centerRight,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 4),
          child: Text(
            turn.text,
            textAlign: TextAlign.right,
            style: const TextStyle(
              fontSize: 15,
              color: Colors.white70,
              fontStyle: FontStyle.italic,
            ),
          ),
        ),
      );
    }
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Padding(
            padding: EdgeInsets.only(right: 8, top: 2),
            child: AssistantAvatar(size: 24),
          ),
          Flexible(
            child: Text(
              turn.text,
              style: const TextStyle(
                fontSize: 18,
                height: 1.35,
                fontWeight: FontWeight.w600,
                color: Colors.white,
              ),
            ),
          ),
        ],
      ),
    );
  }

  /// Ảnh đại diện nhảy lên khi mở; vòng sáng nhịp theo lúc nghe, vòng xanh
  /// lúc đang nói.
  Widget _orb(HeatWatchColors hw, bool listening) {
    final speaking = _phase == _Phase.speaking;
    final jump = CurvedAnimation(parent: _jump, curve: Curves.elasticOut);
    return SlideTransition(
      position: Tween(
        begin: const Offset(0, 1.2),
        end: Offset.zero,
      ).animate(CurvedAnimation(parent: _jump, curve: Curves.easeOutBack)),
      child: ScaleTransition(
        scale: Tween(begin: .4, end: 1.0).animate(jump),
        child: AnimatedBuilder(
          animation: _pulse,
          builder: (context, child) => Container(
            key: const ValueKey('assistant-orb'),
            padding: EdgeInsets.all(6 + (listening ? 10 * _pulse.value : 0)),
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: (listening ? Colors.redAccent : hw.turquoise).withValues(
                alpha: listening
                    ? .2 + .2 * _pulse.value
                    : speaking
                    ? .35
                    : .12,
              ),
            ),
            child: child,
          ),
          child: const AssistantAvatar(size: 92),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    final listening = _phase == _Phase.listening;
    final thinking = _phase == _Phase.thinking;
    final status = thinking
        ? s.voiceThinking
        : listening
        ? s.voiceListening
        : _phase == _Phase.speaking
        ? s.voiceSpeaking
        : s.voiceTapToTalk;
    final note = _words.isNotEmpty
        ? '“$_words”'
        : (_message ??
              (listening
                  ? s.voiceListeningHint
                  : (_chat.turns.isEmpty ? s.voiceHint : '')));
    final noteIsError = _words.isEmpty && _message != null && !_micUnavailable;
    return Material(
      type: MaterialType.transparency,
      child: Stack(
        children: [
          // Chạm vào chỗ trống: tắt trợ lý.
          Positioned.fill(
            child: GestureDetector(
              key: const ValueKey('assistant-backdrop'),
              behavior: HitTestBehavior.opaque,
              onTap: _close,
            ),
          ),
          SafeArea(
            child: Padding(
              padding: EdgeInsets.fromLTRB(
                20,
                12,
                20,
                16 + MediaQuery.viewInsetsOf(context).bottom,
              ),
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 560),
                  child: Column(
                    children: [
                      Row(
                        key: const ValueKey('assistant-header'),
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  s.assistantName,
                                  style: const TextStyle(
                                    fontSize: 15,
                                    fontWeight: FontWeight.w700,
                                    color: Colors.white,
                                  ),
                                ),
                                Text(
                                  s.assistantRole,
                                  style: const TextStyle(
                                    fontSize: 12,
                                    color: Colors.white60,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                      // Phụ đề: vài câu gần nhất, câu mới nhất ở dưới.
                      Expanded(
                        child: ListenableBuilder(
                          listenable: _chat,
                          builder: (context, _) {
                            final turns = _chat.turns;
                            final recent = turns.length > shownTurns
                                ? turns.sublist(turns.length - shownTurns)
                                : turns;
                            return Align(
                              alignment: Alignment.bottomCenter,
                              child: ListView(
                                key: const ValueKey('voice-chat'),
                                controller: _scroll,
                                shrinkWrap: true,
                                reverse: true,
                                children: [
                                  for (final turn in recent.reversed)
                                    _caption(turn),
                                ],
                              ),
                            );
                          },
                        ),
                      ),
                      const SizedBox(height: 12),
                      _orb(hw, listening),
                      const SizedBox(height: 12),
                      Text(
                        status,
                        key: const ValueKey('voice-status'),
                        textAlign: TextAlign.center,
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w600,
                          color: Colors.white,
                        ),
                      ),
                      const SizedBox(height: 6),
                      ConstrainedBox(
                        constraints: const BoxConstraints(minHeight: 36),
                        child: Text(
                          note,
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: _words.isNotEmpty ? 20 : 13,
                            fontWeight: _words.isNotEmpty
                                ? FontWeight.w600
                                : FontWeight.w400,
                            color: _words.isNotEmpty
                                ? Colors.white
                                : noteIsError
                                ? const Color(0xFFFF9A9A)
                                : Colors.white70,
                          ),
                        ),
                      ),
                      if (_typing) ...[
                        const SizedBox(height: 8),
                        Row(
                          children: [
                            Expanded(
                              child: TextField(
                                key: const ValueKey('voice-typed'),
                                controller: _typed,
                                focusNode: _typedFocus,
                                enabled: !thinking,
                                maxLength: maxInputChars,
                                textInputAction: TextInputAction.send,
                                onTap: () {
                                  // Đang gõ: dừng nghe, dừng đọc.
                                  if (_phase == _Phase.speaking ||
                                      _phase == _Phase.listening) {
                                    _showKeyboard();
                                  }
                                },
                                onSubmitted: _ask,
                                style: const TextStyle(color: Colors.white),
                                decoration: InputDecoration(
                                  counterText: '',
                                  hintText: s.voiceTypeHint,
                                  hintStyle: const TextStyle(
                                    color: Colors.white54,
                                  ),
                                  isDense: true,
                                  filled: true,
                                  fillColor: Colors.white.withValues(
                                    alpha: .12,
                                  ),
                                  border: OutlineInputBorder(
                                    borderRadius: BorderRadius.circular(24),
                                    borderSide: BorderSide.none,
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(width: 8),
                            IconButton.filledTonal(
                              tooltip: s.voiceSend,
                              onPressed: thinking
                                  ? null
                                  : () => _ask(_typed.text),
                              icon: const Icon(Icons.send_rounded),
                            ),
                          ],
                        ),
                      ],
                      const SizedBox(height: 14),
                      // Hàng nút dưới cùng: X bên trái, nút hỏi bên phải.
                      // Bấm hụt giữa các nút không tắt trợ lý.
                      GestureDetector(
                        key: const ValueKey('assistant-controls'),
                        behavior: HitTestBehavior.opaque,
                        onTap: () {},
                        child: Row(
                          children: [
                            _RoundButton(
                              key: const ValueKey('assistant-close'),
                              tooltip: s.assistantClose,
                              icon: Icons.close_rounded,
                              onPressed: _close,
                            ),
                            const SizedBox(width: 12),
                            // Nút hỏi dồn sang phải; màn hình hẹp thì co chữ lại.
                            Expanded(
                              child: Row(
                                mainAxisAlignment: MainAxisAlignment.end,
                                children: [
                                  if (!_typing) ...[
                                    _RoundButton(
                                      key: const ValueKey('voice-keyboard'),
                                      tooltip: s.voiceKeyboard,
                                      icon: Icons.keyboard_alt_outlined,
                                      onPressed: _showKeyboard,
                                      size: 48,
                                    ),
                                    const SizedBox(width: 10),
                                  ],
                                  Flexible(
                                    child: _AskPill(
                                      label: thinking
                                          ? s.voiceThinkingShort
                                          : listening
                                          ? s.voiceDone
                                          : s.assistantAsk,
                                      listening: listening,
                                      busy: thinking,
                                      onPressed: thinking ? null : _toggleMic,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Nút tròn tối mờ (nút X, nút bàn phím).
class _RoundButton extends StatelessWidget {
  const _RoundButton({
    super.key,
    required this.tooltip,
    required this.icon,
    required this.onPressed,
    this.size = 60,
  });
  final String tooltip;
  final IconData icon;
  final VoidCallback onPressed;
  final double size;

  @override
  Widget build(BuildContext context) => Tooltip(
    message: tooltip,
    child: SizedBox.square(
      dimension: size,
      child: Material(
        color: Colors.white.withValues(alpha: .14),
        shape: const CircleBorder(),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onPressed,
          child: Icon(icon, color: Colors.white, size: size * .45),
        ),
      ),
    ),
  );
}

/// Nút viên thuốc "Hỏi HeatWatch": bấm để nói; đang nghe thì thành "Xong".
class _AskPill extends StatelessWidget {
  const _AskPill({
    required this.label,
    required this.listening,
    required this.busy,
    required this.onPressed,
  });
  final String label;
  final bool listening;
  final bool busy;
  final VoidCallback? onPressed;

  static const pillWidth = 200.0;

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    return FilledButton(
      key: const ValueKey('voice-mic'),
      onPressed: onPressed,
      style: FilledButton.styleFrom(
        // Rộng cố định: chữ đổi "Hỏi HeatWatch" ↔ "Xong" thì nút bàn phím
        // không bị xô sang chỗ khác (bấm hụt sẽ tắt trợ lý).
        minimumSize: const Size(pillWidth, 60),
        padding: const EdgeInsets.fromLTRB(10, 8, 20, 8),
        shape: const StadiumBorder(),
        backgroundColor: listening
            ? Colors.redAccent
            : Colors.white.withValues(alpha: .16),
        disabledBackgroundColor: Colors.white.withValues(alpha: .1),
        foregroundColor: Colors.white,
        disabledForegroundColor: Colors.white70,
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (busy)
            const SizedBox.square(
              dimension: 34,
              child: Padding(
                padding: EdgeInsets.all(7),
                child: CircularProgressIndicator(
                  strokeWidth: 2.5,
                  color: Colors.white,
                ),
              ),
            )
          else
            CircleAvatar(
              radius: 17,
              backgroundColor: listening ? Colors.white : hw.turquoise,
              child: Icon(
                listening ? Icons.stop_rounded : Icons.mic,
                size: 20,
                color: listening ? Colors.redAccent : Colors.white,
              ),
            ),
          const SizedBox(width: 10),
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
            ),
          ),
        ],
      ),
    );
  }
}
