import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/app_strings.dart';
import '../models/notify.dart';
import '../services/api_service.dart';
import '../services/open_link.dart' as links;

IconData notifyIcon(String channel) => switch (channel) {
  'telegram' => Icons.send_rounded,
  'zalo' => Icons.chat_bubble_rounded,
  _ => Icons.notifications_active_rounded,
};

/// Hộp hỏi lúc mở app, giống hộp xin quyền vị trí: chọn kênh hoặc "Để sau".
/// Trả về mã kênh đã chọn, hoặc null.
Future<String?> showNotifyConsent(
  BuildContext context,
  List<NotifyChannel> channels,
) {
  final s = AppStrings.of(context);
  return showDialog<String>(
    context: context,
    barrierDismissible: false,
    builder: (context) => AlertDialog(
      key: const ValueKey('notify-consent'),
      icon: const Icon(Icons.notifications_active_rounded, size: 34),
      title: Text(s.notifyAskTitle, textAlign: TextAlign.center),
      content: Text(s.notifyAskBody),
      actionsOverflowDirection: VerticalDirection.down,
      actionsOverflowButtonSpacing: 6,
      actions: [
        for (final channel in channels)
          FilledButton.icon(
            key: ValueKey('notify-choose-${channel.id}'),
            onPressed: () => Navigator.of(context).pop(channel.id),
            icon: Icon(notifyIcon(channel.id), size: 18),
            label: Text(s.notifyVia(channel.name)),
          ),
        TextButton(
          key: const ValueKey('notify-later'),
          onPressed: () => Navigator.of(context).pop(),
          child: Text(s.notifyLater),
        ),
      ],
    ),
  );
}

/// Mở khung kết nối [channel] với máy chủ thật; trả về true khi đã kết nối.
Future<bool> connectNotifyChannel(
  BuildContext context, {
  required ApiService api,
  required String client,
  required NotifyChannel channel,
}) async {
  final linked = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    showDragHandle: true,
    builder: (_) => NotifyLinkSheet(
      channel: channel,
      requestLink: () => api.notifyLink(channel.id, client),
      checkStatus: api.notifyLinkStatus,
      openUrl: links.openExternalUrl,
    ),
  );
  return linked ?? false;
}

/// Khung hướng dẫn: mở bot, gửi mã 6 số; tự hỏi máy chủ tới khi kết nối xong.
class NotifyLinkSheet extends StatefulWidget {
  const NotifyLinkSheet({
    super.key,
    required this.channel,
    required this.requestLink,
    required this.checkStatus,
    required this.openUrl,
    this.pollEvery = const Duration(seconds: 2),
  });

  final NotifyChannel channel;
  final Future<NotifyLink> Function() requestLink;
  final Future<NotifyLinkStatus> Function(String code) checkStatus;
  final Future<bool> Function(String url) openUrl;
  final Duration pollEvery;

  @override
  State<NotifyLinkSheet> createState() => _NotifyLinkSheetState();
}

enum _LinkPhase { loading, waiting, linked, expired, failed }

class _NotifyLinkSheetState extends State<NotifyLinkSheet> {
  _LinkPhase _phase = _LinkPhase.loading;
  NotifyLink? _link;
  String _error = '', _who = '';
  Timer? _poll;

  /// Số lần đã hỏi máy chủ; đủ thời gian sống của mã thì coi như hết hạn.
  int _ticks = 0;
  bool _checking = false;
  int _attempt = 0;

  @override
  void initState() {
    super.initState();
    unawaited(_request());
  }

  @override
  void dispose() {
    _poll?.cancel();
    super.dispose();
  }

  Future<void> _request() async {
    _poll?.cancel();
    final attempt = ++_attempt;
    setState(() {
      _phase = _LinkPhase.loading;
      _error = '';
    });
    try {
      final link = await widget.requestLink();
      if (!mounted || attempt != _attempt) return;
      setState(() {
        _link = link;
        _phase = _LinkPhase.waiting;
        _ticks = 0;
      });
      _poll = Timer.periodic(widget.pollEvery, (_) => _check());
    } catch (error) {
      if (!mounted || attempt != _attempt) return;
      setState(() {
        _phase = _LinkPhase.failed;
        _error = '$error';
      });
    }
  }

  Future<void> _check() async {
    final link = _link;
    if (link == null || _checking || _phase != _LinkPhase.waiting) return;
    _ticks++;
    if (widget.pollEvery * _ticks >= link.expiresIn) {
      _poll?.cancel();
      setState(() => _phase = _LinkPhase.expired);
      return;
    }
    _checking = true;
    try {
      final status = await widget.checkStatus(link.code);
      if (!mounted || _link != link || _phase != _LinkPhase.waiting) return;
      if (status.linked) {
        _poll?.cancel();
        setState(() {
          _phase = _LinkPhase.linked;
          _who = status.name;
        });
      } else if (!status.pending) {
        _poll?.cancel();
        setState(() => _phase = _LinkPhase.expired);
      }
    } catch (_) {
      // Mất mạng một lúc: hỏi lại ở lần sau.
    } finally {
      _checking = false;
    }
  }

  Future<void> _open() async {
    final url = _link?.url;
    if (url == null) return;
    final ok = await widget.openUrl(url);
    if (!ok && mounted) {
      ScaffoldMessenger.maybeOf(context)?.showSnackBar(
        SnackBar(
          content: Text(
            AppStrings.of(context).notifyCannotOpen(widget.channel.name),
          ),
        ),
      );
    }
  }

  Future<void> _copy() async {
    final code = _link?.code;
    if (code == null) return;
    await Clipboard.setData(ClipboardData(text: code));
    if (!mounted) return;
    ScaffoldMessenger.maybeOf(context)?.showSnackBar(
      SnackBar(content: Text(AppStrings.of(context).notifyCopied)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final theme = Theme.of(context);
    final link = _link;
    final name = widget.channel.name;
    return Padding(
      padding: const EdgeInsets.fromLTRB(22, 0, 22, 24),
      child: Column(
        key: const ValueKey('notify-link-sheet'),
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Icon(
                notifyIcon(widget.channel.id),
                color: theme.colorScheme.primary,
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  s.notifyLinkTitle(name),
                  style: theme.textTheme.titleMedium,
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          ...switch (_phase) {
            _LinkPhase.loading => [
              const Center(child: CircularProgressIndicator()),
            ],
            _LinkPhase.failed => [
              Text(
                _error,
                key: const ValueKey('notify-error'),
                style: TextStyle(color: theme.colorScheme.error),
              ),
              const SizedBox(height: 12),
              FilledButton(onPressed: _request, child: Text(s.notifyNewCode)),
            ],
            _LinkPhase.linked => [
              Row(
                children: [
                  const Icon(Icons.check_circle_rounded, color: Colors.green),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      s.notifyLinked(name, _who),
                      key: const ValueKey('notify-linked'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              FilledButton(
                key: const ValueKey('notify-done'),
                onPressed: () => Navigator.of(context).pop(true),
                child: Text(s.notifyDone),
              ),
            ],
            _LinkPhase.waiting || _LinkPhase.expired => [
              Text(s.notifyStepOpen(name, link?.bot ?? '', link?.url != null)),
              const SizedBox(height: 14),
              Text(
                s.notifyStepCode,
                style: theme.textTheme.labelMedium,
                textAlign: TextAlign.center,
              ),
              SelectableText(
                link?.code ?? '',
                key: const ValueKey('notify-code'),
                textAlign: TextAlign.center,
                style: theme.textTheme.displaySmall?.copyWith(
                  fontWeight: FontWeight.w800,
                  letterSpacing: 6,
                  color: _phase == _LinkPhase.expired
                      ? theme.disabledColor
                      : null,
                ),
              ),
              const SizedBox(height: 12),
              if (_phase == _LinkPhase.expired) ...[
                Text(
                  s.notifyExpired,
                  key: const ValueKey('notify-expired'),
                  textAlign: TextAlign.center,
                  style: TextStyle(color: theme.colorScheme.error),
                ),
                const SizedBox(height: 10),
                FilledButton(
                  key: const ValueKey('notify-new-code'),
                  onPressed: _request,
                  child: Text(s.notifyNewCode),
                ),
              ] else ...[
                Wrap(
                  alignment: WrapAlignment.center,
                  spacing: 10,
                  runSpacing: 8,
                  children: [
                    if (link?.url != null)
                      FilledButton.icon(
                        key: const ValueKey('notify-open'),
                        onPressed: _open,
                        icon: const Icon(Icons.open_in_new_rounded, size: 18),
                        label: Text(s.notifyOpen(name)),
                      ),
                    OutlinedButton.icon(
                      key: const ValueKey('notify-copy'),
                      onPressed: _copy,
                      icon: const Icon(Icons.copy_rounded, size: 18),
                      label: Text(s.notifyCopy),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    const SizedBox(
                      width: 14,
                      height: 14,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    ),
                    const SizedBox(width: 8),
                    Flexible(child: Text(s.notifyWaiting)),
                  ],
                ),
              ],
            ],
          },
        ],
      ),
    );
  }
}

/// Thẻ trong tab Cài đặt: trạng thái từng kênh, kết nối / tắt, gửi tin thử.
class NotifyChannelsCard extends StatefulWidget {
  const NotifyChannelsCard({
    super.key,
    required this.api,
    required this.clientId,
  });

  final ApiService api;
  final Future<String> Function() clientId;

  @override
  State<NotifyChannelsCard> createState() => _NotifyChannelsCardState();
}

class _NotifyChannelsCardState extends State<NotifyChannelsCard> {
  List<NotifyChannel>? _channels;
  String? _error;
  String _client = '';
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    unawaited(_load());
  }

  Future<void> _load() async {
    try {
      _client = await widget.clientId();
      final channels = await widget.api.notifyChannels(_client);
      if (!mounted) return;
      setState(() {
        _channels = channels;
        _error = null;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = '$error');
    }
  }

  Future<void> _run(Future<void> Function() action, {String? done}) async {
    if (_busy) return;
    setState(() => _busy = true);
    try {
      await action();
      if (done != null && mounted) {
        ScaffoldMessenger.maybeOf(
          context,
        )?.showSnackBar(SnackBar(content: Text(done)));
      }
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.maybeOf(
          context,
        )?.showSnackBar(SnackBar(content: Text('$error')));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
    await _load();
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final channels = _channels;
    final anyAvailable = channels?.any((c) => c.available) ?? false;
    final anyLinked = channels?.any((c) => c.linked) ?? false;
    return Column(
      key: const ValueKey('notify-card'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(s.notifyCardTitle, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 6),
        if (channels == null && _error == null)
          // Chữ tĩnh thay vòng xoay: thẻ nằm cuối trang, không cần động.
          Text(s.notifyLoading)
        else if (channels == null)
          Text(
            _error!,
            style: TextStyle(color: Theme.of(context).colorScheme.error),
          )
        else ...[
          if (!anyAvailable) Text(s.notifyNoChannels),
          for (final channel in channels)
            ListTile(
              key: ValueKey('notify-row-${channel.id}'),
              contentPadding: EdgeInsets.zero,
              leading: Icon(notifyIcon(channel.id)),
              title: Text(channel.name),
              subtitle: Text(
                !channel.available
                    ? s.notifyNotOnServer
                    : channel.linked
                    ? s.notifyLinkedAs(channel.linkedName)
                    : s.notifyNotLinked,
              ),
              trailing: !channel.available
                  ? null
                  : channel.linked
                  ? TextButton(
                      key: ValueKey('notify-off-${channel.id}'),
                      onPressed: _busy
                          ? null
                          : () => _run(
                              () =>
                                  widget.api.notifyUnlink(channel.id, _client),
                            ),
                      child: Text(s.notifyDisconnect),
                    )
                  : FilledButton.tonal(
                      key: ValueKey('notify-on-${channel.id}'),
                      onPressed: _busy
                          ? null
                          : () => _run(() async {
                              await connectNotifyChannel(
                                context,
                                api: widget.api,
                                client: _client,
                                channel: channel,
                              );
                            }),
                      child: Text(s.notifyConnect),
                    ),
            ),
          if (anyLinked)
            Align(
              alignment: Alignment.centerLeft,
              child: OutlinedButton.icon(
                key: const ValueKey('notify-test'),
                onPressed: _busy
                    ? null
                    : () => _run(
                        () => widget.api.notifyTest(_client),
                        done: s.notifyTestSent,
                      ),
                icon: const Icon(Icons.outgoing_mail, size: 18),
                label: Text(s.notifySendTest),
              ),
            ),
        ],
      ],
    );
  }
}
