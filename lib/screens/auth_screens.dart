import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_sign_in/google_sign_in.dart';

import '../l10n/app_strings.dart';
import '../models/account.dart';
import '../services/account_session.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/dashboard_widgets.dart';

const _googleWebClientId = String.fromEnvironment(
  'GOOGLE_CLIENT_ID',
  defaultValue:
      '839650033976-8fnk89drild31eeqoqld8gr1uri8qioq.apps.googleusercontent.com',
);

final _emailRegex = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

/// Chọn tài khoản Google rồi đăng nhập máy chủ; email mới thì máy chủ tự tạo
/// tài khoản. Trả về null khi người dùng đóng hộp chọn tài khoản.
Future<AccountAuth?> _authWithGoogle(ApiService api) async {
  final google = GoogleSignIn(
    scopes: const ['email', 'profile'],
    clientId: kIsWeb ? _googleWebClientId : null,
    serverClientId: kIsWeb ? null : _googleWebClientId,
  );
  // Luôn xóa cache tài khoản Google trước đó để hiện hộp chọn tài khoản khi đăng nhập lại.
  try {
    await google.signOut();
  } catch (_) {}
  final account = await google.signIn();
  if (account == null) return null;
  final idToken = (await account.authentication).idToken;
  if (idToken == null || idToken.isEmpty) {
    throw PlatformException(code: 'sign_in_failed', message: 'no id token');
  }
  return api.loginWithGoogle(idToken);
}

/// Lỗi SDK Google thành câu dễ hiểu; lỗi máy chủ giữ cách báo chung.
String _googleProblem(BuildContext context, Object error) {
  if (error is! PlatformException) {
    return AppStrings.of(context).accountProblem(error);
  }
  debugPrint('Google sign-in: $error');
  if (error.code == 'network_error') {
    return 'Không kết nối được Google. Hãy kiểm tra mạng rồi thử lại.';
  }
  // Mã 10 (DEVELOPER_ERROR): SHA-1 của khóa ký app chưa khai báo trên Google Cloud.
  if (RegExp(r'(^|\D)10:').hasMatch(error.message ?? '')) {
    return 'Google chưa chấp nhận bản app này (mã 10). Hãy dùng email và mật khẩu.';
  }
  return 'Chưa đăng nhập được bằng Google. Hãy thử lại hoặc dùng email và mật khẩu.';
}

/// Màn hình Đăng nhập riêng biệt cho app HeatWatch.
class LoginPage extends StatefulWidget {
  const LoginPage({
    super.key,
    required this.api,
    required this.session,
    this.onSwitchToRegister,
    this.initialEmail = '',
  });

  final ApiService api;
  final AccountSession session;
  final VoidCallback? onSwitchToRegister;
  final String initialEmail;

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  late final _email = TextEditingController(text: widget.initialEmail);
  final _password = TextEditingController();
  final _forgotEmail = TextEditingController();
  bool _obscurePassword = true;
  bool _busy = false;
  String? _error;
  String? _message;

  bool get _isEmailValid => _emailRegex.hasMatch(_email.text.trim());
  bool get _isPasswordValid => _password.text.length >= 8;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _forgotEmail.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_busy) return;
    final email = _email.text.trim();
    final password = _password.text;
    if (!_emailRegex.hasMatch(email)) {
      setState(() {
        _error = 'Vui lòng nhập email hợp lệ.';
        _message = null;
      });
      return;
    }
    if (password.isEmpty) {
      setState(() {
        _error = 'Vui lòng nhập mật khẩu.';
        _message = null;
      });
      return;
    }
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      _busy = true;
      _error = null;
      _message = null;
    });
    try {
      final auth = await widget.api.loginWithEmail(email, password);
      await widget.session.signIn(auth);
      if (mounted && Navigator.of(context).canPop()) {
        Navigator.of(context).pop(true);
      }
    } catch (error) {
      if (mounted) {
        setState(() => _error = AppStrings.of(context).accountProblem(error));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _googleSignIn() async {
    if (_busy) return;
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      _busy = true;
      _error = null;
      _message = null;
    });
    try {
      final auth = await _authWithGoogle(widget.api);
      if (auth == null) return;
      await widget.session.signIn(auth);
      if (mounted && Navigator.of(context).canPop()) {
        Navigator.of(context).pop(true);
      }
    } catch (error) {
      if (mounted) {
        setState(() => _error = _googleProblem(context, error));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _openForgotDialog() async {
    if (_busy) return;
    _forgotEmail.text = _email.text.trim();
    String? dialogError;
    bool sending = false;
    final sentMessage = await showDialog<String>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Quên mật khẩu?'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text(
                'Nhập email đã đăng ký để nhận liên kết đặt lại mật khẩu.',
              ),
              const SizedBox(height: 12),
              TextField(
                key: const ValueKey('forgot-email'),
                controller: _forgotEmail,
                keyboardType: TextInputType.emailAddress,
                decoration: const InputDecoration(
                  labelText: 'Email',
                  hintText: 'ten@gmail.com',
                ),
              ),
              if (dialogError != null) ...[
                const SizedBox(height: 8),
                Text(
                  dialogError!,
                  style: TextStyle(
                    color: Theme.of(context).colorScheme.error,
                    fontSize: 13,
                  ),
                ),
              ],
            ],
          ),
          actions: [
            TextButton(
              onPressed: sending
                  ? null
                  : () => Navigator.of(dialogContext).pop(),
              child: const Text('Hủy'),
            ),
            FilledButton(
              key: const ValueKey('forgot-submit'),
              onPressed: sending
                  ? null
                  : () async {
                      final email = _forgotEmail.text.trim();
                      if (!_emailRegex.hasMatch(email)) {
                        setDialogState(
                          () => dialogError = 'Vui lòng nhập email hợp lệ.',
                        );
                        return;
                      }
                      setDialogState(() {
                        sending = true;
                        dialogError = null;
                      });
                      try {
                        final msg = await widget.api.forgotPasswordEmail(email);
                        if (dialogContext.mounted) {
                          Navigator.of(dialogContext).pop(msg);
                        }
                      } catch (error) {
                        setDialogState(() {
                          sending = false;
                          dialogError = AppStrings.of(
                            dialogContext,
                          ).accountProblem(error);
                        });
                      }
                    },
              child: sending
                  ? const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Gửi liên kết'),
            ),
          ],
        ),
      ),
    );
    if (sentMessage != null && sentMessage.isNotEmpty && mounted) {
      setState(() {
        _error = null;
        _message = sentMessage;
      });
    }
  }

  void _goToRegister() {
    if (_busy) return;
    if (widget.onSwitchToRegister != null) {
      widget.onSwitchToRegister!();
      return;
    }
    Navigator.of(context).pushReplacement(
      MaterialPageRoute<bool>(
        builder: (_) => RegisterPage(api: widget.api, session: widget.session),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    return _AuthShell(
      title: 'Đăng nhập',
      subtitle: 'Theo dõi nhiệt độ và nhận cảnh báo HeatWatch',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (_error != null) ...[
            _StatusBanner(
              key: const ValueKey('auth-error'),
              text: _error!,
              isError: true,
            ),
            const SizedBox(height: 12),
          ],
          if (_message != null) ...[
            _StatusBanner(
              key: const ValueKey('auth-message'),
              text: _message!,
              isError: false,
            ),
            const SizedBox(height: 12),
          ],
          TextField(
            key: const ValueKey('login-email'),
            controller: _email,
            enabled: !_busy,
            keyboardType: TextInputType.emailAddress,
            textInputAction: TextInputAction.next,
            onChanged: (_) => setState(() {}),
            decoration: InputDecoration(
              labelText: 'Email',
              hintText: 'ten@gmail.com',
              prefixIcon: const Icon(Icons.email_outlined),
              suffixIcon: _isEmailValid
                  ? const Icon(Icons.check_circle_rounded, color: Colors.green)
                  : null,
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            key: const ValueKey('login-password'),
            controller: _password,
            enabled: !_busy,
            obscureText: _obscurePassword,
            textInputAction: TextInputAction.done,
            onChanged: (_) => setState(() {}),
            onSubmitted: (_) => _submit(),
            decoration: InputDecoration(
              labelText: 'Mật khẩu',
              prefixIcon: const Icon(Icons.lock_outline_rounded),
              suffixIcon: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (_isPasswordValid)
                    const Icon(Icons.check_circle_rounded, color: Colors.green),
                  IconButton(
                    key: const ValueKey('login-toggle-password'),
                    onPressed: () =>
                        setState(() => _obscurePassword = !_obscurePassword),
                    icon: Icon(
                      _obscurePassword
                          ? Icons.visibility_outlined
                          : Icons.visibility_off_outlined,
                    ),
                  ),
                ],
              ),
            ),
          ),
          Align(
            alignment: Alignment.centerRight,
            child: TextButton(
              key: const ValueKey('login-forgot'),
              onPressed: _busy ? null : _openForgotDialog,
              child: const Text('Quên mật khẩu?'),
            ),
          ),
          const SizedBox(height: 4),
          FilledButton(
            key: const ValueKey('login-submit'),
            onPressed: _busy ? null : _submit,
            style: FilledButton.styleFrom(
              padding: const EdgeInsets.symmetric(vertical: 14),
            ),
            child: _busy
                ? const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Text('Đăng nhập'),
          ),
          // Bản web: thư viện Google không trả idToken nên chưa dùng được.
          if (!kIsWeb) ...[
            const SizedBox(height: 10),
            OutlinedButton.icon(
              key: const ValueKey('login-google'),
              onPressed: _busy ? null : _googleSignIn,
              style: OutlinedButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 13),
              ),
              icon: const Icon(Icons.g_mobiledata_rounded, size: 22),
              label: const Text('Đăng nhập bằng Google'),
            ),
          ],
          const SizedBox(height: 14),
          Wrap(
            alignment: WrapAlignment.center,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text(
                'Chưa có tài khoản? ',
                style: TextStyle(color: hw.muted, fontSize: 13.5),
              ),
              TextButton(
                key: const ValueKey('login-to-register'),
                onPressed: _busy ? null : _goToRegister,
                child: const Text('Đăng ký ngay'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Màn hình Đăng ký riêng biệt cho app HeatWatch.
class RegisterPage extends StatefulWidget {
  const RegisterPage({
    super.key,
    required this.api,
    required this.session,
    this.onSwitchToLogin,
  });

  final ApiService api;
  final AccountSession session;
  final void Function([String email])? onSwitchToLogin;

  @override
  State<RegisterPage> createState() => _RegisterPageState();
}

class _RegisterPageState extends State<RegisterPage> {
  final _fullName = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();

  bool _obscurePassword = true;
  bool _obscureConfirm = true;
  bool _termsAccepted = false;
  bool _busy = false;

  String? _nameError;
  String? _emailError;
  String? _passwordError;
  String? _confirmError;
  String? _serverError;

  @override
  void dispose() {
    _fullName.dispose();
    _email.dispose();
    _password.dispose();
    _confirm.dispose();
    super.dispose();
  }

  bool get _isNameValid => _fullName.text.trim().isNotEmpty;
  bool get _isEmailValid => _emailRegex.hasMatch(_email.text.trim());
  bool get _isPasswordValid => _password.text.length >= 8;
  bool get _isConfirmValid =>
      _confirm.text.isNotEmpty && _confirm.text == _password.text;

  void _validateName(String value) {
    setState(() {
      _nameError = value.trim().isEmpty ? 'Vui lòng nhập họ và tên.' : null;
    });
  }

  void _validateEmail(String value) {
    final trimmed = value.trim();
    setState(() {
      _emailError = trimmed.isEmpty || !_emailRegex.hasMatch(trimmed)
          ? 'Email không hợp lệ (ví dụ: ten@gmail.com).'
          : null;
    });
  }

  void _validatePassword(String value) {
    setState(() {
      _passwordError = value.length < 8 ? 'Mật khẩu tối thiểu 8 ký tự.' : null;
      if (_confirm.text.isNotEmpty) {
        _confirmError = _confirm.text != value
            ? 'Hai ô mật khẩu chưa khớp.'
            : null;
      }
    });
  }

  void _validateConfirm(String value) {
    setState(() {
      _confirmError = value != _password.text
          ? 'Hai ô mật khẩu chưa khớp.'
          : null;
    });
  }

  Future<void> _submit() async {
    if (_busy) return;
    _validateName(_fullName.text);
    _validateEmail(_email.text);
    _validatePassword(_password.text);
    _validateConfirm(_confirm.text);

    if (_nameError != null ||
        _emailError != null ||
        _passwordError != null ||
        _confirmError != null) {
      return;
    }
    if (!_termsAccepted) {
      setState(() {
        _serverError = 'Vui lòng đồng ý với điều khoản sử dụng để tiếp tục.';
      });
      return;
    }
    FocusManager.instance.primaryFocus?.unfocus();
    final messenger = ScaffoldMessenger.maybeOf(context);
    setState(() {
      _busy = true;
      _serverError = null;
    });
    try {
      await widget.api.registerWithEmail(
        fullName: _fullName.text.trim(),
        email: _email.text.trim(),
        password: _password.text,
        confirm: _confirm.text,
        termsAccepted: _termsAccepted,
      );
      messenger?.showSnackBar(
        const SnackBar(
          content: Text(
            'Đăng ký thành công! Vui lòng kiểm tra email xác minh và đăng nhập.',
          ),
        ),
      );
      if (!mounted) return;
      if (widget.onSwitchToLogin != null) {
        widget.onSwitchToLogin!(_email.text.trim());
      } else {
        await Navigator.of(context).pushReplacement(
          MaterialPageRoute<bool>(
            builder: (_) => LoginPage(
              api: widget.api,
              session: widget.session,
              initialEmail: _email.text.trim(),
            ),
          ),
        );
      }
    } catch (error) {
      if (mounted) {
        setState(
          () => _serverError = AppStrings.of(context).accountProblem(error),
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _googleSignUp() async {
    if (_busy) return;
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      _busy = true;
      _serverError = null;
    });
    try {
      final auth = await _authWithGoogle(widget.api);
      if (auth == null) return;
      await widget.session.signIn(auth);
      if (mounted && Navigator.of(context).canPop()) {
        Navigator.of(context).pop(true);
      }
    } catch (error) {
      if (mounted) {
        setState(() => _serverError = _googleProblem(context, error));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _goToLogin() {
    if (_busy) return;
    if (widget.onSwitchToLogin != null) {
      widget.onSwitchToLogin!();
      return;
    }
    Navigator.of(context).pushReplacement(
      MaterialPageRoute<bool>(
        builder: (_) => LoginPage(api: widget.api, session: widget.session),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    return _AuthShell(
      title: 'Đăng ký tài khoản',
      subtitle: 'Tạo tài khoản HeatWatch mới',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (_serverError != null) ...[
            _StatusBanner(
              key: const ValueKey('auth-error'),
              text: _serverError!,
              isError: true,
            ),
            const SizedBox(height: 12),
          ],
          TextField(
            key: const ValueKey('register-name'),
            controller: _fullName,
            enabled: !_busy,
            textInputAction: TextInputAction.next,
            onChanged: _validateName,
            decoration: InputDecoration(
              labelText: 'Họ tên',
              hintText: 'Nguyễn Văn A',
              prefixIcon: const Icon(Icons.person_outline_rounded),
              errorText: _nameError,
              suffixIcon: _isNameValid
                  ? const Icon(Icons.check_circle_rounded, color: Colors.green)
                  : null,
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            key: const ValueKey('register-email'),
            controller: _email,
            enabled: !_busy,
            keyboardType: TextInputType.emailAddress,
            textInputAction: TextInputAction.next,
            onChanged: _validateEmail,
            decoration: InputDecoration(
              labelText: 'Email',
              hintText: 'ten@gmail.com',
              prefixIcon: const Icon(Icons.email_outlined),
              errorText: _emailError,
              suffixIcon: _isEmailValid
                  ? const Icon(Icons.check_circle_rounded, color: Colors.green)
                  : null,
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            key: const ValueKey('register-password'),
            controller: _password,
            enabled: !_busy,
            obscureText: _obscurePassword,
            textInputAction: TextInputAction.next,
            onChanged: _validatePassword,
            decoration: InputDecoration(
              labelText: 'Mật khẩu (tối thiểu 8 ký tự)',
              prefixIcon: const Icon(Icons.lock_outline_rounded),
              errorText: _passwordError,
              suffixIcon: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (_isPasswordValid)
                    const Icon(Icons.check_circle_rounded, color: Colors.green),
                  IconButton(
                    key: const ValueKey('register-toggle-password'),
                    onPressed: () =>
                        setState(() => _obscurePassword = !_obscurePassword),
                    icon: Icon(
                      _obscurePassword
                          ? Icons.visibility_outlined
                          : Icons.visibility_off_outlined,
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            key: const ValueKey('register-confirm'),
            controller: _confirm,
            enabled: !_busy,
            obscureText: _obscureConfirm,
            textInputAction: TextInputAction.done,
            onChanged: _validateConfirm,
            onSubmitted: (_) => _submit(),
            decoration: InputDecoration(
              labelText: 'Nhập lại mật khẩu',
              prefixIcon: const Icon(Icons.lock_reset_rounded),
              errorText: _confirmError,
              suffixIcon: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (_isConfirmValid)
                    const Icon(Icons.check_circle_rounded, color: Colors.green),
                  IconButton(
                    key: const ValueKey('register-toggle-confirm'),
                    onPressed: () =>
                        setState(() => _obscureConfirm = !_obscureConfirm),
                    icon: Icon(
                      _obscureConfirm
                          ? Icons.visibility_outlined
                          : Icons.visibility_off_outlined,
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 8),
          CheckboxListTile(
            key: const ValueKey('register-terms'),
            value: _termsAccepted,
            onChanged: _busy
                ? null
                : (v) => setState(() {
                    _termsAccepted = v ?? false;
                    if (_termsAccepted) _serverError = null;
                  }),
            controlAffinity: ListTileControlAffinity.leading,
            contentPadding: EdgeInsets.zero,
            title: const Text(
              'Tôi đồng ý với Điều khoản sử dụng và Chính sách bảo mật',
              style: TextStyle(fontSize: 13),
            ),
          ),
          const SizedBox(height: 8),
          FilledButton(
            key: const ValueKey('register-submit'),
            onPressed: _busy ? null : _submit,
            style: FilledButton.styleFrom(
              padding: const EdgeInsets.symmetric(vertical: 14),
            ),
            child: _busy
                ? const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Text('Đăng ký'),
          ),
          // Bản web: thư viện Google không trả idToken nên chưa dùng được.
          if (!kIsWeb) ...[
            const SizedBox(height: 10),
            OutlinedButton.icon(
              key: const ValueKey('register-google'),
              onPressed: _busy ? null : _googleSignUp,
              style: OutlinedButton.styleFrom(
                padding: const EdgeInsets.symmetric(vertical: 13),
              ),
              icon: const Icon(Icons.g_mobiledata_rounded, size: 22),
              label: const Text('Đăng ký bằng Google'),
            ),
            const SizedBox(height: 6),
            Text(
              'Đăng ký bằng Google nghĩa là bạn đồng ý với Điều khoản sử dụng và Chính sách bảo mật.',
              textAlign: TextAlign.center,
              style: TextStyle(color: hw.muted, fontSize: 12),
            ),
          ],
          const SizedBox(height: 12),
          Wrap(
            alignment: WrapAlignment.center,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text(
                'Đã có tài khoản? ',
                style: TextStyle(color: hw.muted, fontSize: 13.5),
              ),
              TextButton(
                key: const ValueKey('register-to-login'),
                onPressed: _busy ? null : _goToLogin,
                child: const Text('Đăng nhập'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _AuthShell extends StatelessWidget {
  const _AuthShell({
    required this.title,
    required this.subtitle,
    required this.child,
  });

  final String title;
  final String subtitle;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Container(
                key: const ValueKey('account-sheet'),
                decoration: elevatedCardDecoration(hw, radius: 24),
                padding: const EdgeInsets.fromLTRB(20, 24, 20, 18),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 56,
                      height: 56,
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          colors: [hw.blue, hw.turquoise],
                        ),
                        borderRadius: BorderRadius.circular(18),
                      ),
                      child: const Icon(
                        Icons.thermostat_rounded,
                        color: Colors.white,
                        size: 30,
                      ),
                    ),
                    const SizedBox(height: 12),
                    Text(
                      'HeatWatch',
                      style: Theme.of(context).textTheme.titleLarge?.copyWith(
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      title,
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      subtitle,
                      textAlign: TextAlign.center,
                      style: TextStyle(color: hw.muted, fontSize: 13),
                    ),
                    const SizedBox(height: 20),
                    child,
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _StatusBanner extends StatelessWidget {
  const _StatusBanner({super.key, required this.text, required this.isError});

  final String text;
  final bool isError;

  @override
  Widget build(BuildContext context) {
    final color = isError
        ? Theme.of(context).colorScheme.error
        : HeatWatchColors.of(context).turquoise;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.14),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withValues(alpha: 0.35)),
      ),
      child: Text(
        text,
        style: TextStyle(color: color, fontSize: 13, height: 1.35),
      ),
    );
  }
}
