import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../l10n/app_strings.dart';
import '../services/account_session.dart';
import '../services/api_service.dart';

/// Mở trang nhập mã xác minh email. Đúng mã thì tự quay lại trang trước và báo
/// đã xác minh.
Future<void> showEmailVerifyPage(
  BuildContext context, {
  required ApiService api,
  required AccountSession session,
}) async {
  final vi = AppStrings.of(context).isVi;
  final messenger = ScaffoldMessenger.maybeOf(context);
  final done = await Navigator.of(context).push<bool>(
    MaterialPageRoute(
      builder: (_) => EmailVerifyPage(api: api, session: session),
    ),
  );
  if (done == true) {
    messenger?.showSnackBar(
      SnackBar(content: Text(vi ? 'Email đã xác minh.' : 'Email verified.')),
    );
  }
}

/// Gửi mã 6 số về email đã đăng ký ngay khi mở; gửi lại được sau 30 giây.
class EmailVerifyPage extends StatefulWidget {
  const EmailVerifyPage({super.key, required this.api, required this.session});

  final ApiService api;
  final AccountSession session;

  @override
  State<EmailVerifyPage> createState() => _EmailVerifyPageState();
}

class _EmailVerifyPageState extends State<EmailVerifyPage> {
  final _code = TextEditingController();
  Timer? _timer;
  int _wait = 0;
  bool _sending = false, _checking = false, _sent = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _send());
  }

  @override
  void dispose() {
    _timer?.cancel();
    _code.dispose();
    super.dispose();
  }

  void _countDown(int seconds) {
    _timer?.cancel();
    _wait = seconds;
    if (seconds <= 0) return;
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      setState(() => _wait--);
      if (_wait <= 0) timer.cancel();
    });
  }

  Future<void> _fail(Object error) async {
    final expired = await widget.session.handleError(error);
    if (!mounted) return;
    if (expired) {
      Navigator.of(context).pop(false);
    } else {
      setState(() => _error = AppStrings.of(context).accountProblem(error));
    }
  }

  Future<void> _send() async {
    final token = widget.session.token;
    if (!mounted || token == null || _sending) return;
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      final result = await widget.api.sendEmailCode(token);
      if (result.user != null) {
        await widget.session.updateUser(result.user!);
        if (mounted) Navigator.of(context).pop(true);
        return;
      }
      if (!mounted) return;
      setState(() {
        _sent = true;
        if (result.sent) _code.clear();
        _countDown(result.wait);
      });
    } catch (error) {
      await _fail(error);
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _confirm() async {
    final token = widget.session.token;
    if (token == null || _checking || _code.text.length != 6) return;
    setState(() {
      _checking = true;
      _error = null;
    });
    try {
      final user = await widget.api.verifyEmailCode(token, _code.text);
      await widget.session.updateUser(user);
      if (mounted) Navigator.of(context).pop(true);
    } catch (error) {
      await _fail(error);
    } finally {
      if (mounted) setState(() => _checking = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final colors = Theme.of(context).colorScheme;
    final email = widget.session.user?.email ?? '';
    final String status;
    if (_sending) {
      status = s.isVi ? 'Đang gửi mã tới $email…' : 'Sending a code to $email…';
    } else if (_sent) {
      status = s.isVi
          ? 'Mã 6 số đã gửi tới $email. Không thấy thì xem mục Thư rác.'
          : 'A 6-digit code was sent to $email. Check Spam if you cannot see it.';
    } else {
      status = s.isVi ? 'Chưa gửi được mã tới $email.' : 'No code sent yet.';
    }
    return Scaffold(
      key: const ValueKey('email-verify-page'),
      appBar: AppBar(title: Text(s.isVi ? 'Xác minh email' : 'Verify email')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Icon(
                Icons.mark_email_read_outlined,
                size: 56,
                color: colors.primary,
              ),
              const SizedBox(height: 16),
              Text(status, textAlign: TextAlign.center),
              const SizedBox(height: 20),
              TextField(
                key: const ValueKey('email-code'),
                controller: _code,
                keyboardType: TextInputType.number,
                autofillHints: const [AutofillHints.oneTimeCode],
                inputFormatters: [
                  FilteringTextInputFormatter.digitsOnly,
                  LengthLimitingTextInputFormatter(6),
                ],
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 26,
                  letterSpacing: 8,
                  fontWeight: FontWeight.w700,
                ),
                decoration: InputDecoration(
                  labelText: s.isVi ? 'Mã 6 số' : '6-digit code',
                  errorText: _error,
                  errorMaxLines: 3,
                ),
                onChanged: (_) => setState(() => _error = null),
                onSubmitted: (_) => _confirm(),
              ),
              const SizedBox(height: 16),
              FilledButton(
                key: const ValueKey('email-code-confirm'),
                onPressed: _checking || _code.text.length != 6
                    ? null
                    : _confirm,
                child: Text(
                  _checking
                      ? (s.isVi ? 'Đang kiểm tra…' : 'Checking…')
                      : (s.isVi ? 'Xác nhận' : 'Confirm'),
                ),
              ),
              const SizedBox(height: 8),
              TextButton(
                key: const ValueKey('email-code-resend'),
                onPressed: _sending || _wait > 0 ? null : _send,
                child: Text(
                  _wait > 0
                      ? (s.isVi
                            ? 'Gửi lại mã sau $_wait giây'
                            : 'Resend in $_wait s')
                      : (s.isVi ? 'Gửi lại mã' : 'Resend code'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
