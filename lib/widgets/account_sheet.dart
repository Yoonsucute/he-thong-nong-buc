import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../screens/auth_screens.dart';
import '../services/account_session.dart';
import '../services/api_service.dart';

enum _Mode { login, register, forgot, reset, changeRequired }

/// Mở trang Đăng nhập hoặc trang Đăng ký riêng. Trả về true khi đã đăng nhập
/// xong (kể cả đã đổi mật khẩu tạm), để nơi gọi làm tiếp bước kết nối Telegram.
Future<bool> showAccountSheet(
  BuildContext context, {
  required ApiService api,
  required AccountSession session,
  bool register = false,
}) async {
  final done = await Navigator.of(context).push<bool>(
    MaterialPageRoute<bool>(
      builder: (_) => _AuthRouteHost(
        api: api,
        session: session,
        startWithRegister: register,
      ),
    ),
  );
  // Đăng nhập bằng mật khẩu tạm mà đóng màn khi chưa đổi: không giữ phiên
  // (máy chủ cũng không cho dùng phiên đó cho việc gì).
  if (done != true && (session.user?.mustChangePassword ?? false)) {
    await session.signOut(api);
  }
  return (done ?? false) && session.signedIn;
}

class _AuthRouteHost extends StatefulWidget {
  const _AuthRouteHost({
    required this.api,
    required this.session,
    required this.startWithRegister,
  });

  final ApiService api;
  final AccountSession session;
  final bool startWithRegister;

  @override
  State<_AuthRouteHost> createState() => _AuthRouteHostState();
}

class _AuthRouteHostState extends State<_AuthRouteHost> {
  late bool _register = widget.startWithRegister;
  String _prefillEmail = '';

  @override
  Widget build(BuildContext context) {
    if (_register) {
      return RegisterPage(
        api: widget.api,
        session: widget.session,
        onSwitchToLogin: ([String email = '']) => setState(() {
          if (email.isNotEmpty) _prefillEmail = email;
          _register = false;
        }),
      );
    }
    return LoginPage(
      api: widget.api,
      session: widget.session,
      initialEmail: _prefillEmail,
      onSwitchToRegister: () => setState(() => _register = true),
    );
  }
}

class AccountForm extends StatefulWidget {
  const AccountForm({
    super.key,
    required this.api,
    required this.session,
    this.startWithRegister = false,
  });

  final ApiService api;
  final AccountSession session;
  final bool startWithRegister;

  @override
  State<AccountForm> createState() => _AccountFormState();
}

class _AccountFormState extends State<AccountForm> {
  late _Mode _mode = widget.startWithRegister ? _Mode.register : _Mode.login;
  final _phone = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  final _code = TextEditingController();
  String? _error, _message;
  String _temporary = '';
  bool _busy = false;

  @override
  void dispose() {
    for (final c in [_phone, _password, _confirm, _code]) {
      c.dispose();
    }
    super.dispose();
  }

  void _switch(_Mode mode) {
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      _mode = mode;
      _error = null;
      _message = null;
      _password.clear();
      _confirm.clear();
      _code.clear();
    });
  }

  /// Kiểm tra nhanh trên máy; máy chủ vẫn kiểm tra lại (số điện thoại...).
  String? _checkNew(AppStrings s) {
    if (_password.text.length < 8) return s.accountTooShort;
    if (_password.text != _confirm.text) return s.accountMismatch;
    return null;
  }

  Future<void> _submit() async {
    final s = AppStrings.of(context);
    if (_busy) return;
    final local = switch (_mode) {
      _Mode.register || _Mode.reset || _Mode.changeRequired => _checkNew(s),
      _ => null,
    };
    if (local != null) {
      setState(() => _error = local);
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      switch (_mode) {
        case _Mode.login:
          final typed = _password.text;
          final auth = await widget.api.login(_phone.text, typed);
          await widget.session.signIn(auth);
          if (auth.user.mustChangePassword) {
            _temporary = typed;
            _switch(_Mode.changeRequired);
            return;
          }
          if (mounted) Navigator.of(context).pop(true);
        case _Mode.register:
          final auth = await widget.api.register(
            _phone.text,
            _password.text,
            _confirm.text,
          );
          await widget.session.signIn(auth);
          if (mounted) Navigator.of(context).pop(true);
        case _Mode.forgot:
          final message = await widget.api.forgotPassword(_phone.text);
          setState(() {
            _mode = _Mode.reset;
            _message = s.isVi ? message : s.accountForgotSent;
          });
        case _Mode.reset:
          final message = await widget.api.resetPassword(
            _phone.text,
            _code.text.trim(),
            _password.text,
            _confirm.text,
          );
          _switch(_Mode.login);
          setState(() => _message = s.isVi ? message : s.accountResetDone);
        case _Mode.changeRequired:
          final auth = await widget.api.changePassword(
            widget.session.token!,
            _temporary,
            _password.text,
            _confirm.text,
          );
          await widget.session.signIn(auth);
          if (mounted) Navigator.of(context).pop(true);
      }
    } catch (error) {
      if (mounted) setState(() => _error = s.accountProblem(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final title = switch (_mode) {
      _Mode.login => s.accountLoginTitle,
      _Mode.register => s.accountRegisterTitle,
      _Mode.forgot || _Mode.reset => s.accountForgotTitle,
      _Mode.changeRequired => s.accountChangePassword,
    };
    final submit = switch (_mode) {
      _Mode.login => s.accountLogin,
      _Mode.register => s.accountRegister,
      _Mode.forgot => s.accountSendCode,
      _Mode.reset => s.accountReset,
      _Mode.changeRequired => s.accountChangePassword,
    };
    final newPassword = _mode != _Mode.login && _mode != _Mode.forgot;
    final theme = Theme.of(context);
    return Padding(
      key: const ValueKey('account-sheet'),
      padding: EdgeInsets.fromLTRB(
        22,
        4,
        22,
        22 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: SingleChildScrollView(
        child: AutofillGroup(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(title, style: theme.textTheme.titleLarge),
              const SizedBox(height: 8),
              if (_mode == _Mode.forgot) Text(s.accountForgotHint),
              if (_mode == _Mode.changeRequired) Text(s.accountChangeRequired),
              if (_message != null)
                Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: Text(
                    _message!,
                    key: const ValueKey('account-message'),
                    style: TextStyle(color: theme.colorScheme.primary),
                  ),
                ),
              const SizedBox(height: 10),
              if (_mode != _Mode.changeRequired)
                TextField(
                  key: const ValueKey('account-phone'),
                  controller: _phone,
                  enabled: _mode != _Mode.reset,
                  keyboardType: TextInputType.phone,
                  autofillHints: const [AutofillHints.telephoneNumber],
                  decoration: InputDecoration(
                    labelText: s.accountPhone,
                    hintText: s.accountPhoneHint,
                  ),
                ),
              if (_mode == _Mode.reset) ...[
                const SizedBox(height: 10),
                TextField(
                  key: const ValueKey('account-code'),
                  controller: _code,
                  keyboardType: TextInputType.number,
                  maxLength: 6,
                  decoration: InputDecoration(
                    labelText: s.accountCode,
                    counterText: '',
                  ),
                ),
              ],
              if (_mode != _Mode.forgot) ...[
                const SizedBox(height: 10),
                TextField(
                  key: const ValueKey('account-password'),
                  controller: _password,
                  obscureText: true,
                  autofillHints: [
                    newPassword
                        ? AutofillHints.newPassword
                        : AutofillHints.password,
                  ],
                  decoration: InputDecoration(
                    labelText: newPassword ? s.accountNew : s.accountPassword,
                    helperText: newPassword ? s.accountPasswordHint : null,
                  ),
                ),
              ],
              if (newPassword) ...[
                const SizedBox(height: 10),
                TextField(
                  key: const ValueKey('account-confirm'),
                  controller: _confirm,
                  obscureText: true,
                  decoration: InputDecoration(
                    labelText: _mode == _Mode.register
                        ? s.accountConfirm
                        : s.accountNewConfirm,
                  ),
                  onSubmitted: (_) => _submit(),
                ),
              ],
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.only(top: 10),
                  child: Text(
                    _error!,
                    key: const ValueKey('account-error'),
                    style: TextStyle(color: theme.colorScheme.error),
                  ),
                ),
              const SizedBox(height: 16),
              FilledButton(
                key: const ValueKey('account-submit'),
                onPressed: _busy ? null : _submit,
                child: Text(submit),
              ),
              const SizedBox(height: 6),
              if (_mode == _Mode.login) ...[
                TextButton(
                  key: const ValueKey('account-to-register'),
                  onPressed: () => _switch(_Mode.register),
                  child: Text(s.accountNoAccount),
                ),
                TextButton(
                  key: const ValueKey('account-forgot'),
                  onPressed: () => _switch(_Mode.forgot),
                  child: Text(s.accountForgot),
                ),
              ] else if (_mode != _Mode.changeRequired)
                TextButton(
                  key: const ValueKey('account-to-login'),
                  onPressed: () => _switch(_Mode.login),
                  child: Text(
                    _mode == _Mode.register
                        ? s.accountHaveAccount
                        : s.accountBackToLogin,
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Thẻ "Tài khoản" trong tab Cài đặt.
class AccountCard extends StatelessWidget {
  const AccountCard({super.key, required this.api, required this.session});

  final ApiService api;
  final AccountSession session;

  void _say(BuildContext context, String text) => ScaffoldMessenger.maybeOf(
    context,
  )?.showSnackBar(SnackBar(content: Text(text)));

  Future<void> _changePassword(BuildContext context) async {
    final s = AppStrings.of(context);
    final fields = [for (var i = 0; i < 3; i++) TextEditingController()];
    final labels = [s.accountCurrent, s.accountNew, s.accountNewConfirm];
    String? error;
    final done = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (dialogContext, setLocal) => AlertDialog(
          key: const ValueKey('account-change-dialog'),
          title: Text(s.accountChangePassword),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              for (var i = 0; i < 3; i++)
                TextField(
                  key: ValueKey('account-change-$i'),
                  controller: fields[i],
                  obscureText: true,
                  decoration: InputDecoration(labelText: labels[i]),
                ),
              if (error != null)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    error!,
                    style: TextStyle(
                      color: Theme.of(dialogContext).colorScheme.error,
                    ),
                  ),
                ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: Text(s.accountCancel),
            ),
            FilledButton(
              key: const ValueKey('account-change-submit'),
              onPressed: () async {
                if (fields[1].text.length < 8) {
                  setLocal(() => error = s.accountTooShort);
                  return;
                }
                if (fields[1].text != fields[2].text) {
                  setLocal(() => error = s.accountMismatch);
                  return;
                }
                try {
                  final auth = await api.changePassword(
                    session.token!,
                    fields[0].text,
                    fields[1].text,
                    fields[2].text,
                  );
                  await session.signIn(auth);
                  if (dialogContext.mounted) {
                    Navigator.of(dialogContext).pop(true);
                  }
                } catch (e) {
                  setLocal(() => error = s.accountProblem(e));
                }
              },
              child: Text(s.accountChangePassword),
            ),
          ],
        ),
      ),
    );
    for (final f in fields) {
      f.dispose();
    }
    if (done == true && context.mounted) _say(context, s.accountPasswordChanged);
  }

  Future<void> _delete(BuildContext context) async {
    final s = AppStrings.of(context);
    final password = TextEditingController();
    String? error;
    final done = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (dialogContext, setLocal) => AlertDialog(
          key: const ValueKey('account-delete-dialog'),
          title: Text(s.accountDelete),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(s.accountDeleteBody),
              TextField(
                key: const ValueKey('account-delete-password'),
                controller: password,
                obscureText: true,
                decoration: InputDecoration(labelText: s.accountPassword),
              ),
              if (error != null)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    error!,
                    style: TextStyle(
                      color: Theme.of(dialogContext).colorScheme.error,
                    ),
                  ),
                ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: Text(s.accountCancel),
            ),
            FilledButton(
              key: const ValueKey('account-delete-submit'),
              style: FilledButton.styleFrom(
                backgroundColor: Theme.of(dialogContext).colorScheme.error,
              ),
              onPressed: () async {
                try {
                  await api.deleteAccount(session.token!, password.text);
                  await session.clear();
                  if (dialogContext.mounted) {
                    Navigator.of(dialogContext).pop(true);
                  }
                } catch (e) {
                  setLocal(() => error = s.accountProblem(e));
                }
              },
              child: Text(s.accountDelete),
            ),
          ],
        ),
      ),
    );
    password.dispose();
    if (done == true && context.mounted) _say(context, s.accountDeleted);
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    return AnimatedBuilder(
      animation: session,
      builder: (context, _) {
        final user = session.user;
        return Column(
          key: const ValueKey('account-card'),
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              s.accountCardTitle,
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 6),
            if (!session.signedIn) ...[
              Text(s.accountSignedOutBody),
              const SizedBox(height: 10),
              Wrap(
                spacing: 10,
                runSpacing: 8,
                children: [
                  FilledButton(
                    key: const ValueKey('account-open-login'),
                    onPressed: () => showAccountSheet(
                      context,
                      api: api,
                      session: session,
                    ),
                    child: Text(s.accountLogin),
                  ),
                  OutlinedButton(
                    key: const ValueKey('account-open-register'),
                    onPressed: () => showAccountSheet(
                      context,
                      api: api,
                      session: session,
                      register: true,
                    ),
                    child: Text(s.accountRegister),
                  ),
                ],
              ),
            ] else ...[
              Text(
                user?.displayName.isNotEmpty == true
                    ? 'Đã đăng nhập · ${user!.displayName}'
                    : s.accountSignedInAs(user?.phoneMasked ?? '…'),
                key: const ValueKey('account-phone-masked'),
              ),
              if (user != null &&
                  user.email.isNotEmpty &&
                  user.displayName != user.email) ...[
                const SizedBox(height: 2),
                Text(
                  user.email,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ],
              if (user != null && user.email.isNotEmpty) ...[
                const SizedBox(height: 6),
                if (user.emailVerified)
                  const Row(
                    key: ValueKey('account-email-verified'),
                    children: [
                      Icon(
                        Icons.check_circle_rounded,
                        size: 18,
                        color: Colors.green,
                      ),
                      SizedBox(width: 6),
                      Text(
                        'Đã xác minh',
                        style: TextStyle(
                          color: Colors.green,
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  )
                else
                  Row(
                    key: const ValueKey('account-email-unverified'),
                    children: [
                      Icon(
                        Icons.mark_email_unread_outlined,
                        size: 16,
                        color: Theme.of(context).colorScheme.primary,
                      ),
                      const SizedBox(width: 6),
                      const Expanded(
                        child: Text(
                          'Email chưa xác minh',
                          style: TextStyle(fontSize: 12.5),
                        ),
                      ),
                      TextButton(
                        key: const ValueKey('account-check-verified'),
                        onPressed: () => session.refresh(api),
                        child: const Text('Kiểm tra'),
                      ),
                      TextButton(
                        onPressed: () async {
                          final token = session.token;
                          if (token == null) return;
                          try {
                            final msg = await api.resendVerification(token);
                            if (context.mounted) _say(context, msg);
                          } catch (e) {
                            if (context.mounted) {
                              _say(context, s.accountProblem(e));
                            }
                          }
                        },
                        child: const Text('Gửi lại'),
                      ),
                    ],
                  ),
              ],
              const SizedBox(height: 10),
              Wrap(
                spacing: 10,
                runSpacing: 8,
                children: [
                  OutlinedButton(
                    key: const ValueKey('account-change'),
                    onPressed: () => _changePassword(context),
                    child: Text(s.accountChangePassword),
                  ),
                  FilledButton.tonalIcon(
                    key: const ValueKey('account-logout'),
                    onPressed: () async {
                      await session.signOut(api);
                      if (context.mounted) _say(context, s.accountSignedOut);
                    },
                    icon: const Icon(Icons.logout_rounded, size: 18),
                    label: Text(s.accountLogout),
                  ),
                  TextButton(
                    key: const ValueKey('account-delete'),
                    style: TextButton.styleFrom(
                      foregroundColor: Theme.of(context).colorScheme.error,
                    ),
                    onPressed: () => _delete(context),
                    child: Text(s.accountDelete),
                  ),
                ],
              ),
            ],
          ],
        );
      },
    );
  }
}

/// Bảo đảm đã đăng nhập trước khi kết nối Zalo/Telegram: chưa thì mở màn
/// đăng ký/đăng nhập. Trả về token, hoặc null nếu người dùng bỏ ngang.
Future<String?> ensureSignedIn(
  BuildContext context, {
  required ApiService api,
  required AccountSession session,
}) async {
  if (session.signedIn) return session.token;
  final ok = await showAccountSheet(context, api: api, session: session);
  return ok ? session.token : null;
}
