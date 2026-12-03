import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../services/api_service.dart';
import '../services/auth_controller.dart';
import '../theme/app_theme.dart';
import '../widgets/dashboard_widgets.dart';

class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key});

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  bool _isRegister = false;
  bool _obscurePassword = true;
  bool _obscureConfirm = true;
  String? _error;
  bool _submitting = false;

  final _nameCtrl = TextEditingController();
  final _birthYearCtrl = TextEditingController();
  final _emailCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();
  final _confirmCtrl = TextEditingController();

  @override
  void dispose() {
    _nameCtrl.dispose();
    _birthYearCtrl.dispose();
    _emailCtrl.dispose();
    _passwordCtrl.dispose();
    _confirmCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit(AppStrings s) async {
    final auth = AuthScope.maybeOf(context);
    if (auth == null || _submitting) return;
    setState(() {
      _submitting = true;
      _error = null;
    });
    String? err;
    if (_isRegister) {
      err = await auth.register(
        displayName: _nameCtrl.text,
        email: _emailCtrl.text,
        password: _passwordCtrl.text,
        confirmPassword: _confirmCtrl.text,
        birthYear: int.tryParse(_birthYearCtrl.text.trim()),
        isVi: s.isVi,
      );
    } else {
      err = await auth.login(_emailCtrl.text, _passwordCtrl.text, isVi: s.isVi);
    }
    if (mounted) {
      setState(() {
        _submitting = false;
        _error = err;
      });
    }
  }

  static String _maskAccount(String value) {
    final at = value.indexOf('@');
    if (at <= 0) return value;
    final name = value.substring(0, at);
    final keep = name.length <= 2 ? 1 : 2;
    return '${name.substring(0, keep)}***${value.substring(at)}';
  }

  void _openForgotPasswordDialog(AppStrings s) {
    final auth = AuthScope.maybeOf(context);
    if (auth == null) return;
    final emailCtrl = TextEditingController(text: _emailCtrl.text.trim());
    final otpCtrl = TextEditingController();
    final newPassCtrl = TextEditingController();
    final confirmCtrl = TextEditingController();
    // 0 = nhap email, 1 = nhap ma OTP, 2 = dat mat khau moi
    int step = 0;
    String? errorText;
    String? infoText;
    bool obscureNew = true;
    bool busy = false;
    String resetToken = '';
    final api = auth.api;

    showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setModalState) {
          final hw = HeatWatchColors.of(context);
          final titles = s.isVi
              ? ['Quên mật khẩu', 'Nhập mã OTP', 'Đặt mật khẩu mới']
              : ['Forgot password', 'Enter OTP code', 'Set new password'];

          Future<void> sendOtp({bool resend = false}) async {
            if (busy) return;
            final email = emailCtrl.text.trim();
            if (email.isEmpty) {
              setModalState(() {
                errorText = s.isVi
                    ? 'Vui lòng nhập email đã đăng ký.'
                    : 'Please enter your registered email.';
              });
              return;
            }
            setModalState(() {
              busy = true;
              errorText = null;
              infoText = null;
            });
            String? failure;
            try {
              await api.sendPasswordOtp(email);
            } on ApiException catch (e) {
              failure = e.message;
            }
            if (!dialogContext.mounted) return;
            setModalState(() {
              busy = false;
              if (failure != null) {
                errorText = failure;
                return;
              }
              otpCtrl.clear();
              step = 1;
              infoText = resend
                  ? (s.isVi
                        ? 'Đã gửi lại mã OTP mới.'
                        : 'A new code has been sent.')
                  : null;
            });
          }

          Future<void> verifyOtp() async {
            if (busy) return;
            final code = otpCtrl.text.trim();
            if (code.length != 6) {
              setModalState(
                () => errorText = s.isVi
                    ? 'Vui lòng nhập đủ 6 số của mã OTP.'
                    : 'Please enter all 6 digits.',
              );
              return;
            }
            setModalState(() {
              busy = true;
              errorText = null;
              infoText = null;
            });
            String? failure;
            try {
              resetToken = await api.verifyPasswordOtp(emailCtrl.text, code);
            } on ApiException catch (e) {
              failure = e.message;
            }
            if (!dialogContext.mounted) return;
            setModalState(() {
              busy = false;
              if (failure != null) {
                errorText = failure;
                return;
              }
              step = 2;
            });
          }

          Future<void> resetPassword() async {
            if (busy) return;
            setModalState(() {
              busy = true;
              errorText = null;
            });
            final err = await auth.resetPassword(
              email: emailCtrl.text,
              resetToken: resetToken,
              newPassword: newPassCtrl.text,
              confirmPassword: confirmCtrl.text,
              isVi: s.isVi,
            );
            if (!dialogContext.mounted || !mounted) return;
            if (err != null) {
              setModalState(() {
                busy = false;
                errorText = err;
              });
              return;
            }
            setState(() {
              _emailCtrl.text = emailCtrl.text.trim();
              _passwordCtrl.clear();
              _error = null;
            });
            Navigator.of(dialogContext).pop();
            ScaffoldMessenger.of(this.context).showSnackBar(
              SnackBar(
                content: Text(
                  s.isVi
                      ? 'Đặt lại mật khẩu thành công. Vui lòng đăng nhập bằng mật khẩu mới.'
                      : 'Password reset successfully. Please sign in.',
                ),
              ),
            );
          }

          final children = <Widget>[
            Row(
              children: [
                for (int i = 0; i < 3; i++) ...[
                  Expanded(
                    child: Container(
                      height: 4,
                      decoration: BoxDecoration(
                        color: i <= step
                            ? hw.blue
                            : hw.blue.withValues(alpha: 0.18),
                        borderRadius: BorderRadius.circular(4),
                      ),
                    ),
                  ),
                  if (i < 2) const SizedBox(width: 6),
                ],
              ],
            ),
            const SizedBox(height: 14),
          ];

          if (step == 0) {
            children.addAll([
              Text(
                s.isVi
                    ? 'Nhập email đã đăng ký. Chúng tôi sẽ gửi mã xác nhận (OTP) gồm 6 số vào hộp thư của bạn.'
                    : 'Enter your registered email. We will send a 6-digit verification code to your inbox.',
                style: const TextStyle(fontSize: 13),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: emailCtrl,
                autofocus: emailCtrl.text.isEmpty,
                keyboardType: TextInputType.emailAddress,
                onSubmitted: (_) => sendOtp(),
                decoration: InputDecoration(
                  labelText: 'Email',
                  prefixIcon: const Icon(Icons.alternate_email),
                ),
              ),
            ]);
          } else if (step == 1) {
            final masked = _maskAccount(emailCtrl.text.trim());
            children.addAll([
              Text(
                s.isVi
                    ? 'Mã OTP đã được gửi tới $masked. Nhập 6 số để tiếp tục.'
                    : 'A code was sent to $masked. Enter the 6 digits to continue.',
                style: const TextStyle(fontSize: 13),
              ),
              const SizedBox(height: 14),
              TextField(
                controller: otpCtrl,
                autofocus: true,
                maxLength: 6,
                keyboardType: TextInputType.number,
                textAlign: TextAlign.center,
                onChanged: (_) {
                  if (errorText != null) setModalState(() => errorText = null);
                },
                onSubmitted: (_) => verifyOtp(),
                style: const TextStyle(
                  fontSize: 26,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 12,
                ),
                decoration: InputDecoration(
                  hintText: '••••••',
                  counterText: '',
                  labelText: s.isVi ? 'Mã OTP' : 'OTP code',
                ),
              ),
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: hw.blue.withValues(alpha: 0.08),
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Text(
                  s.isVi
                      ? 'Mở hộp thư Gmail để lấy mã (xem cả mục Spam/Quảng cáo). Mã có hiệu lực 5 phút.'
                      : 'Check your inbox (and Spam). The code is valid for 5 minutes.',
                  style: TextStyle(
                    fontSize: 12,
                    color: hw.blue,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
              Row(
                children: [
                  TextButton(
                    onPressed: busy
                        ? null
                        : () => setModalState(() {
                            step = 0;
                            errorText = null;
                            infoText = null;
                          }),
                    child: Text(s.isVi ? 'Đổi email' : 'Change email'),
                  ),
                  const Spacer(),
                  TextButton.icon(
                    onPressed: busy ? null : () => sendOtp(resend: true),
                    icon: const Icon(Icons.refresh, size: 18),
                    label: Text(s.isVi ? 'Gửi lại mã' : 'Resend'),
                  ),
                ],
              ),
            ]);
          } else {
            children.addAll([
              Text(
                s.isVi
                    ? 'Mã OTP hợp lệ. Nhập mật khẩu mới cho tài khoản (ít nhất 6 ký tự).'
                    : 'Code verified. Enter a new password (at least 6 characters).',
                style: const TextStyle(fontSize: 13),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: newPassCtrl,
                autofocus: true,
                obscureText: obscureNew,
                decoration: InputDecoration(
                  labelText: s.isVi ? 'Mật khẩu mới' : 'New password',
                  prefixIcon: const Icon(Icons.lock_outline),
                  suffixIcon: IconButton(
                    onPressed: () =>
                        setModalState(() => obscureNew = !obscureNew),
                    icon: Icon(
                      obscureNew
                          ? Icons.visibility_outlined
                          : Icons.visibility_off_outlined,
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: confirmCtrl,
                obscureText: obscureNew,
                onSubmitted: (_) => resetPassword(),
                decoration: InputDecoration(
                  labelText: s.isVi
                      ? 'Xác nhận mật khẩu mới'
                      : 'Confirm new password',
                  prefixIcon: const Icon(Icons.check_circle_outline),
                ),
              ),
            ]);
          }

          if (infoText != null) {
            children.addAll([
              const SizedBox(height: 6),
              Text(
                infoText!,
                style: const TextStyle(
                  color: Color(0xFF16A34A),
                  fontSize: 12.5,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ]);
          }
          if (errorText != null) {
            children.addAll([
              const SizedBox(height: 8),
              Text(
                errorText!,
                style: const TextStyle(
                  color: Color(0xFFDC2626),
                  fontSize: 12.5,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ]);
          }

          return AlertDialog(
            title: Text(titles[step]),
            content: SizedBox(
              width: 360,
              child: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: children,
                ),
              ),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(dialogContext).pop(),
                child: Text(s.cancel),
              ),
              FilledButton(
                onPressed: busy
                    ? null
                    : step == 0
                    ? () => sendOtp()
                    : step == 1
                    ? verifyOtp
                    : resetPassword,
                child: busy
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2.2),
                      )
                    : Text(
                        step == 0
                            ? (s.isVi ? 'Gửi mã OTP' : 'Send OTP')
                            : step == 1
                            ? (s.isVi ? 'Xác nhận mã' : 'Verify code')
                            : (s.isVi ? 'Đặt lại mật khẩu' : 'Reset password'),
                      ),
              ),
            ],
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final s = AppStrings.of(context);
    final settings = AppScope.maybeOf(context);
    final auth = AuthScope.maybeOf(context);

    return Scaffold(
      body: Container(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: isDark
                ? const [
                    Color(0xFF07111F),
                    Color(0xFF0E1D34),
                    Color(0xFF0A2431),
                  ]
                : const [
                    Color(0xFFEFF6FF),
                    Color(0xFFF8FAFC),
                    Color(0xFFECFEFF),
                  ],
          ),
        ),
        child: SafeArea(
          child: Column(
            children: [
              // Thanh công cụ trên cùng (Đổi ngôn ngữ & Sáng/Tối)
              Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 8,
                ),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.end,
                  children: [
                    TextButton(
                      onPressed: settings?.toggleLanguage,
                      child: Text(
                        s.isVi ? 'VI' : 'EN',
                        style: TextStyle(
                          fontWeight: FontWeight.w800,
                          color: hw.blue,
                        ),
                      ),
                    ),
                    IconButton(
                      tooltip: s.themeModeTooltip,
                      onPressed: settings?.cycleThemeMode,
                      icon: Icon(
                        isDark
                            ? Icons.light_mode_outlined
                            : Icons.dark_mode_outlined,
                        color: hw.ink,
                      ),
                    ),
                  ],
                ),
              ),
              Expanded(
                child: Center(
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 440),
                      child: Container(
                        decoration: elevatedCardDecoration(hw, radius: 24),
                        padding: const EdgeInsets.all(24),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            // Logo & tiêu đề
                            Center(
                              child: Container(
                                width: 60,
                                height: 60,
                                decoration: BoxDecoration(
                                  gradient: LinearGradient(
                                    colors: [hw.blue, hw.turquoise],
                                  ),
                                  borderRadius: BorderRadius.circular(18),
                                ),
                                child: const Icon(
                                  Icons.wb_sunny_rounded,
                                  color: Colors.white,
                                  size: 32,
                                ),
                              ),
                            ),
                            const SizedBox(height: 14),
                            Text(
                              'HeatWatch',
                              textAlign: TextAlign.center,
                              style: Theme.of(context).textTheme.headlineSmall
                                  ?.copyWith(fontWeight: FontWeight.w800),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              s.isVi
                                  ? 'Giám sát, Cảnh báo & Dự báo Nóng bức IoT'
                                  : 'IoT Heat Index Monitoring & Forecast',
                              textAlign: TextAlign.center,
                              style: TextStyle(fontSize: 13, color: hw.muted),
                            ),
                            const SizedBox(height: 20),

                            // Thanh chuyển đổi Đăng nhập / Đăng ký
                            Container(
                              padding: const EdgeInsets.all(4),
                              decoration: BoxDecoration(
                                color: hw.subtleSurface,
                                borderRadius: BorderRadius.circular(13),
                                border: Border.all(color: hw.cardBorder),
                              ),
                              child: Row(
                                children: [
                                  _modeTab(
                                    hw,
                                    label: s.isVi ? 'Đăng nhập' : 'Sign In',
                                    selected: !_isRegister,
                                    onTap: () => setState(() {
                                      _isRegister = false;
                                      _error = null;
                                    }),
                                  ),
                                  _modeTab(
                                    hw,
                                    label: s.isVi ? 'Đăng ký' : 'Sign Up',
                                    selected: _isRegister,
                                    onTap: () => setState(() {
                                      _isRegister = true;
                                      _error = null;
                                    }),
                                  ),
                                ],
                              ),
                            ),
                            const SizedBox(height: 18),

                            if (_isRegister) ...[
                              TextField(
                                controller: _nameCtrl,
                                textInputAction: TextInputAction.next,
                                decoration: InputDecoration(
                                  labelText: s.isVi ? 'Họ và tên' : 'Full name',
                                  prefixIcon: const Icon(Icons.person_outline),
                                ),
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _birthYearCtrl,
                                keyboardType: TextInputType.number,
                                maxLength: 4,
                                textInputAction: TextInputAction.next,
                                decoration: InputDecoration(
                                  labelText: s.isVi
                                      ? 'Năm sinh (ví dụ 1999)'
                                      : 'Birth year (e.g. 1999)',
                                  helperText: s.isVi
                                      ? 'Dùng để cảnh báo nắng nóng, tia UV theo độ tuổi'
                                      : 'Used for age-based heat & UV alerts',
                                  counterText: '',
                                  prefixIcon: const Icon(Icons.cake_outlined),
                                ),
                              ),
                              const SizedBox(height: 12),
                            ],

                            TextField(
                              controller: _emailCtrl,
                              keyboardType: TextInputType.emailAddress,
                              textInputAction: TextInputAction.next,
                              decoration: InputDecoration(
                                labelText: 'Email',
                                prefixIcon: const Icon(Icons.alternate_email),
                              ),
                            ),
                            const SizedBox(height: 12),

                            TextField(
                              controller: _passwordCtrl,
                              obscureText: _obscurePassword,
                              textInputAction: _isRegister
                                  ? TextInputAction.next
                                  : TextInputAction.done,
                              onSubmitted: (_) {
                                if (!_isRegister) _submit(s);
                              },
                              decoration: InputDecoration(
                                labelText: s.isVi ? 'Mật khẩu' : 'Password',
                                prefixIcon: const Icon(Icons.lock_outline),
                                suffixIcon: IconButton(
                                  onPressed: () => setState(
                                    () => _obscurePassword = !_obscurePassword,
                                  ),
                                  icon: Icon(
                                    _obscurePassword
                                        ? Icons.visibility_outlined
                                        : Icons.visibility_off_outlined,
                                  ),
                                ),
                              ),
                            ),

                            if (!_isRegister)
                              Align(
                                alignment: Alignment.centerRight,
                                child: TextButton(
                                  onPressed: () => _openForgotPasswordDialog(s),
                                  style: TextButton.styleFrom(
                                    padding: const EdgeInsets.symmetric(
                                      horizontal: 4,
                                      vertical: 4,
                                    ),
                                  ),
                                  child: Text(
                                    s.isVi
                                        ? 'Quên mật khẩu?'
                                        : 'Forgot password?',
                                    style: TextStyle(
                                      fontSize: 12.5,
                                      fontWeight: FontWeight.w700,
                                      color: hw.blue,
                                    ),
                                  ),
                                ),
                              ),

                            if (_isRegister) ...[
                              const SizedBox(height: 12),
                              TextField(
                                controller: _confirmCtrl,
                                obscureText: _obscureConfirm,
                                textInputAction: TextInputAction.done,
                                onSubmitted: (_) => _submit(s),
                                decoration: InputDecoration(
                                  labelText: s.isVi
                                      ? 'Xác nhận mật khẩu'
                                      : 'Confirm password',
                                  prefixIcon: const Icon(
                                    Icons.check_circle_outline,
                                  ),
                                  suffixIcon: IconButton(
                                    onPressed: () => setState(
                                      () => _obscureConfirm = !_obscureConfirm,
                                    ),
                                    icon: Icon(
                                      _obscureConfirm
                                          ? Icons.visibility_outlined
                                          : Icons.visibility_off_outlined,
                                    ),
                                  ),
                                ),
                              ),
                            ],

                            if ((_error ?? auth?.restoreError) != null) ...[
                              const SizedBox(height: 12),
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 12,
                                  vertical: 9,
                                ),
                                decoration: BoxDecoration(
                                  color: const Color(
                                    0xFFDC2626,
                                  ).withValues(alpha: 0.12),
                                  borderRadius: BorderRadius.circular(11),
                                  border: Border.all(
                                    color: const Color(
                                      0xFFDC2626,
                                    ).withValues(alpha: 0.35),
                                  ),
                                ),
                                child: Text(
                                  (_error ?? auth?.restoreError)!,
                                  style: const TextStyle(
                                    color: Color(0xFFDC2626),
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                              ),
                            ],

                            const SizedBox(height: 18),
                            SizedBox(
                              height: 48,
                              child: FilledButton(
                                onPressed: _submitting
                                    ? null
                                    : () => _submit(s),
                                child: _submitting
                                    ? const SizedBox(
                                        width: 20,
                                        height: 20,
                                        child: CircularProgressIndicator(
                                          strokeWidth: 2.4,
                                        ),
                                      )
                                    : Text(
                                        _isRegister
                                            ? (s.isVi
                                                  ? 'Tạo tài khoản & Đăng nhập'
                                                  : 'Create Account & Sign In')
                                            : (s.isVi
                                                  ? 'Đăng nhập'
                                                  : 'Sign In'),
                                        style: const TextStyle(
                                          fontSize: 15,
                                          fontWeight: FontWeight.w800,
                                        ),
                                      ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _modeTab(
    HeatWatchColors hw, {
    required String label,
    required bool selected,
    required VoidCallback onTap,
  }) => Expanded(
    child: InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 180),
        padding: const EdgeInsets.symmetric(vertical: 10),
        decoration: BoxDecoration(
          gradient: selected
              ? LinearGradient(colors: [hw.blue, hw.turquoise])
              : null,
          borderRadius: BorderRadius.circular(10),
        ),
        child: Text(
          label,
          textAlign: TextAlign.center,
          style: TextStyle(
            fontSize: 13.5,
            fontWeight: FontWeight.w700,
            color: selected ? Colors.white : hw.ink,
          ),
        ),
      ),
    ),
  );
}
