import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../services/api_service.dart';
import '../services/app_updater.dart';
import '../theme/app_theme.dart';

/// Hộp thoại cập nhật ứng dụng kiểu "Cập nhật hệ thống" trên điện thoại:
/// hiện phiên bản cũ -> mới, ghi chú thay đổi, thanh tiến độ tải % và
/// tự bật trình cài đặt đè (không cần gỡ app).
Future<void> showAppUpdateDialog(
  BuildContext context, {
  required ApiService api,
  required InstalledAppVersion current,
  required AppReleaseInfo release,
  Future<String> Function(void Function(int received, int total) onProgress)?
      onDownload,
  Future<InstallResult> Function(String path, String sha256)? onInstall,
}) {
  return showDialog<void>(
    context: context,
    barrierDismissible: !release.mandatory,
    builder: (_) => AppUpdateDialog(
      api: api,
      current: current,
      release: release,
      onDownload: onDownload,
      onInstall: onInstall,
    ),
  );
}

class AppUpdateDialog extends StatefulWidget {
  const AppUpdateDialog({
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
  )? onDownload;
  final Future<InstallResult> Function(String path, String sha256)? onInstall;

  @override
  State<AppUpdateDialog> createState() => _AppUpdateDialogState();
}

enum _UpdatePhase { ready, downloading, readyToInstall, error }

class _AppUpdateDialogState extends State<AppUpdateDialog> {
  _UpdatePhase _phase = _UpdatePhase.ready;
  int _received = 0;
  int _total = 0;
  String? _downloadedPath;
  String? _message;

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
            );
      if (!mounted) return;
      _downloadedPath = path;
      await _triggerInstall();
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _phase = _UpdatePhase.error;
        _message = 'Tải bản cập nhật thất bại: $err';
      });
    }
  }

  void _onProgress(int received, int total) {
    if (!mounted) return;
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
      setState(() {
        _phase = _UpdatePhase.error;
        _message = res.message.isNotEmpty ? res.message : 'Cài đặt không thành công.';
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

    return AlertDialog(
      key: const ValueKey('app-update-dialog'),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(22)),
      icon: Container(
        width: 52,
        height: 52,
        decoration: BoxDecoration(
          color: hw.blue.withValues(alpha: 0.14),
          shape: BoxShape.circle,
        ),
        child: Icon(Icons.system_update_rounded, color: hw.blue, size: 28),
      ),
      title: Text(
        s.isVi ? 'Đã có bản cập nhật mới' : 'New update available',
        textAlign: TextAlign.center,
      ),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            decoration: BoxDecoration(
              color: hw.subtleSurface,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: hw.cardBorder),
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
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
              style: TextStyle(fontSize: 13, color: hw.muted, height: 1.35),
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
                color: _phase == _UpdatePhase.error ? hw.danger : hw.ink,
              ),
            ),
          ],
        ],
      ),
      actions: [
        if (!widget.release.mandatory && _phase != _UpdatePhase.downloading)
          TextButton(
            key: const ValueKey('app-update-later'),
            onPressed: () => Navigator.of(context).pop(),
            child: Text(s.isVi ? 'Để sau' : 'Later'),
          ),
        if (_phase == _UpdatePhase.ready || _phase == _UpdatePhase.error)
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
    );
  }
}
