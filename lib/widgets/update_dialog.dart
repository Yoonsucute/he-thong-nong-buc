import 'dart:async';

import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../services/api_service.dart';
import '../services/app_updater.dart';
import '../theme/app_theme.dart';

/// Bọc toàn bộ app: mở app là hỏi máy chủ có bản mới không, trước mọi màn hình
/// khác. Có bản mới thì chỉ hiện màn hình cập nhật, cập nhật xong mới dùng tiếp.
/// Không hỏi được máy chủ (mất mạng) thì vào app bình thường.
class UpdateGate extends StatefulWidget {
  const UpdateGate({
    super.key,
    required this.api,
    required this.child,
    this.check,
  });

  /// Đang dẫn đường: chưa chặn màn hình, chờ lần mở app sau.
  static bool paused = false;

  final ApiService api;
  final Widget child;

  /// Test truyền bản giả.
  final Future<({InstalledAppVersion current, AppReleaseInfo? update})>
  Function()?
  check;

  @override
  State<UpdateGate> createState() => _UpdateGateState();
}

class _UpdateGateState extends State<UpdateGate> with WidgetsBindingObserver {
  bool _entered = false, _checking = false;
  DateTime? _checkedAt;
  ({InstalledAppVersion current, AppReleaseInfo release})? _update;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    unawaited(_check());
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    // Android giữ app chạy ngầm nhiều ngày: quay lại app thì hỏi lại.
    final at = _checkedAt;
    if (state == AppLifecycleState.resumed &&
        at != null &&
        DateTime.now().difference(at) > const Duration(minutes: 5)) {
      unawaited(_check());
    }
  }

  Future<void> _check() async {
    if (_checking || _update != null || UpdateGate.paused) return;
    _checking = true;
    try {
      final result =
          await (widget.check ?? () => AppUpdater.check(widget.api))();
      if (!mounted) return;
      final release = result.update;
      if (release != null && !UpdateGate.paused) {
        FocusManager.instance.primaryFocus?.unfocus();
        setState(() => _update = (current: result.current, release: release));
      } else {
        _enter();
      }
    } catch (_) {
      if (mounted) _enter();
    } finally {
      _checking = false;
      _checkedAt = DateTime.now();
    }
  }

  void _enter() {
    if (!_entered) setState(() => _entered = true);
  }

  @override
  Widget build(BuildContext context) {
    final update = _update;
    return Stack(
      fit: StackFit.expand,
      children: [
        if (_entered)
          widget.child
        else if (update == null)
          const Scaffold(
            key: ValueKey('update-checking'),
            body: Center(child: CircularProgressIndicator()),
          ),
        if (update != null)
          AppUpdateScreen(
            api: widget.api,
            current: update.current,
            release: update.release,
          ),
      ],
    );
  }
}

/// Màn hình bắt buộc cập nhật: phiên bản cũ -> mới, nội dung mới, tiến độ tải và
/// tự mở trình cài đặt đè (không cần gỡ app). Không có nút bỏ qua.
class AppUpdateScreen extends StatefulWidget {
  const AppUpdateScreen({
    super.key,
    required this.api,
    required this.current,
    required this.release,
    this.onDownload,
    this.onInstall,
  });

  final ApiService api;
  final InstalledAppVersion current;
  final AppReleaseInfo release;
  final Future<String> Function(
    void Function(int received, int total) onProgress,
  )?
  onDownload;
  final Future<InstallResult> Function(String path, String sha256)? onInstall;

  @override
  State<AppUpdateScreen> createState() => _AppUpdateScreenState();
}

enum _UpdatePhase { ready, downloading, readyToInstall, error }

class _AppUpdateScreenState extends State<AppUpdateScreen> {
  _UpdatePhase _phase = _UpdatePhase.ready;
  int _received = 0;
  int _total = 0;
  String? _downloadedPath;
  String? _message;

  /// Tệp đã tải cài không được: lần sau tải lại từ đầu.
  bool _badFile = false;

  Future<void> _startDownloadAndInstall() async {
    setState(() {
      _phase = _UpdatePhase.downloading;
      _received = 0;
      _total = widget.release.sizeBytes;
      _message = null;
    });
    try {
      final path = widget.onDownload != null
          ? await widget.onDownload!(_onProgress)
          : await AppUpdater.download(
              widget.api,
              widget.release,
              onProgress: _onProgress,
              fresh: _badFile,
            );
      _badFile = false;
      if (!mounted) return;
      _downloadedPath = path;
      await _triggerInstall();
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _phase = _UpdatePhase.error;
        _message = 'Chưa tải được bản cập nhật. Kiểm tra mạng rồi bấm Thử lại.';
      });
    }
  }

  void _onProgress(int received, int total) {
    if (!mounted) return;
    // Mỗi gói mạng chỉ vài KB: vẽ lại khi tăng được 0,5% là đủ mượt.
    if (total > 0 && received < total) {
      if ((received - _received).abs() * 200 < total) return;
    }
    setState(() {
      _received = received;
      if (total > 0) _total = total;
    });
  }

  Future<void> _triggerInstall() async {
    final path = _downloadedPath;
    if (path == null) return;
    final res = widget.onInstall != null
        ? await widget.onInstall!(path, widget.release.sha256)
        : await AppUpdater.installApk(path, widget.release.sha256);
    if (!mounted) return;
    if (res.launched) {
      setState(() {
        _phase = _UpdatePhase.readyToInstall;
        _message =
            'Đã mở trình cài đặt Android. Chọn "Cập nhật" để nâng cấp mà vẫn giữ nguyên dữ liệu.';
      });
    } else if (res.needsPermission) {
      setState(() {
        _phase = _UpdatePhase.readyToInstall;
        _message = res.message.isNotEmpty
            ? res.message
            : 'Hãy cho phép HeatWatch cài đặt ứng dụng, sau đó quay lại bấm "Cài đặt ngay".';
      });
    } else {
      _badFile = true;
      setState(() {
        _phase = _UpdatePhase.error;
        _message = res.message.isNotEmpty
            ? res.message
            : 'Cài đặt không thành công.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    final progress = _total > 0 ? (_received / _total).clamp(0.0, 1.0) : null;
    final pct = progress != null ? (progress * 100).round() : 0;
    final recMb = (_received / (1024 * 1024)).toStringAsFixed(1);
    final totMb = (_total / (1024 * 1024)).toStringAsFixed(1);

    return Scaffold(
      key: const ValueKey('app-update-screen'),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Center(
                    child: Container(
                      width: 84,
                      height: 84,
                      decoration: BoxDecoration(
                        color: hw.blue.withValues(alpha: 0.14),
                        shape: BoxShape.circle,
                      ),
                      child: Icon(
                        Icons.system_update_rounded,
                        color: hw.blue,
                        size: 44,
                      ),
                    ),
                  ),
                  const SizedBox(height: 18),
                  Text(
                    s.isVi ? 'Đã có bản cập nhật mới' : 'New update available',
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.headlineSmall,
                  ),
                  const SizedBox(height: 8),
                  Text(
                    s.isVi
                        ? 'Hãy cập nhật để tiếp tục dùng HeatWatch. Dữ liệu và tài khoản của bạn được giữ nguyên.'
                        : 'Update to keep using HeatWatch. Your data and account are kept.',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: 13.5,
                      color: hw.muted,
                      height: 1.4,
                    ),
                  ),
                  const SizedBox(height: 18),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 12,
                      vertical: 8,
                    ),
                    decoration: BoxDecoration(
                      color: hw.subtleSurface,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: hw.cardBorder),
                    ),
                    child: Wrap(
                      alignment: WrapAlignment.center,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        Text(
                          widget.current.label,
                          style: TextStyle(fontSize: 12.5, color: hw.muted),
                        ),
                        const Padding(
                          padding: EdgeInsets.symmetric(horizontal: 6),
                          child: Icon(Icons.arrow_forward_rounded, size: 15),
                        ),
                        Text(
                          'v${widget.release.version} (${widget.release.build})',
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w800,
                            color: hw.blue,
                          ),
                        ),
                        if (widget.release.sizeLabel.isNotEmpty) ...[
                          const SizedBox(width: 8),
                          Text(
                            '· ${widget.release.sizeLabel}',
                            style: TextStyle(fontSize: 12, color: hw.muted),
                          ),
                        ],
                      ],
                    ),
                  ),
                  if (widget.release.changelog.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    Text(
                      s.isVi ? 'Nội dung mới:' : "What's new:",
                      style: TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w700,
                        color: hw.ink,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      widget.release.changelog,
                      style: TextStyle(
                        fontSize: 13,
                        color: hw.muted,
                        height: 1.35,
                      ),
                    ),
                  ],
                  if (_phase == _UpdatePhase.downloading) ...[
                    const SizedBox(height: 14),
                    LinearProgressIndicator(
                      key: const ValueKey('app-update-progress'),
                      value: progress,
                      minHeight: 7,
                      borderRadius: BorderRadius.circular(999),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      _total > 0
                          ? (s.isVi
                                ? 'Đang tải xuống… $pct% ($recMb / $totMb MB)'
                                : 'Downloading… $pct% ($recMb / $totMb MB)')
                          : (s.isVi
                                ? 'Đang tải xuống… ($recMb MB)'
                                : 'Downloading… ($recMb MB)'),
                      textAlign: TextAlign.center,
                      style: TextStyle(fontSize: 12, color: hw.muted),
                    ),
                  ],
                  if (_message != null) ...[
                    const SizedBox(height: 12),
                    Text(
                      _message!,
                      style: TextStyle(
                        fontSize: 12.5,
                        color: _phase == _UpdatePhase.error
                            ? hw.danger
                            : hw.ink,
                      ),
                    ),
                  ],
                  const SizedBox(height: 20),
                  if (_phase == _UpdatePhase.ready ||
                      _phase == _UpdatePhase.error)
                    FilledButton.icon(
                      key: const ValueKey('app-update-start'),
                      onPressed: _startDownloadAndInstall,
                      icon: const Icon(Icons.download_rounded, size: 18),
                      label: Text(
                        _phase == _UpdatePhase.error
                            ? (s.isVi ? 'Thử lại' : 'Retry')
                            : (s.isVi ? 'Cập nhật ngay' : 'Update now'),
                      ),
                    )
                  else if (_phase == _UpdatePhase.readyToInstall)
                    FilledButton.icon(
                      key: const ValueKey('app-update-install'),
                      onPressed: _triggerInstall,
                      icon: const Icon(Icons.install_mobile_rounded, size: 18),
                      label: Text(s.isVi ? 'Cài đặt ngay' : 'Install now'),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
