import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

/// Ảnh đại diện trợ lý AI của HeatWatch: mặt robot thân thiện trên nền tròn
/// xanh, vẽ bằng code nên rõ nét ở mọi cỡ và theo màu giao diện sáng/tối.
///
/// [showMic]: thêm chấm mic nhỏ ở góc để người dùng biết có thể nói chuyện.
class AssistantAvatar extends StatelessWidget {
  const AssistantAvatar({super.key, this.size = 56, this.showMic = false});

  final double size;
  final bool showMic;

  @override
  Widget build(BuildContext context) {
    final hw = HeatWatchColors.of(context);
    final badge = size * .36;
    return SizedBox(
      width: size,
      height: size,
      child: Stack(
        clipBehavior: Clip.none,
        children: [
          Container(
            width: size,
            height: size,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [hw.blue, hw.turquoise],
              ),
            ),
            child: CustomPaint(painter: _BotFacePainter()),
          ),
          if (showMic)
            Positioned(
              right: -size * .04,
              bottom: -size * .04,
              child: Container(
                width: badge,
                height: badge,
                decoration: BoxDecoration(
                  color: Colors.white,
                  shape: BoxShape.circle,
                  border: Border.all(color: hw.blue, width: size * .03),
                ),
                child: Icon(Icons.mic, size: badge * .62, color: hw.blue),
              ),
            ),
        ],
      ),
    );
  }
}

class _BotFacePainter extends CustomPainter {
  static const _ink = Color(0xFF0B1B3A);

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width;
    final white = Paint()..color = Colors.white;
    final ink = Paint()..color = _ink;
    final center = Offset(s / 2, s * .55);

    // Ăng-ten.
    canvas.drawLine(
      Offset(s / 2, s * .32),
      Offset(s / 2, s * .2),
      Paint()
        ..color = Colors.white
        ..strokeWidth = s * .04
        ..strokeCap = StrokeCap.round,
    );
    canvas.drawCircle(Offset(s / 2, s * .18), s * .055, white);

    // Tai.
    for (final dx in [-1, 1]) {
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromCenter(
            center: center + Offset(dx * s * .31, 0),
            width: s * .07,
            height: s * .16,
          ),
          Radius.circular(s * .03),
        ),
        white,
      );
    }

    // Đầu.
    final head = RRect.fromRectAndRadius(
      Rect.fromCenter(center: center, width: s * .56, height: s * .44),
      Radius.circular(s * .14),
    );
    canvas.drawRRect(head, white);

    // Mắt.
    for (final dx in [-1, 1]) {
      canvas.drawOval(
        Rect.fromCenter(
          center: center + Offset(dx * s * .12, -s * .035),
          width: s * .09,
          height: s * .12,
        ),
        ink,
      );
      canvas.drawCircle(
        center + Offset(dx * s * .12 + s * .016, -s * .06),
        s * .018,
        white,
      );
    }

    // Miệng cười.
    canvas.drawArc(
      Rect.fromCenter(
        center: center + Offset(0, s * .07),
        width: s * .16,
        height: s * .09,
      ),
      math.pi * .1,
      math.pi * .8,
      false,
      Paint()
        ..color = _ink
        ..style = PaintingStyle.stroke
        ..strokeWidth = s * .035
        ..strokeCap = StrokeCap.round,
    );
  }

  @override
  bool shouldRepaint(covariant _BotFacePainter oldDelegate) => false;
}
