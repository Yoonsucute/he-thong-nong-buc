import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';

import '../l10n/app_strings.dart';
import '../models/sensor.dart';
import '../theme/app_theme.dart';
import 'dashboard_widgets.dart';

/// Một địa điểm trả về từ `/api/geocode` để ghim lên bản đồ và chỉ đường nhanh.
class MapPlaceResult {
  const MapPlaceResult({
    required this.title,
    required this.address,
    required this.label,
    required this.point,
  });

  final String title;
  final String address;
  final String label;
  final LatLng point;

  static MapPlaceResult? tryParse(Map<String, dynamic> raw) {
    final label = '${raw['label'] ?? ''}'.trim();
    final pt = raw['point'];
    if (label.isEmpty || pt is! List || pt.length < 2) return null;
    final lat = (pt[0] as num?)?.toDouble();
    final lon = (pt[1] as num?)?.toDouble();
    if (lat == null || lon == null || !lat.isFinite || !lon.isFinite) {
      return null;
    }
    final comma = label.indexOf(',');
    final title = comma > 0 ? label.substring(0, comma).trim() : label;
    final address = comma > 0 ? label.substring(comma + 1).trim() : '';
    return MapPlaceResult(
      title: title,
      address: address,
      label: label,
      point: LatLng(lat, lon),
    );
  }
}

String _formatPlaceDistance(LatLng? origin, LatLng target, bool isVi) {
  if (origin == null) return '';
  final meters = const Distance().as(LengthUnit.Meter, origin, target);
  if (meters < 1000) {
    return '${meters.round()} m';
  }
  final km = (meters / 1000).toStringAsFixed(1);
  return isVi ? '${km.replaceAll('.', ',')} km' : '$km km';
}

/// Thanh tìm kiếm địa điểm nổi trên bản đồ kiểu Google Maps.
class MapPlaceSearchBar extends StatelessWidget {
  const MapPlaceSearchBar({
    super.key,
    required this.controller,
    required this.searching,
    required this.onSubmitted,
    required this.onClear,
  });

  final TextEditingController controller;
  final bool searching;
  final ValueChanged<String> onSubmitted;
  final VoidCallback onClear;

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    return Container(
      key: const ValueKey('map-place-search-bar'),
      decoration: elevatedCardDecoration(hw, radius: 999),
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      child: TextField(
        controller: controller,
        textInputAction: TextInputAction.search,
        onSubmitted: onSubmitted,
        style: TextStyle(color: hw.ink, fontSize: 15),
        decoration: InputDecoration(
          border: InputBorder.none,
          enabledBorder: InputBorder.none,
          focusedBorder: InputBorder.none,
          filled: false,
          isDense: true,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 8,
            vertical: 12,
          ),
          prefixIcon: Icon(Icons.search_rounded, color: hw.muted, size: 22),
          hintText: s.isVi
              ? 'Tìm địa điểm, đường, khu vực...'
              : 'Search places, streets, areas...',
          hintStyle: TextStyle(color: hw.muted, fontSize: 14.5),
          suffixIcon: searching
              ? const Padding(
                  padding: EdgeInsets.all(12),
                  child: SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  ),
                )
              : controller.text.isNotEmpty
              ? IconButton(
                  key: const ValueKey('map-place-search-clear'),
                  tooltip: s.isVi ? 'Xóa tìm kiếm' : 'Clear search',
                  onPressed: onClear,
                  icon: Icon(Icons.close_rounded, color: hw.muted, size: 20),
                )
              : null,
        ),
      ),
    );
  }
}

/// Danh sách kết quả tìm kiếm địa điểm (kiểu thẻ kéo Google Maps).
class PlaceSearchResultsCard extends StatelessWidget {
  const PlaceSearchResultsCard({
    super.key,
    required this.query,
    required this.results,
    required this.userPoint,
    required this.onSelectPlace,
    required this.onDirections,
    required this.onStart,
    required this.onClose,
  });

  final String query;
  final List<MapPlaceResult> results;
  final LatLng? userPoint;
  final ValueChanged<MapPlaceResult> onSelectPlace;
  final ValueChanged<MapPlaceResult> onDirections;
  final ValueChanged<MapPlaceResult> onStart;
  final VoidCallback onClose;

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    return Container(
      key: const ValueKey('place-search-results-card'),
      decoration: elevatedCardDecoration(hw, radius: 22),
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Center(
            child: Container(
              width: 38,
              height: 4,
              margin: const EdgeInsets.only(bottom: 10),
              decoration: BoxDecoration(
                color: hw.cardBorder,
                borderRadius: BorderRadius.circular(999),
              ),
            ),
          ),
          Row(
            children: [
              Expanded(
                child: Text(
                  query,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w800,
                    color: hw.ink,
                  ),
                ),
              ),
              IconButton(
                visualDensity: VisualDensity.compact,
                onPressed: onClose,
                icon: Icon(Icons.close_rounded, color: hw.muted),
                tooltip: s.isVi ? 'Đóng' : 'Close',
              ),
            ],
          ),
          const Divider(height: 12),
          for (var i = 0; i < results.length; i++) ...[
            if (i > 0) Divider(height: 18, color: hw.cardBorder),
            _PlaceResultRow(
              place: results[i],
              distance: _formatPlaceDistance(
                userPoint,
                results[i].point,
                s.isVi,
              ),
              onTap: () => onSelectPlace(results[i]),
              onDirections: () => onDirections(results[i]),
              onStart: () => onStart(results[i]),
            ),
          ],
        ],
      ),
    );
  }
}

class _PlaceResultRow extends StatelessWidget {
  const _PlaceResultRow({
    required this.place,
    required this.distance,
    required this.onTap,
    required this.onDirections,
    required this.onStart,
  });

  final MapPlaceResult place;
  final String distance;
  final VoidCallback onTap;
  final VoidCallback onDirections;
  final VoidCallback onStart;

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    final meta = [
      if (distance.isNotEmpty) distance,
      if (place.address.isNotEmpty) place.address,
    ].join(' • ');

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              place.title,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: hw.ink,
              ),
            ),
            if (meta.isNotEmpty) ...[
              const SizedBox(height: 3),
              Text(
                meta,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: 13, color: hw.muted),
              ),
            ],
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _PlacePillButton(
                  icon: Icons.directions_rounded,
                  label: s.isVi ? 'Chỉ đường' : 'Directions',
                  primary: false,
                  onPressed: onDirections,
                ),
                _PlacePillButton(
                  icon: Icons.navigation_rounded,
                  label: s.isVi ? 'Bắt đầu' : 'Start',
                  primary: true,
                  onPressed: onStart,
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// Thẻ xem trước 1 địa điểm đã chọn trên bản đồ với nút "Chỉ đường" và "Bắt đầu".
class PlacePreviewCard extends StatelessWidget {
  const PlacePreviewCard({
    super.key,
    required this.place,
    required this.userPoint,
    required this.stations,
    required this.onDirections,
    required this.onStart,
    required this.onClose,
    this.onBackToResults,
  });

  final MapPlaceResult place;
  final LatLng? userPoint;
  final List<Station> stations;
  final VoidCallback onDirections;
  final VoidCallback onStart;
  final VoidCallback onClose;
  final VoidCallback? onBackToResults;

  Station? _nearestStation() {
    Station? best;
    var bestM = 15000.0;
    const dist = Distance();
    for (final st in stations) {
      if (!st.online || !st.hasLocation || st.latest?.heatIndex == null) {
        continue;
      }
      final m = dist.as(
        LengthUnit.Meter,
        place.point,
        LatLng(st.mapLatitude!, st.mapLongitude!),
      );
      if (m < bestM) {
        bestM = m;
        best = st;
      }
    }
    return best;
  }

  @override
  Widget build(BuildContext context) {
    final s = AppStrings.of(context);
    final hw = HeatWatchColors.of(context);
    final distance = _formatPlaceDistance(userPoint, place.point, s.isVi);
    final nearest = _nearestStation();

    return Container(
      key: const ValueKey('place-preview-card'),
      decoration: elevatedCardDecoration(hw, radius: 22),
      padding: const EdgeInsets.fromLTRB(16, 10, 14, 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Center(
            child: Container(
              width: 38,
              height: 4,
              margin: const EdgeInsets.only(bottom: 10),
              decoration: BoxDecoration(
                color: hw.cardBorder,
                borderRadius: BorderRadius.circular(999),
              ),
            ),
          ),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (onBackToResults != null)
                IconButton(
                  visualDensity: VisualDensity.compact,
                  onPressed: onBackToResults,
                  icon: Icon(Icons.arrow_back_rounded, color: hw.ink),
                  tooltip: s.isVi ? 'Quay lại danh sách' : 'Back to results',
                ),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      place.title,
                      style: TextStyle(
                        fontSize: 19,
                        fontWeight: FontWeight.w800,
                        color: hw.ink,
                      ),
                    ),
                    if (place.address.isNotEmpty) ...[
                      const SizedBox(height: 3),
                      Text(
                        place.address,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 13, color: hw.muted),
                      ),
                    ],
                  ],
                ),
              ),
              IconButton(
                key: const ValueKey('place-preview-close'),
                visualDensity: VisualDensity.compact,
                onPressed: onClose,
                icon: Icon(Icons.close_rounded, color: hw.muted),
                tooltip: s.isVi ? 'Đóng' : 'Close',
              ),
            ],
          ),
          if (distance.isNotEmpty || nearest != null) ...[
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 6,
              children: [
                if (distance.isNotEmpty)
                  Chip(
                    visualDensity: VisualDensity.compact,
                    avatar: Icon(Icons.place_rounded, size: 15, color: hw.blue),
                    label: Text(distance, style: const TextStyle(fontSize: 12)),
                  ),
                if (nearest != null)
                  Chip(
                    visualDensity: VisualDensity.compact,
                    avatar: Icon(
                      Icons.thermostat_rounded,
                      size: 15,
                      color: adaptiveLevelColor(
                        context,
                        nearest.latest?.level ?? -1,
                      ),
                    ),
                    label: Text(
                      s.isVi
                          ? 'Gần đó: ${measurement(nearest.latest?.heatIndex)}'
                          : 'Nearby: ${measurement(nearest.latest?.heatIndex)}',
                      style: const TextStyle(fontSize: 12),
                    ),
                  ),
              ],
            ),
          ],
          const SizedBox(height: 12),
          Wrap(
            spacing: 10,
            runSpacing: 8,
            children: [
              _PlacePillButton(
                key: const ValueKey('place-preview-directions'),
                icon: Icons.directions_rounded,
                label: s.isVi ? 'Chỉ đường' : 'Directions',
                primary: true,
                onPressed: onDirections,
              ),
              _PlacePillButton(
                key: const ValueKey('place-preview-start'),
                icon: Icons.navigation_rounded,
                label: s.isVi ? 'Bắt đầu' : 'Start',
                primary: false,
                onPressed: onStart,
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _PlacePillButton extends StatelessWidget {
  const _PlacePillButton({
    super.key,
    required this.icon,
    required this.label,
    required this.primary,
    required this.onPressed,
  });

  final IconData icon;
  final String label;
  final bool primary;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    const teal = Color(0xFF145C4E);
    final bg = primary
        ? teal
        : (isDark ? const Color(0xFF1E3A3A) : const Color(0xFFDDF3F0));
    final fg = primary
        ? Colors.white
        : (isDark ? const Color(0xFF99F6E4) : teal);

    return Material(
      color: bg,
      borderRadius: BorderRadius.circular(999),
      child: InkWell(
        onTap: onPressed,
        borderRadius: BorderRadius.circular(999),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(icon, size: 18, color: fg),
              const SizedBox(width: 7),
              Text(
                label,
                style: TextStyle(
                  color: fg,
                  fontSize: 13.5,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
