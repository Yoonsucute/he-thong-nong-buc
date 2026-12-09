import 'package:flutter/material.dart';

import '../l10n/app_strings.dart';
import '../models/rain_route.dart';
import '../services/navigation.dart';

/// Thanh dẫn đường: chỗ rẽ tiếp theo, quãng đường còn lại, mưa phía trước,
/// nút tìm đường khác và dừng.
class NavigationBanner extends StatelessWidget {
  const NavigationBanner({
    super.key,
    required this.destination,
    required this.update,
    required this.rerouting,
    required this.onStop,
    required this.onReroute,
    this.fallbackRoute,
  });

  final String destination;

  /// Lần cập nhật GPS gần nhất; null khi đang chờ tọa độ đầu tiên.
  final NavUpdate? update;
  final bool rerouting;
  final VoidCallback onStop, onReroute;

  /// Tuyến đang theo, để hiện tổng quãng đường khi chưa có GPS.
  final RainRoute? fallbackRoute;

  static IconData iconFor(RouteStep? step) => switch (step?.type) {
    null => Icons.straight_rounded,
    4 || 5 || 6 => Icons.flag_rounded,
    9 || 23 || 37 => Icons.turn_slight_right_rounded,
    10 || 2 || 18 || 20 => Icons.turn_right_rounded,
    11 => Icons.turn_sharp_right_rounded,
    12 => Icons.u_turn_right_rounded,
    13 => Icons.u_turn_left_rounded,
    14 => Icons.turn_sharp_left_rounded,
    15 || 3 || 19 || 21 => Icons.turn_left_rounded,
    16 || 24 || 38 => Icons.turn_slight_left_rounded,
    26 || 27 => Icons.roundabout_right_rounded,
    28 || 29 => Icons.directions_boat_rounded,
    _ => Icons.straight_rounded,
  };

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final scheme = Theme.of(context).colorScheme;
    final status = update?.status;
    final warn =
        rerouting ||
        status == NavStatus.offRoute ||
        status == NavStatus.wrongWay;
    final step = update?.nextStep;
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
    final toNext = update?.toNextM;
    final remaining = update != null
        ? s.navRemaining(update!.remainingM, update!.remainingSeconds)
        : fallbackRoute != null
        ? s.navRemaining(
            fallbackRoute!.distanceKm * 1000,
            fallbackRoute!.durationSeconds,
          )
        : '';
    final rain = update?.rainAhead;
    final background = warn ? const Color(0xFFB45309) : scheme.primary;
    return Container(
      key: const ValueKey('navigation-banner'),
      margin: const EdgeInsets.only(top: 12),
      padding: const EdgeInsets.fromLTRB(14, 12, 10, 10),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(18),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(
                warn ? Icons.warning_amber_rounded : iconFor(step),
                color: Colors.white,
                size: 34,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    if (!warn &&
                        status == NavStatus.onRoute &&
                        toNext != null &&
                        step != null)
                      Text(
                        s.navDistance(toNext),
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 22,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    Text(
                      headline,
                      key: const ValueKey('navigation-headline'),
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 15,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 10,
            runSpacing: 4,
            children: [
              if (remaining.isNotEmpty)
                Text(
                  remaining,
                  style: const TextStyle(color: Colors.white, fontSize: 12.5),
                ),
              if (rain != null && rain >= 30)
                Text(
                  s.navRainAhead(rain),
                  style: const TextStyle(color: Colors.white, fontSize: 12.5),
                ),
              if (destination.isNotEmpty)
                Text(
                  '→ $destination',
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    color: Colors.white.withValues(alpha: .85),
                    fontSize: 12.5,
                  ),
                ),
            ],
          ),
          const SizedBox(height: 6),
          // Hai nút chia đều chiều ngang để vừa cả điện thoại hẹp (320 px).
          Row(
            children: [
              Expanded(
                child: TextButton.icon(
                  key: const ValueKey('nav-reroute'),
                  style: TextButton.styleFrom(
                    foregroundColor: Colors.white,
                    padding: const EdgeInsets.symmetric(horizontal: 6),
                  ),
                  onPressed: rerouting ? null : onReroute,
                  icon: const Icon(Icons.alt_route_rounded, size: 18),
                  label: Text(s.navReroute, overflow: TextOverflow.ellipsis),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: FilledButton.icon(
                  key: const ValueKey('nav-stop'),
                  style: FilledButton.styleFrom(
                    backgroundColor: Colors.white,
                    foregroundColor: background,
                    padding: const EdgeInsets.symmetric(horizontal: 6),
                  ),
                  onPressed: onStop,
                  icon: const Icon(Icons.close_rounded, size: 18),
                  label: Text(s.navStop, overflow: TextOverflow.ellipsis),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
