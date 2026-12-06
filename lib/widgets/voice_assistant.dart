import 'dart:async';

import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../models/assistant.dart';
import '../services/voice_io.dart';
import '../theme/app_theme.dart';

/// Mở khung trợ lý: nghe ngay khi mở, hiện chữ đang nói, gửi câu nói cho
/// [ask] rồi đóng lại và trả về thao tác để màn hình chính tự làm.
Future<AssistantCommand?> showVoiceAssistant(
  BuildContext context, {
  required Future<AssistantCommand> Function(String text) ask,
  required VoiceIO voice,
}) => showModalBottomSheet<AssistantCommand>(
  context: context,
  isScrollControlled: true,
  useSafeArea: true,
  showDragHandle: true,
  builder: (_) => VoiceAssistantSheet(ask: ask, voice: voice),
);

enum _Phase { listening, thinking, idle }

class VoiceAssistantSheet extends StatefulWidget {
  const VoiceAssistantSheet({
    super.key,
    required this.ask,
    required this.voice,
  });
  final Future<AssistantCommand> Function(String text) ask;
  final VoiceIO voice;

  @override
  State<VoiceAssistantSheet> createState() => _VoiceAssistantSheetState();
}

class _VoiceAssistantSheetState extends State<VoiceAssistantSheet>
    with SingleTickerProviderStateMixin {
  final _typed = TextEditingController();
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
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) unawaited(_listen());
    });
  }

  @override
  void dispose() {
    unawaited(widget.voice.stopListening());
    _pulse.dispose();
    _typed.dispose();
    super.dispose();
  }

  Future<void> _listen() async {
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
    setState(() {
      _phase = _Phase.thinking;
      _words = clean;
      _message = null;
    });
    try {
      final command = await widget.ask(clean);
      if (mounted) Navigator.of(context).pop(command);
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _phase = _Phase.idle;
        _message = '$error';
      });
    }
  }

  Future<void> _toggleMic() async {
    if (_phase == _Phase.listening) {
      // Bấm lần nữa để nói xong ngay, không chờ khoảng lặng.
      await widget.voice.stopListening();
      return;
    }
    if (_phase == _Phase.idle) await _listen();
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
          Text(status, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 18),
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
          const SizedBox(height: 18),
          ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 48),
            child: Text(
              _words.isNotEmpty ? '“$_words”' : (_message ?? s.voiceHint),
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: _words.isNotEmpty ? 18 : 13,
                fontWeight: _words.isNotEmpty
                    ? FontWeight.w600
                    : FontWeight.w400,
                color: _words.isNotEmpty ? hw.ink : hw.muted,
              ),
            ),
          ),
          if (_message != null && _words.isNotEmpty) ...[
            const SizedBox(height: 8),
            Text(
              _message!,
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 13, color: scheme.error),
            ),
          ],
          const SizedBox(height: 14),
          Row(
            children: [
              Expanded(
                child: TextField(
                  key: const ValueKey('voice-typed'),
                  controller: _typed,
                  enabled: !thinking,
                  textInputAction: TextInputAction.send,
                  onTap: () {
                    // Chuyển sang gõ: dừng nghe và bỏ phần đã nghe dở.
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
