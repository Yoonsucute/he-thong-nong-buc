import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../models/rain_route.dart';
import '../services/navigation.dart';
import 'navigation_banner.dart';

/// Giao diện dẫn đường toàn màn hình kiểu Google Maps đồng bộ với HeatWatch:
/// - Trên cùng: thẻ chỉ hướng màu xanh lục đậm + thẻ phụ "Sau đó ↱" + mức nóng.
/// - Phải: nút loa (tắt/bật giọng đọc) và nút tìm đường khác.
/// - Góc trái dưới: nút "Định tâm lại" (Re-center).
/// - Dưới cùng: thanh đen bo góc với nút thoát (×), ETA nổi bật (VD: 14 phút),
///   quãng đường + giờ đến dự kiến (VD: 8,5 km • 02:30) và nút đổi tuyến.
class ActiveNavigationOverlay extends StatelessWidget {
  const ActiveNavigationOverlay({
    super.key,
    required this.map,
    required this.destination,
    required this.update,
    required this.rerouting,
    required this.muted,
    required this.onToggleMute,
    required this.onRecenter,
    required this.onStop,
    required this.onReroute,
    this.fallbackRoute,
    this.now,
  });

  final Widget map;
  final String destination;
  final NavUpdate? update;
  final bool rerouting;
  final bool muted;
  final VoidCallback onToggleMute;
  final VoidCallback onRecenter;
  final VoidCallback onStop;
  final VoidCallback onReroute;
  final RainRoute? fallbackRoute;

  /// Cho phép truyền giờ cố định trong test.
  final DateTime? now;

  static String formatArrivalClock(DateTime base, double remainingSeconds) {
    final arrival = base.add(
      Duration(seconds: math.max(60, remainingSeconds.round())),
    );
    final hh = arrival.hour.toString().padLeft(2, '0');
    final mm = arrival.minute.toString().padLeft(2, '0');
    return '$hh:$mm';
  }

  static String formatEta(double remainingSeconds, bool isVi) {
    final mins = math.max(1, (remainingSeconds / 60).round());
    if (mins < 60) return isVi ? '$mins phút' : '$mins min';
    final h = mins ~/ 60;
    final m = mins % 60;
    if (m == 0) return isVi ? '$h giờ' : '${h}h';
    return isVi ? '$h g $m p' : '${h}h ${m}m';
  }

  static String formatDistance(double remainingM, bool isVi) {
    if (remainingM < 1000) {
      final rounded = math.max(10, (remainingM / 10).round() * 10);
      return '$rounded m';
    }
    final km = (remainingM / 1000).toStringAsFixed(1);
    return isVi ? '${km.replaceAll('.', ',')} km' : '$km km';
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final status = update?.status;
    final warn =
        rerouting ||
        status == NavStatus.offRoute ||
        status == NavStatus.wrongWay;
    final step = update?.nextStep;
    final following = update?.followingStep;
    final headline = rerouting
        ? s.navRerouting
        : switch (status) {
            null => s.navWaitingGps,
            NavStatus.offRoute => s.navOffRoute,
            NavStatus.wrongWay => s.navWrongWay,
            NavStatus.weakSignal => s.navWeakGps,
            NavStatus.arrived => s.navArrivedAt(destination),
            NavStatus.onRoute =>
              step == null
                  ? s.navKeepGoing
                  : (s.isVi || step.textEn.isEmpty ? step.text : step.textEn),
          };

    final remainingM =
        update?.remainingM ?? ((fallbackRoute?.distanceKm ?? 0) * 1000);
    final remainingSec =
        update?.remainingSeconds ?? (fallbackRoute?.durationSeconds ?? 0);
    final etaText = formatEta(remainingSec, s.isVi);
    final distText = formatDistance(remainingM, s.isVi);
    final arrivalClock = formatArrivalClock(now ?? DateTime.now(), remainingSec);

    final bannerColor = warn
        ? const Color(0xFFB45309)
        : const Color(0xFF145C4E);
    final thenColor = warn
        ? const Color(0xFF92400E)
        : const Color(0xFF0E4238);
    final heatAhead = update?.heatAhead;

    return Stack(
      key: const ValueKey('active-navigation-overlay'),
      fit: StackFit.expand,
      children: [
        Positioned.fill(child: map),
        // Thẻ chỉ hướng trên cùng + thẻ phụ "Sau đó"
        Positioned(
          top: 10,
          left: 12,
          right: 12,
          child: SafeArea(
            bottom: false,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  key: const ValueKey('navigation-banner'),
                  padding: const EdgeInsets.fromLTRB(16, 14, 16, 14),
                  decoration: BoxDecoration(
                    color: bannerColor,
                    borderRadius: BorderRadius.only(
                      topLeft: const Radius.circular(20),
                      topRight: const Radius.circular(20),
                      bottomRight: const Radius.circular(20),
                      bottomLeft: Radius.circular(
                        !warn && following != null ? 4 : 20,
                      ),
                    ),
                    boxShadow: const [
                      BoxShadow(
                        color: Color(0x55000000),
                        blurRadius: 16,
                        offset: Offset(0, 6),
                      ),
                    ],
                  ),
                  child: Row(
                    children: [
                      Icon(
                        warn
                            ? Icons.warning_amber_rounded
                            : NavigationBanner.iconFor(step),
                        color: Colors.white,
                        size: 38,
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            if (!warn &&
                                status == NavStatus.onRoute &&
                                update?.toNextM != null &&
                                step != null)
                              Text(
                                s.navDistance(update!.toNextM!),
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 22,
                                  fontWeight: FontWeight.w800,
                                  height: 1.1,
                                ),
                              ),
                            Text(
                              headline,
                              key: const ValueKey('navigation-headline'),
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 17,
                                fontWeight: FontWeight.w700,
                                height: 1.25,
                              ),
                            ),
                            if (heatAhead != null && heatAhead >= 32)
                              Padding(
                                padding: const EdgeInsets.only(top: 6),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 8,
                                    vertical: 3,
                                  ),
                                  decoration: BoxDecoration(
                                    color: heatAhead >= 41
                                        ? const Color(0xFFDC2626)
                                        : const Color(0xFFD97706),
                                    borderRadius: BorderRadius.circular(999),
                                  ),
                                  child: Text(
                                    s.isVi
                                        ? 'Nóng phía trước: ${heatAhead.round()}°C'
                                        : 'Heat ahead: ${heatAhead.round()}°C',
                                    style: const TextStyle(
                                      color: Colors.white,
                                      fontSize: 11.5,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ),
                              ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                if (!warn && following != null)
                  Container(
                    key: const ValueKey('nav-then-chip'),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 14,
                      vertical: 8,
                    ),
                    decoration: BoxDecoration(
                      color: thenColor,
                      borderRadius: const BorderRadius.only(
                        bottomLeft: Radius.circular(14),
                        bottomRight: Radius.circular(14),
                      ),
                      boxShadow: const [
                        BoxShadow(
                          color: Color(0x40000000),
                          blurRadius: 10,
                          offset: Offset(0, 4),
                        ),
                      ],
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          s.isVi ? 'Sau đó' : 'Then',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 14,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(width: 6),
                        Icon(
                          NavigationBanner.iconFor(following),
                          color: Colors.white,
                          size: 20,
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ),
        ),
        // Cụm nút tròn nổi bên phải (Loa tắt/bật giọng đọc)
        Positioned(
          right: 14,
          bottom: 114,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              _DarkMapCircleButton(
                key: const ValueKey('nav-mute-toggle'),
                icon: muted
                    ? Icons.volume_off_rounded
                    : Icons.volume_up_rounded,
                tooltip: s.isVi
                    ? (muted ? 'Bật giọng dẫn đường' : 'Tắt giọng dẫn đường')
                    : (muted ? 'Unmute voice' : 'Mute voice'),
                onPressed: onToggleMute,
              ),
            ],
          ),
        ),
        // Nút "Định tâm lại" (Re-center) góc trái dưới
        Positioned(
          left: 14,
          bottom: 114,
          child: Material(
            color: const Color(0xEB0B1220),
            elevation: 6,
            borderRadius: BorderRadius.circular(999),
            child: InkWell(
              key: const ValueKey('nav-recenter'),
              onTap: onRecenter,
              borderRadius: BorderRadius.circular(999),
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 14,
                  vertical: 11,
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(
                      Icons.navigation_rounded,
                      color: Colors.white,
                      size: 18,
                    ),
                    const SizedBox(width: 7),
                    Text(
                      s.isVi ? 'Định tâm lại' : 'Re-center',
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 13.5,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
        // Thanh dẫn đường dưới cùng kiểu Google Maps
        Positioned(
          left: 0,
          right: 0,
          bottom: 0,
          child: Container(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
            decoration: const BoxDecoration(
              color: Color(0xFF0B1220),
              borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
              boxShadow: [
                BoxShadow(
                  color: Color(0x66000000),
                  blurRadius: 18,
                  offset: Offset(0, -4),
                ),
              ],
            ),
            child: SafeArea(
              top: false,
              child: Row(
                children: [
                  _BottomNavAction(
                    key: const ValueKey('nav-stop'),
                    icon: Icons.close_rounded,
                    tooltip: s.navStop,
                    onPressed: onStop,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          etaText,
                          key: const ValueKey('nav-eta'),
                          style: const TextStyle(
                            color: Color(0xFF6EE7B7),
                            fontSize: 26,
                            fontWeight: FontWeight.w800,
                            height: 1.1,
                          ),
                        ),
                        const SizedBox(height: 3),
                        Text(
                          '$distText • $arrivalClock',
                          key: const ValueKey('nav-distance-eta'),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            color: Color(0xFFD1D5DB),
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 12),
                  _BottomNavAction(
                    key: const ValueKey('nav-reroute'),
                    icon: Icons.alt_route_rounded,
                    tooltip: s.navReroute,
                    onPressed: rerouting ? null : onReroute,
                  ),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}

class _DarkMapCircleButton extends StatelessWidget {
  const _DarkMapCircleButton({
    super.key,
    required this.icon,
    required this.tooltip,
    required this.onPressed,
  });

  final IconData icon;
  final String tooltip;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: tooltip,
      child: Material(
        color: const Color(0xEB0B1220),
        shape: const CircleBorder(),
        elevation: 6,
        child: InkWell(
          onTap: onPressed,
          customBorder: const CircleBorder(),
          child: SizedBox(
            width: 48,
            height: 48,
            child: Icon(icon, color: Colors.white, size: 22),
          ),
        ),
      ),
    );
  }
}

class _BottomNavAction extends StatelessWidget {
  const _BottomNavAction({
    super.key,
    required this.icon,
    required this.tooltip,
    required this.onPressed,
  });

  final IconData icon;
  final String tooltip;
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    return Tooltip(
      message: tooltip,
      child: Material(
        color: Colors.transparent,
        shape: const CircleBorder(
          side: BorderSide(color: Color(0xFF475569), width: 1.5),
        ),
        child: InkWell(
          onTap: onPressed,
          customBorder: const CircleBorder(),
          child: SizedBox(
            width: 48,
            height: 48,
            child: Icon(
              icon,
              color: onPressed == null ? const Color(0xFF64748B) : Colors.white,
              size: 24,
            ),
          ),
        ),
      ),
    );
  }
}
