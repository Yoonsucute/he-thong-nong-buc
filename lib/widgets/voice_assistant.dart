import 'dart:async';

import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../models/assistant.dart';
import '../services/voice_io.dart';
import '../theme/app_theme.dart';
import 'assistant_avatar.dart';

/// Mở khung trò chuyện với trợ lý. Có [greeting] thì trợ lý chào trước (hiện
/// chữ trong khung và đọc to), [reminder] thì đọc lại câu hỏi đang dở (không
/// thêm vào khung); đọc xong thì tự nghe. Không có cả hai thì nghe ngay.
/// Người dùng trả lời bằng giọng nói hoặc gõ chữ; câu nói gửi cho [ask].
///
/// Câu trả lời chỉ để trò chuyện thì giữ khung mở, đọc lên, và nếu trợ lý vừa
/// hỏi lại ("Bạn muốn đi đến đâu?") thì tự nghe tiếp. Lệnh cần app làm (tìm
/// đường, mở tab, dẫn đường…) thì đóng khung và trả về để màn hình chính làm.
///
/// Người dùng không muốn trò chuyện nữa thì bấm nút đóng (X), vuốt xuống hoặc
/// chạm ra ngoài: trợ lý ngừng nói, ngừng nghe, trả về null.
Future<AssistantCommand?> showVoiceAssistant(
  BuildContext context, {
  required Future<AssistantCommand> Function(String text) ask,
  required VoiceIO voice,
  AssistantConversation? conversation,
  String? greeting,
  String? reminder,
}) async {
  final command = await showModalBottomSheet<AssistantCommand>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    showDragHandle: true,
    builder: (_) => VoiceAssistantSheet(
      ask: ask,
      voice: voice,
      conversation: conversation,
      greeting: greeting,
      reminder: reminder,
    ),
  );
  // Đóng mà không có lệnh: im lặng luôn, không đọc nốt câu đang dở.
  if (command == null) await voice.stopSpeaking();
  return command;
}

enum _Phase { listening, thinking, speaking, idle }

class VoiceAssistantSheet extends StatefulWidget {
  const VoiceAssistantSheet({
    super.key,
    required this.ask,
    required this.voice,
    this.conversation,
    this.greeting,
    this.reminder,
  });
  final Future<AssistantCommand> Function(String text) ask;
  final VoiceIO voice;

  /// Câu chào khi mở: thêm vào khung và đọc to, rồi nghe.
  final String? greeting;

  /// Câu hỏi đang chờ trả lời: chỉ đọc lại (đã có trong khung), rồi nghe.
  final String? reminder;

  /// Hội thoại dùng chung với màn hình chính; null thì khung tự tạo.
  final AssistantConversation? conversation;

  @override
  State<VoiceAssistantSheet> createState() => _VoiceAssistantSheetState();
}

class _VoiceAssistantSheetState extends State<VoiceAssistantSheet>
    with SingleTickerProviderStateMixin {
  final _typed = TextEditingController();
  final _scroll = ScrollController();
  late final AssistantConversation _chat =
      widget.conversation ?? AssistantConversation();
  late final AnimationController _pulse = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 900),
  );
  _Phase _phase = _Phase.idle;
  String _words = '';
  String? _message;
  bool _micUnavailable = false;

  @override
  void initState() {
    super.initState();
    _chat.addListener(_scrollToEnd);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      // Mở lại giữa cuộc trò chuyện: hiện ngay câu mới nhất.
      _scrollToEnd();
      final greeting = widget.greeting?.trim() ?? '';
      final reminder = widget.reminder?.trim() ?? '';
      if (greeting.isNotEmpty) {
        _chat.addAssistant(greeting, awaiting: _chat.awaiting);
        unawaited(_speakThenListen(greeting));
      } else if (reminder.isNotEmpty) {
        unawaited(_speakThenListen(reminder));
      } else {
        unawaited(_listen());
      }
    });
  }

  /// Trợ lý nói trước (chữ đã hiện trong khung), nói xong thì nghe. Người
  /// dùng bấm mic hoặc bấm ô gõ chữ giữa chừng thì ngắt lời ngay.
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
    _chat.removeListener(_scrollToEnd);
    if (widget.conversation == null) _chat.dispose();
    unawaited(widget.voice.stopListening());
    _pulse.dispose();
    _typed.dispose();
    _scroll.dispose();
    super.dispose();
  }

  /// Danh sách xếp ngược (câu mới nhất ở đáy, vị trí 0): luôn thấy câu mới
  /// nhất, kể cả khi chiều cao các câu cũ chưa đo xong.
  void _scrollToEnd() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients && _scroll.offset != 0) _scroll.jumpTo(0);
    });
  }

  /// Khung còn mở. Người dùng đóng (nút X, vuốt xuống, chạm ra ngoài) thì
  /// không nghe, không nói thêm nữa dù câu đang đọc vừa kết thúc.
  bool get _open => mounted && (ModalRoute.of(context)?.isActive ?? true);

  Future<void> _listen() async {
    if (_micUnavailable || !_open) return;
    final s = AppStrings.of(context);
    setState(() {
      _phase = _Phase.listening;
      _words = '';
      _message = null;
    });
    _pulse.repeat(reverse: true);
    final started = await widget.voice.listen(
      onWords: (words, done) {
        if (!mounted || _phase != _Phase.listening) return;
        setState(() => _words = words);
        if (!done) return;
        _pulse.stop();
        if (words.trim().isEmpty) {
          setState(() {
            _phase = _Phase.idle;
            _message = s.voiceNotHeard;
          });
        } else {
          unawaited(_ask(words));
        }
      },
      onError: (_) {
        if (!mounted) return;
        _pulse.stop();
        setState(() {
          _phase = _Phase.idle;
          _message = s.voiceNotHeard;
        });
      },
    );
    if (!mounted) return;
    if (!started) {
      _pulse.stop();
      setState(() {
        _phase = _Phase.idle;
        _micUnavailable = true;
        _message = s.voiceUnavailable;
      });
    }
  }

  Future<void> _ask(String text) async {
    final clean = text.trim();
    if (clean.isEmpty || _phase == _Phase.thinking) return;
    await widget.voice.stopListening();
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
      if (!mounted) return;
      setState(() {
        _phase = _Phase.idle;
        _message = '$error';
      });
      return;
    }
    // Người dùng đã đóng khung trong lúc chờ: bỏ câu trả lời, không làm lệnh.
    if (!mounted || !_open) return;
    _chat.addAssistant(command.reply, awaiting: command.awaiting);
    if (!command.isConversation) {
      Navigator.of(context).pop(command);
      return;
    }
    // Trò chuyện: đọc câu trả lời; nếu trợ lý vừa hỏi lại thì nghe tiếp.
    setState(() => _phase = _Phase.speaking);
    await widget.voice.speak(command.reply);
    if (!_open || _phase != _Phase.speaking) return;
    if (command.awaiting.isNotEmpty && !_micUnavailable) {
      await _listen();
    } else {
      setState(() => _phase = _Phase.idle);
    }
  }

  Future<void> _toggleMic() async {
    if (_phase == _Phase.listening) {
      // Bấm lần nữa để nói xong ngay, không chờ khoảng lặng.
      await widget.voice.stopListening();
      return;
    }
    if (_phase == _Phase.speaking) {
      // Ngắt lời trợ lý để nói luôn.
      await widget.voice.stopSpeaking();
      if (!mounted) return;
    }
    if (_phase == _Phase.idle || _phase == _Phase.speaking) await _listen();
  }

  /// Nút đóng: không trò chuyện nữa. Ngừng nghe, ngừng nói rồi đóng khung.
  void _close() {
    _pulse.stop();
    _phase = _Phase.idle;
    unawaited(widget.voice.stopListening());
    unawaited(widget.voice.stopSpeaking());
    Navigator.of(context).pop();
  }

  Widget _bubble(ChatTurn turn, HeatWatchColors hw, ColorScheme scheme) {
    final mine = turn.fromUser;
    final bubble = Align(
      alignment: mine ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.symmetric(vertical: 3),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        constraints: const BoxConstraints(maxWidth: 300),
        decoration: BoxDecoration(
          color: mine ? scheme.primary : hw.subtleSurface,
          borderRadius: BorderRadius.circular(14),
          border: mine ? null : Border.all(color: hw.cardBorder),
        ),
        child: Text(
          turn.text,
          style: TextStyle(
            fontSize: 14,
            color: mine ? scheme.onPrimary : hw.ink,
          ),
        ),
      ),
    );
    if (mine) return bubble;
    // Câu của trợ lý: ảnh đại diện nhỏ bên trái.
    return Row(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        const Padding(
          padding: EdgeInsets.only(right: 6, bottom: 4),
          child: AssistantAvatar(size: 24),
        ),
        Flexible(child: bubble),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    final scheme = Theme.of(context).colorScheme;
    final listening = _phase == _Phase.listening;
    final thinking = _phase == _Phase.thinking;
    final status = thinking
        ? s.voiceThinking
        : listening
        ? s.voiceListening
        : _phase == _Phase.speaking
        ? s.voiceSpeaking
        : s.voiceTapToTalk;
    return Padding(
      padding: EdgeInsets.fromLTRB(
        22,
        0,
        22,
        22 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            key: const ValueKey('assistant-header'),
            children: [
              const AssistantAvatar(size: 40),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      s.assistantName,
                      style: Theme.of(context).textTheme.titleSmall?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    Text(
                      s.assistantRole,
                      style: TextStyle(fontSize: 12, color: hw.muted),
                    ),
                  ],
                ),
              ),
              IconButton(
                key: const ValueKey('assistant-close'),
                tooltip: s.assistantClose,
                icon: const Icon(Icons.close),
                onPressed: _close,
              ),
            ],
          ),
          const SizedBox(height: 10),
          // Flexible: màn hình thấp (hoặc đang mở bàn phím) thì phần tin nhắn
          // co lại, các nút vẫn nằm trọn trong khung.
          Flexible(
            child: ListenableBuilder(
              listenable: _chat,
              builder: (context, _) => _chat.turns.isEmpty
                  ? const SizedBox.shrink()
                  : ConstrainedBox(
                      constraints: const BoxConstraints(maxHeight: 220),
                      child: ListView(
                        key: const ValueKey('voice-chat'),
                        controller: _scroll,
                        shrinkWrap: true,
                        reverse: true,
                        children: [
                          for (final turn in _chat.turns.reversed)
                            _bubble(turn, hw, scheme),
                        ],
                      ),
                    ),
            ),
          ),
          const SizedBox(height: 10),
          Text(
            status,
            key: const ValueKey('voice-status'),
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 14),
          AnimatedBuilder(
            animation: _pulse,
            builder: (context, child) => Container(
              padding: EdgeInsets.all(10 + 10 * _pulse.value),
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: scheme.primary.withValues(
                  alpha: listening ? .18 + .12 * _pulse.value : .08,
                ),
              ),
              child: child,
            ),
            child: SizedBox(
              width: 76,
              height: 76,
              child: thinking
                  ? const Padding(
                      padding: EdgeInsets.all(18),
                      child: CircularProgressIndicator(strokeWidth: 3),
                    )
                  : FilledButton(
                      key: const ValueKey('voice-mic'),
                      style: FilledButton.styleFrom(
                        shape: const CircleBorder(),
                        padding: EdgeInsets.zero,
                        backgroundColor: listening
                            ? scheme.error
                            : scheme.primary,
                      ),
                      onPressed: _micUnavailable ? null : _toggleMic,
                      child: Icon(
                        listening ? Icons.stop_rounded : Icons.mic,
                        size: 34,
                      ),
                    ),
            ),
          ),
          const SizedBox(height: 14),
          ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 40),
            child: Text(
              _words.isNotEmpty
                  ? '“$_words”'
                  : (_message ?? (_chat.turns.isEmpty ? s.voiceHint : '')),
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: _words.isNotEmpty ? 18 : 13,
                fontWeight: _words.isNotEmpty
                    ? FontWeight.w600
                    : FontWeight.w400,
                color: _words.isNotEmpty
                    ? hw.ink
                    : (_message != null && !_micUnavailable
                          ? scheme.error
                          : hw.muted),
              ),
            ),
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: TextField(
                  key: const ValueKey('voice-typed'),
                  controller: _typed,
                  enabled: !thinking,
                  textInputAction: TextInputAction.send,
                  onTap: () {
                    // Chuyển sang gõ: dừng nghe, dừng đọc, bỏ phần đã nghe dở.
                    if (_phase == _Phase.speaking) {
                      unawaited(widget.voice.stopSpeaking());
                      setState(() => _phase = _Phase.idle);
                    }
                    if (!listening) return;
                    _pulse.stop();
                    setState(() {
                      _phase = _Phase.idle;
                      _words = '';
                    });
                    unawaited(widget.voice.stopListening());
                  },
                  onSubmitted: _ask,
                  decoration: InputDecoration(
                    hintText: s.voiceTypeHint,
                    isDense: true,
                    border: const OutlineInputBorder(),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filledTonal(
                tooltip: s.voiceSend,
                onPressed: thinking ? null : () => _ask(_typed.text),
                icon: const Icon(Icons.send_rounded),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
