import 'dart:math' as math;

import 'package:latlong2/latlong.dart';

import '../models/rain_route.dart';
import 'user_location_service.dart';

/// Trạng thái sau mỗi lần nhận tọa độ GPS khi đang dẫn đường.
enum NavStatus {
  /// Đang đi đúng tuyến.
  onRoute,

  /// Lệch khỏi tuyến đủ lâu: cần tìm đường mới từ vị trí hiện tại.
  offRoute,

  /// Vẫn trên tuyến nhưng đi ngược chiều.
  wrongWay,

  /// GPS sai số quá lớn: giữ tiến độ cũ, không kết luận đi sai.
  weakSignal,

  /// Đã đến nơi.
  arrived,
}

class NavUpdate {
  const NavUpdate({
    required this.status,
    required this.position,
    required this.remainingM,
    required this.remainingSeconds,
    required this.distanceFromRouteM,
    required this.announcements,
    this.nextStep,
    this.followingStep,
    this.toNextM,
    this.progress = 0,
    this.rainNote,
    this.heatAhead,
  });

  final NavStatus status;
  final UserPosition position;

  /// Quãng đường và thời gian còn lại theo tuyến.
  final double remainingM, remainingSeconds;

  /// Khoảng cách từ vị trí tới tuyến (m).
  final double distanceFromRouteM;

  /// Bước rẽ sắp tới, bước ngay sau đó ("Sau đó...") và còn bao nhiêu mét.
  final RouteStep? nextStep;
  final RouteStep? followingStep;
  final double? toNextM;

  /// Tiến độ hoàn thành tuyến (0.0 đến 1.0).
  final double progress;

  /// Chỉ số nóng bức (°C) cao nhất trong 5 km phía trước; null khi tuyến
  /// không có số liệu.
  final double? heatAhead;

  /// Câu báo trạm đo THẬT gần tuyến đang ghi nhận có mưa (không phải dự báo);
  /// null khi không trạm nào báo mưa.
  final String? rainNote;

  /// Câu cần đọc lên ngay (có thể rỗng).
  final List<String> announcements;

  bool get needsReroute => status == NavStatus.offRoute;
  bool get arrived => status == NavStatus.arrived;
}

/// Dẫn đường theo một tuyến: nhận lần lượt các tọa độ GPS và cho biết tiến độ,
/// câu cần đọc, lúc đi lệch tuyến, đi ngược chiều và lúc đến nơi.
///
/// Không gọi mạng, không giữ timer: app đưa tọa độ vào qua [update].
class NavigationSession {
  NavigationSession(
    this.route, {
    required this.destination,
    this.vietnamese = true,
    this.rerouted = false,
  }) : _along = _cumulative(route.geometry) {
    if (!canNavigate(route)) {
      throw ArgumentError('Tuyến cần ít nhất 2 điểm khác nhau.');
    }
  }

  /// Khoảng đọc trước chỗ rẽ và lúc sắp rẽ (m), hợp với xe máy trong phố.
  static const farNotice = 300.0, nearNotice = 60.0;

  /// GPS sai số lớn hơn mức này thì bỏ qua khi xét đi sai.
  static const weakAccuracy = 100.0;

  /// Số lần liên tiếp ở xa tuyến trước khi kết luận đi sai (chống nhiễu GPS).
  static const offRouteFixes = 2;

  /// Đi ngược quá mức này (m) thì tìm đường mới thay vì chỉ nhắc quay đầu.
  static const backtrackReroute = 300.0;

  /// Khoảng nhìn phía trước để báo mưa và nóng (m).
  static const lookAhead = 3000.0, summaryAhead = 5000.0;

  static bool canNavigate(RainRoute route) =>
      route.geometry.length >= 2 && _cumulative(route.geometry).last > 1;

  final RainRoute route;
  final String destination;
  final bool vietnamese;

  /// Tuyến mới sau khi đi sai: câu mở đầu báo "đã có đường mới".
  final bool rerouted;
  final List<double> _along;

  double _progress = 0, _maxProgress = 0;
  int _farFixes = 0, _backFixes = 0;
  bool _started = false, _offRoute = false, _wrongWay = false;
  bool _weakAnnounced = false, _arrived = false;
  final _farDone = <int>{}, _nearDone = <int>{}, _segmentsDone = <int>{};
  NavUpdate? _last;

  NavUpdate? get last => _last;
  double get totalM => _along.last;

  String _t(String vi, String en) => vietnamese ? vi : en;

  /// Xử lý một tọa độ mới.
  NavUpdate update(UserPosition fix) {
    final said = <String>[];
    if (!_started) {
      _started = true;
      said.add(_startText());
    }
    if (_arrived) return _result(NavStatus.arrived, fix, 0, said);

    final accuracy = fix.accuracy.isFinite ? fix.accuracy : weakAccuracy * 2;
    final toEnd = _distance(fix.point, route.geometry.last);
    final arriveRadius = 30 + math.min(accuracy, 30);

    if (accuracy > weakAccuracy) {
      // Vẫn có thể đến nơi khi GPS yếu, nhưng không kết luận đi sai.
      if (toEnd <= arriveRadius) return _arrive(fix, said);
      if (!_weakAnnounced) {
        _weakAnnounced = true;
        said.add(
          _t(
            'Tín hiệu GPS yếu, mình tạm giữ vị trí cũ.',
            'GPS signal is weak, keeping your last position.',
          ),
        );
      }
      return _result(NavStatus.weakSignal, fix, _offRouteDistance(fix), said);
    }
    _weakAnnounced = false;

    final match = _project(fix.point);
    final threshold = 40 + math.min(accuracy, 40);
    if (toEnd <= arriveRadius ||
        (match.distance <= threshold && totalM - match.along <= 20)) {
      return _arrive(fix, said);
    }

    // Lệch tuyến: phải xa tuyến nhiều lần liên tiếp mới tính, tránh nhiễu GPS.
    if (match.distance > threshold) {
      _farFixes++;
      if (_farFixes >= offRouteFixes && !_offRoute) {
        _offRoute = true;
        said.add(
          _t(
            'Bạn đã đi lệch khỏi tuyến. Mình đang tìm đường mới.',
            "You're off the route. Finding a new one.",
          ),
        );
      }
      if (_offRoute) {
        return _result(NavStatus.offRoute, fix, match.distance, said);
      }
      return _result(NavStatus.onRoute, fix, match.distance, said);
    }
    _farFixes = 0;
    if (_offRoute) {
      _offRoute = false;
      said.add(_t('Bạn đã quay lại tuyến.', "You're back on the route."));
    }

    // Đi ngược chiều: tiến độ lùi lại rõ rệt so với điểm xa nhất đã tới.
    final back = _maxProgress - match.along;
    if (back > 80) {
      _backFixes++;
    } else if (back < 30) {
      _backFixes = 0;
      _wrongWay = false;
    }
    _progress = match.along;
    if (_backFixes >= 2 && back >= backtrackReroute) {
      _offRoute = true;
      said.add(
        _t(
          'Bạn đi ngược tuyến khá xa. Mình tìm đường mới từ chỗ bạn.',
          "You've gone back a long way. Finding a new route from here.",
        ),
      );
      return _result(NavStatus.offRoute, fix, match.distance, said);
    }
    if (_backFixes >= 2) {
      if (!_wrongWay) {
        _wrongWay = true;
        said.add(
          _t(
            'Bạn đang đi ngược hướng. Hãy quay đầu khi an toàn.',
            "You're going the wrong way. Turn around when it's safe.",
          ),
        );
      }
      return _result(NavStatus.wrongWay, fix, match.distance, said);
    }
    if (!_wrongWay) _maxProgress = math.max(_maxProgress, match.along);

    said
      ..addAll(_turnNotices())
      ..addAll(_weatherNotices());
    return _result(NavStatus.onRoute, fix, match.distance, said);
  }

  NavUpdate _arrive(UserPosition fix, List<String> said) {
    _arrived = true;
    _progress = totalM;
    said.add(
      destination.isEmpty
          ? _t('Bạn đã đến nơi.', 'You have arrived.')
          : _t('Bạn đã đến $destination.', 'You have arrived at $destination.'),
    );
    return _result(NavStatus.arrived, fix, 0, said);
  }

  double _offRouteDistance(UserPosition fix) =>
      _last?.distanceFromRouteM ?? _project(fix.point).distance;

  String _startText() {
    final km = totalM / 1000;
    final minutes = math.max(1, (route.durationSeconds / 60).round());
    final first = route.steps.where((s) => s.isStart).firstOrNull;
    final where = destination.isEmpty
        ? ''
        : _t(' đến $destination', ' to $destination');
    final start = rerouted
        ? _t(
            'Đã có đường mới. Còn ${_km(km)}, khoảng $minutes phút.',
            'New route ready. ${_km(km)} left, about $minutes minutes.',
          )
        : _t(
            'Bắt đầu dẫn đường$where. Quãng đường ${_km(km)}, khoảng $minutes phút.',
            'Starting navigation$where. ${_km(km)}, about $minutes minutes.',
          );
    return first == null ? start : '$start ${_stepText(first)}.';
  }

  /// Câu báo chỗ rẽ: đọc trước khoảng 300 m và đọc lại khi còn 60 m.
  List<String> _turnNotices() {
    final out = <String>[];
    final index = _nextStepIndex();
    if (index == null) return out;
    final step = route.steps[index];
    final toNext = _stepAlong(step) - _progress;
    if (toNext <= nearNotice) {
      _farDone.add(index);
      if (_nearDone.add(index) && !step.isArrival) {
        var text = _stepText(step);
        // Hai chỗ rẽ sát nhau: báo luôn chỗ thứ hai.
        if (index + 1 < route.steps.length) {
          final after = route.steps[index + 1];
          if (_stepAlong(after) - _stepAlong(step) < 150) {
            text += after.isArrival
                ? _t(', rồi đến nơi', ', then arrive')
                : _t(
                    ', rồi ${_lowerFirst(_stepText(after))}',
                    ', then ${_lowerFirst(_stepText(after))}',
                  );
          }
        }
        out.add('$text.');
      }
    } else if (toNext <= farNotice && _farDone.add(index)) {
      final distance = _meters(toNext);
      out.add(
        step.isArrival
            ? _t(
                'Còn $distance nữa là đến nơi.',
                '$distance to your destination.',
              )
            : _t(
                'Khoảng $distance nữa, ${_lowerFirst(_stepText(step))}.',
                'In $distance, ${_lowerFirst(_stepText(step))}.',
              ),
      );
    }
    return out;
  }

  /// Báo một lần cho mỗi đoạn nóng bức mức Nguy hiểm trở lên (từ 41 °C,
  /// thang NOAA) phía trước. HeatWatch không dự báo mưa nên không báo mưa ở đây.
  List<String> _weatherNotices() {
    final out = <String>[];
    for (var i = 0; i < route.segments.length; i++) {
      final segment = route.segments[i];
      final heat = segment.heatIndex;
      final hot = segment.risk == RouteRisk.high && heat != null;
      if (!hot) continue;
      final start = _indexAlong(segment.start), end = _indexAlong(segment.end);
      if (end < _progress || start - _progress > lookAhead) continue;
      if (!_segmentsDone.add(i)) continue;
      final here = start <= _progress;
      final where = here
          ? _t('Đoạn đường này', 'This stretch')
          : _t(
              'Khoảng ${_meters(start - _progress)} phía trước',
              'About ${_meters(start - _progress)} ahead',
            );
      final what = _t(
        'nóng bức nguy hiểm, chỉ số ${heat.round()} độ',
        'is dangerously hot, heat index ${heat.round()}°C',
      );
      out.add('$where $what.');
    }
    return out;
  }

  NavUpdate _result(
    NavStatus status,
    UserPosition fix,
    double fromRoute,
    List<String> said,
  ) {
    final remaining = math.max(0.0, totalM - _progress);
    final index = status == NavStatus.arrived ? null : _nextStepIndex();
    final step = index == null ? null : route.steps[index];
    final following =
        (index != null && index + 1 < route.steps.length)
        ? route.steps[index + 1]
        : null;
    final progressRatio = totalM > 0
        ? (_progress / totalM).clamp(0.0, 1.0)
        : 0.0;
    var heat = -1.0;
    for (final segment in route.segments) {
      final start = _indexAlong(segment.start), end = _indexAlong(segment.end);
      if (end < _progress || start - _progress > summaryAhead) continue;
      if (segment.heatIndex != null) heat = math.max(heat, segment.heatIndex!);
    }
    return _last = NavUpdate(
      status: status,
      position: fix,
      remainingM: remaining,
      remainingSeconds: totalM > 0
          ? route.durationSeconds * remaining / totalM
          : 0,
      distanceFromRouteM: fromRoute,
      nextStep: step,
      followingStep: following,
      toNextM: step == null ? null : math.max(0, _stepAlong(step) - _progress),
      progress: progressRatio,
      rainNote: route.rainNotes.isEmpty ? null : route.rainNotes.join(' '),
      heatAhead: heat < 0 ? null : heat,
      announcements: List.unmodifiable(said),
    );
  }

  int? _nextStepIndex() {
    for (var i = 0; i < route.steps.length; i++) {
      final step = route.steps[i];
      if (step.isStart) continue;
      if (_stepAlong(step) > _progress + 8 || step.isArrival) return i;
    }
    return null;
  }

  double _stepAlong(RouteStep step) => _indexAlong(step.beginIndex);

  double _indexAlong(int index) => _along[index.clamp(0, _along.length - 1)];

  String _stepText(RouteStep step) =>
      vietnamese || step.textEn.isEmpty ? step.text : step.textEn;

  String _meters(double meters) {
    if (meters >= 1000) return _km(meters / 1000);
    final step = meters < 300 ? 10 : 50;
    final rounded = math.max(10, (meters / step).round() * step);
    return _t('$rounded mét', '$rounded meters');
  }

  String _km(double km) {
    final text = km.toStringAsFixed(1);
    return vietnamese ? '${text.replaceAll('.', ',')} km' : '$text km';
  }

  static String _lowerFirst(String text) =>
      text.isEmpty ? text : text[0].toLowerCase() + text.substring(1);

  /// Điểm gần nhất trên tuyến. Ưu tiên đoạn quanh tiến độ hiện tại để tuyến
  /// đi qua lại một chỗ (vòng xoay, đường song song) không làm nhảy tiến độ.
  ({double distance, double along}) _project(LatLng point) {
    final path = route.geometry;
    var best = (distance: double.infinity, along: 0.0);
    var bestScore = double.infinity;
    for (var i = 0; i < path.length - 1; i++) {
      final a = path[i], b = path[i + 1];
      final origin = a;
      final scale = math.cos(origin.latitude * math.pi / 180);
      double x(LatLng p) =>
          (p.longitude - origin.longitude) * scale * _metersPerDegree;
      double y(LatLng p) => (p.latitude - origin.latitude) * _metersPerDegree;
      final bx = x(b), by = y(b), px = x(point), py = y(point);
      final length2 = bx * bx + by * by;
      final t = length2 == 0
          ? 0.0
          : ((px * bx + py * by) / length2).clamp(0.0, 1.0);
      final dx = px - bx * t, dy = py - by * t;
      final distance = math.sqrt(dx * dx + dy * dy);
      final along = _along[i] + (_along[i + 1] - _along[i]) * t;
      final jump = along < _progress - 50
          ? (_progress - along) * .05
          : along > _progress + 1500
          ? (along - _progress - 1500) * .05
          : 0;
      final score = distance + jump;
      if (score < bestScore) {
        bestScore = score;
        best = (distance: distance, along: along);
      }
    }
    return best;
  }

  static const _metersPerDegree = 111320.0;

  /// Tỷ lệ (0..1) các điểm của [a] nằm sát (≤ 30 m) tuyến [b]. Dùng để chọn
  /// "đường khác" thật sự khác, không phải cùng một con đường.
  static double overlap(RainRoute a, RainRoute b) {
    if (a.geometry.isEmpty || b.geometry.length < 2) return 0;
    final every = math.max(1, a.geometry.length ~/ 60);
    var near = 0, total = 0;
    for (var i = 0; i < a.geometry.length; i += every) {
      total++;
      if (_toPath(a.geometry[i], b.geometry) <= 30) near++;
    }
    return total == 0 ? 0 : near / total;
  }

  static double _toPath(LatLng point, List<LatLng> path) {
    var best = double.infinity;
    for (var i = 0; i < path.length - 1; i++) {
      final a = path[i], b = path[i + 1];
      final scale = math.cos(a.latitude * math.pi / 180);
      final bx = (b.longitude - a.longitude) * scale * _metersPerDegree;
      final by = (b.latitude - a.latitude) * _metersPerDegree;
      final px = (point.longitude - a.longitude) * scale * _metersPerDegree;
      final py = (point.latitude - a.latitude) * _metersPerDegree;
      final length2 = bx * bx + by * by;
      final t = length2 == 0
          ? 0.0
          : ((px * bx + py * by) / length2).clamp(0.0, 1.0);
      final dx = px - bx * t, dy = py - by * t;
      best = math.min(best, math.sqrt(dx * dx + dy * dy));
    }
    return best;
  }

  static double _distance(LatLng a, LatLng b) {
    final scale = math.cos((a.latitude + b.latitude) / 2 * math.pi / 180);
    final dx = (b.longitude - a.longitude) * scale * _metersPerDegree;
    final dy = (b.latitude - a.latitude) * _metersPerDegree;
    return math.sqrt(dx * dx + dy * dy);
  }

  static List<double> _cumulative(List<LatLng> path) {
    final out = <double>[0];
    for (var i = 1; i < path.length; i++) {
      out.add(out.last + _distance(path[i - 1], path[i]));
    }
    return out;
  }
}
