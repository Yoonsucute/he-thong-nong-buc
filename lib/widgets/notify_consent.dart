import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/app_strings.dart';
import '../models/notify.dart';
import '../services/account_session.dart';
import '../services/api_service.dart';
import '../services/open_link.dart' as links;
import 'account_sheet.dart';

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

bool _telegramDialogOpen = false;

/// Mở popup "Liên kết Telegram để nhận cảnh báo nắng nóng"; trả về true khi đã liên kết.
Future<bool> connectNotifyChannel(
  BuildContext context, {
  required ApiService api,
  required String token,
  required NotifyChannel channel,
}) async {
  if (_telegramDialogOpen) return false;
  _telegramDialogOpen = true;
  try {
    final linked = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (_) => Dialog(
        insetPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: Padding(
            padding: const EdgeInsets.only(top: 20),
            child: NotifyLinkSheet(
              channel: channel,
              requestLink: ({bool resend = false}) =>
                  api.notifyLink(channel.id, token, resend: resend),
              verifyCode: (code) => api.notifyVerify(code, token),
              checkStatus: (linkToken) => api.notifyLinkStatus(linkToken, token),
              openUrl: links.openExternalUrl,
            ),
          ),
        ),
      ),
    );
    return linked ?? false;
  } finally {
    _telegramDialogOpen = false;
  }
}

/// Popup "Liên kết Telegram để nhận cảnh báo nắng nóng":
/// - Nút "Mở Telegram" (mở `t.me/<bot_username>?start=<link_token>`)
/// - Ô nhập mã 6 số
/// - Nút "Xác nhận"
/// - Nút "Gửi lại mã" (chờ 60s)
/// - Nút "Để sau"
class NotifyLinkSheet extends StatefulWidget {
  const NotifyLinkSheet({
    super.key,
    required this.channel,
    required this.requestLink,
    required this.verifyCode,
    required this.openUrl,
    this.checkStatus,
  });

  final NotifyChannel channel;
  final Future<NotifyLink> Function({bool resend}) requestLink;
  final Future<Map<String, dynamic>> Function(String code) verifyCode;
  final Future<bool> Function(String url) openUrl;
  final Future<NotifyLinkStatus> Function(String token)? checkStatus;

  @override
  State<NotifyLinkSheet> createState() => _NotifyLinkSheetState();
}

enum _LinkPhase { loading, waiting, linked, failed }

class _NotifyLinkSheetState extends State<NotifyLinkSheet> {
  _LinkPhase _phase = _LinkPhase.loading;
  NotifyLink? _link;
  String _error = '', _who = '';
  String? _verifyError;
  bool _verifying = false;
  int _resendCooldown = 0;
  Timer? _cooldownTimer;
  Timer? _pollTimer;
  final _codeController = TextEditingController();
  int _attempt = 0;

  @override
  void initState() {
    super.initState();
    unawaited(_request());
  }

  @override
  void dispose() {
    _cooldownTimer?.cancel();
    _pollTimer?.cancel();
    _codeController.dispose();
    super.dispose();
  }

  void _startPolling(String linkToken) {
    _pollTimer?.cancel();
    if (widget.checkStatus == null) return;
    _pollTimer = Timer.periodic(const Duration(seconds: 2), (timer) async {
      if (!mounted || _phase != _LinkPhase.waiting) {
        timer.cancel();
        return;
      }
      try {
        final st = await widget.checkStatus!(linkToken);
        if (!mounted) return;
        if (st.status == 'linked') {
          timer.cancel();
          setState(() {
            _phase = _LinkPhase.linked;
            _who = st.name;
          });
        }
      } catch (_) {}
    });
  }

  void _startCooldown([int seconds = 60]) {
    _cooldownTimer?.cancel();
    setState(() => _resendCooldown = seconds);
    _cooldownTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      if (_resendCooldown <= 1) {
        timer.cancel();
        setState(() => _resendCooldown = 0);
      } else {
        setState(() => _resendCooldown--);
      }
    });
  }

  Future<void> _request({bool resend = false}) async {
    final attempt = ++_attempt;
    setState(() {
      if (!resend) _phase = _LinkPhase.loading;
      _error = '';
      _verifyError = null;
    });
    try {
      final link = await widget.requestLink(resend: resend);
      if (!mounted || attempt != _attempt) return;
      setState(() {
        _link = link;
        _phase = _LinkPhase.waiting;
      });
      _startPolling(link.linkToken);
      if (resend) {
        _startCooldown(link.resendCooldown);
        if (link.codeResent && mounted) {
          ScaffoldMessenger.maybeOf(context)?.showSnackBar(
            const SnackBar(
              content: Text('Đã gửi lại mã xác nhận mới về Telegram.'),
            ),
          );
        }
      }
    } catch (error) {
      if (!mounted || attempt != _attempt) return;
      if (resend) {
        setState(() => _verifyError = '$error');
      } else {
        setState(() {
          _phase = _LinkPhase.failed;
          _error = '$error';
        });
      }
    }
  }

  Future<void> _open() async {
    final url = _link?.url;
    if (url == null) return;
    if (_resendCooldown == 0) {
      _startCooldown(_link?.resendCooldown ?? 60);
    }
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

  Future<void> _verify() async {
    final code = _codeController.text.trim();
    if (!RegExp(r'^\d{6}$').hasMatch(code)) {
      setState(() => _verifyError = 'Vui lòng nhập đủ 6 chữ số.');
      return;
    }
    setState(() {
      _verifying = true;
      _verifyError = null;
    });
    try {
      final res = await widget.verifyCode(code);
      if (!mounted) return;
      setState(() {
        _verifying = false;
        _phase = _LinkPhase.linked;
        _who = '${res['name'] ?? ''}';
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _verifying = false;
        _verifyError = '$error';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final theme = Theme.of(context);
    final link = _link;
    return Padding(
      padding: const EdgeInsets.fromLTRB(22, 0, 22, 20),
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
                  s.isVi
                      ? 'Liên kết Telegram để nhận cảnh báo nắng nóng'
                      : 'Link Telegram for heat alerts',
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
              Row(
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  TextButton(
                    key: const ValueKey('notify-later-btn'),
                    onPressed: () => Navigator.of(context).pop(false),
                    child: Text(s.notifyLater),
                  ),
                  const SizedBox(width: 8),
                  FilledButton(
                    onPressed: () => _request(),
                    child: Text(s.notifyNewCode),
                  ),
                ],
              ),
            ],
            _LinkPhase.linked => [
              Row(
                children: [
                  const Icon(Icons.check_circle_rounded, color: Colors.green),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      _who.isEmpty
                          ? 'Liên kết thành công!'
                          : 'Liên kết thành công với $_who!',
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
            _LinkPhase.waiting => [
              Text(
                'Bấm "Mở Telegram" rồi nhấn Bắt đầu (Start) 1 lần trong bot ${link?.bot ?? ''} — app sẽ tự động liên kết.',
              ),
              const SizedBox(height: 12),
              if (link?.url != null)
                FilledButton.icon(
                  key: const ValueKey('notify-open'),
                  onPressed: _open,
                  icon: const Icon(Icons.send_rounded, size: 18),
                  label: Text(s.isVi ? 'Mở Telegram' : 'Open Telegram'),
                ),
              const SizedBox(height: 14),
              TextField(
                key: const ValueKey('notify-otp-input'),
                controller: _codeController,
                keyboardType: TextInputType.number,
                maxLength: 6,
                textAlign: TextAlign.center,
                inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                style: const TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 6,
                ),
                decoration: InputDecoration(
                  labelText: s.isVi ? 'Mã xác nhận 6 số' : '6-digit code',
                  hintText: '000000',
                  counterText: '',
                  errorText: _verifyError,
                  border: const OutlineInputBorder(),
                ),
                onSubmitted: (_) => _verifying ? null : _verify(),
              ),
              const SizedBox(height: 12),
              FilledButton(
                key: const ValueKey('notify-verify-btn'),
                onPressed: _verifying ? null : _verify,
                child: _verifying
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : Text(s.isVi ? 'Xác nhận' : 'Confirm'),
              ),
              const SizedBox(height: 8),
              Wrap(
                alignment: WrapAlignment.spaceBetween,
                spacing: 8,
                runSpacing: 4,
                children: [
                  TextButton(
                    key: const ValueKey('notify-resend-btn'),
                    onPressed: _resendCooldown > 0
                        ? null
                        : () => _request(resend: true),
                    child: Text(
                      _resendCooldown > 0
                          ? 'Gửi lại mã (${_resendCooldown}s)'
                          : (s.isVi ? 'Gửi lại mã' : 'Resend code'),
                    ),
                  ),
                  TextButton(
                    key: const ValueKey('notify-later-btn'),
                    onPressed: () => Navigator.of(context).pop(false),
                    child: Text(s.notifyLater),
                  ),
                ],
              ),
            ],
          },
        ],
      ),
    );
  }
}

/// Thẻ trong tab Cài đặt: trạng thái từng kênh, kết nối / tắt, gửi tin thử.
/// Liên kết gắn với tài khoản: chưa đăng nhập thì bấm Kết nối sẽ mở màn
/// đăng ký/đăng nhập trước, xong mới tới bước kết nối.
class NotifyChannelsCard extends StatefulWidget {
  const NotifyChannelsCard({
    super.key,
    required this.api,
    required this.session,
  });

  final ApiService api;
  final AccountSession session;

  @override
  State<NotifyChannelsCard> createState() => _NotifyChannelsCardState();
}

class _NotifyChannelsCardState extends State<NotifyChannelsCard> {
  List<NotifyChannel>? _channels;
  String? _error;
  bool _busy = false;
  bool? _signedIn;

  @override
  void initState() {
    super.initState();
    widget.session.addListener(_sessionChanged);
    unawaited(_load());
  }

  @override
  void dispose() {
    widget.session.removeListener(_sessionChanged);
    super.dispose();
  }

  void _sessionChanged() {
    if (_signedIn != widget.session.signedIn) unawaited(_load());
  }

  Future<void> _load() async {
    final token = widget.session.token;
    _signedIn = token != null;
    try {
      // Chưa đăng nhập: chỉ biết máy chủ có bot nào (API công khai).
      final channels = token == null
          ? await widget.api.accountConfig()
          : await widget.api.notifyChannels(token);
      if (!mounted) return;
      setState(() {
        _channels = channels;
        _error = null;
      });
    } catch (error) {
      if (await widget.session.handleError(error)) return;
      if (!mounted) return;
      setState(() => _error = '$error');
    }
  }

  Future<void> _run(
    Future<void> Function(String token) action, {
    String? done,
  }) async {
    if (_busy) return;
    final token = await ensureSignedIn(
      context,
      api: widget.api,
      session: widget.session,
    );
    if (token == null || !mounted) return;
    setState(() => _busy = true);
    try {
      await action(token);
      if (done != null && mounted) {
        ScaffoldMessenger.maybeOf(
          context,
        )?.showSnackBar(SnackBar(content: Text(done)));
      }
    } catch (error) {
      if (!await widget.session.handleError(error) && mounted) {
        ScaffoldMessenger.maybeOf(
          context,
        )?.showSnackBar(SnackBar(content: Text('$error')));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
    await _load();
  }

  Future<void> _connect(NotifyChannel channel) => _run((token) async {
    // Vừa đăng nhập: tài khoản có thể đã kết nối kênh này từ máy khác.
    final current = await widget.api.notifyChannels(token);
    if (current.any((c) => c.id == channel.id && c.linked)) return;
    if (!mounted) return;
    await connectNotifyChannel(
      context,
      api: widget.api,
      token: token,
      channel: channel,
    );
  });

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final channels = _channels;
    final signedIn = widget.session.signedIn;
    final anyAvailable = channels?.any((c) => c.available) ?? false;
    final anyLinked = channels?.any((c) => c.linked) ?? false;
    return Column(
      key: const ValueKey('notify-card'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(s.notifyCardTitle, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 6),
        if (!signedIn)
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: Text(
              s.accountNeedLogin,
              key: const ValueKey('notify-need-login'),
            ),
          ),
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
          for (final channel in channels.where((c) => c.id == 'telegram'))
            ListTile(
              key: ValueKey('notify-row-${channel.id}'),
              contentPadding: EdgeInsets.zero,
              onTap: channel.linked && channel.botUrl.isNotEmpty
                  ? () => links.openExternalUrl(channel.botUrl)
                  : null,
              leading: Icon(notifyIcon(channel.id)),
              title: Row(
                children: [
                  Flexible(child: Text(channel.name)),
                  if (channel.linked) ...[
                    const SizedBox(width: 6),
                    Icon(
                      Icons.check_circle_rounded,
                      key: ValueKey('notify-linked-${channel.id}'),
                      size: 18,
                      color: Colors.green,
                      semanticLabel: s.isVi ? 'Đã liên kết' : 'Linked',
                    ),
                  ],
                ],
              ),
              subtitle: Text(
                !channel.available
                    ? s.notifyNotOnServer
                    : channel.linked
                    ? (channel.linkedName.isEmpty
                        ? (s.isVi ? 'Đã liên kết Telegram' : 'Telegram linked')
                        : (s.isVi
                            ? 'Đã liên kết Telegram · ${channel.linkedName}'
                            : 'Telegram linked · ${channel.linkedName}'))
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
                              (token) =>
                                  widget.api.notifyUnlink(channel.id, token),
                            ),
                      child: Text(s.isVi ? 'Hủy liên kết' : s.notifyDisconnect),
                    )
                  : FilledButton.tonal(
                      key: ValueKey('notify-on-${channel.id}'),
                      onPressed: _busy ? null : () => _connect(channel),
                      child: Text(s.isVi ? 'Liên kết Telegram' : s.notifyConnect),
                    ),
            ),
          if (anyLinked)
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                if (channels
                        .where((c) => c.id == 'telegram' && c.linked)
                        .firstOrNull
                        ?.botUrl
                        .isNotEmpty ??
                    false)
                  FilledButton.tonalIcon(
                    key: const ValueKey('notify-open-chat'),
                    onPressed: _busy
                        ? null
                        : () => links.openExternalUrl(
                            channels
                                .firstWhere((c) => c.id == 'telegram')
                                .botUrl,
                          ),
                    icon: const Icon(Icons.open_in_new_rounded, size: 18),
                    label: Text(s.isVi ? 'Mở đoạn chat' : 'Open chat'),
                  ),
                OutlinedButton.icon(
                  key: const ValueKey('notify-test'),
                  onPressed: _busy
                      ? null
                      : () => _run(
                          (token) => widget.api.notifyTest(token),
                          done: s.notifyTestSent,
                        ),
                  icon: const Icon(Icons.outgoing_mail, size: 18),
                  label: Text(s.notifySendTest),
                ),
              ],
            ),
        ],
      ],
    );
  }
}
