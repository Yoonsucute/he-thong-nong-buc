import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

/// Ảnh đại diện trợ lý AI của HeatWatch: cô gái AI tóc đen mái bằng, đeo tai
/// nghe có mic, trên nền tròn xanh. Vẽ bằng code nên rõ nét ở mọi cỡ.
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
                colors: [hw.turquoise, hw.blue],
              ),
            ),
            child: ClipOval(
              child: CustomPaint(
                size: Size.square(size),
                painter: AssistantFacePainter(accent: hw.turquoise),
              ),
            ),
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

/// Vẽ cô gái AI trong ô vuông cạnh s (tọa độ tính theo tỉ lệ của s).
class AssistantFacePainter extends CustomPainter {
  AssistantFacePainter({required this.accent});

  final Color accent;

  static const hair = Color(0xFF221B3F);
  static const hairShine = Color(0xFF3B3266);
  static const skin = Color(0xFFFFE4D4);
  static const skinShade = Color(0xFFF6CDB8);
  static const eye = Color(0xFF2A2140);
  static const lips = Color(0xFFE5607F);
  static const blush = Color(0x66FF8FA3);
  static const outfit = Color(0xFFF5FBFF);

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width;
    Offset p(double x, double y) => Offset(x * s, y * s);
    Rect oval(double cx, double cy, double w, double h) =>
        Rect.fromCenter(center: p(cx, cy), width: w * s, height: h * s);
    Paint fill(Color c) => Paint()
      ..color = c
      ..isAntiAlias = true;
    Paint stroke(Color c, double w) => Paint()
      ..color = c
      ..style = PaintingStyle.stroke
      ..strokeWidth = w * s
      ..strokeCap = StrokeCap.round
      ..isAntiAlias = true;

    // Tóc phía sau đầu và tóc dài hai bên.
    canvas.drawOval(oval(.5, .47, .62, .66), fill(hair));
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        Rect.fromLTRB(.19 * s, .45 * s, .81 * s, 1.02 * s),
        Radius.circular(.16 * s),
      ),
      fill(hair),
    );

    // Vai và áo.
    canvas.drawOval(oval(.5, 1.1, .92, .52), fill(outfit));
    final collar = Path()
      ..moveTo(.41 * s, .84 * s)
      ..lineTo(.5 * s, .95 * s)
      ..lineTo(.59 * s, .84 * s);
    canvas.drawPath(collar, stroke(accent, .03));

    // Tóc dài phủ trước vai.
    for (final x in [.235, .765]) {
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromCenter(center: p(x, .72), width: .11 * s, height: .44 * s),
          Radius.circular(.06 * s),
        ),
        fill(hair),
      );
    }

    // Cổ và mặt.
    canvas.drawRRect(
      RRect.fromRectAndRadius(
        Rect.fromLTRB(.44 * s, .66 * s, .56 * s, .86 * s),
        Radius.circular(.04 * s),
      ),
      fill(skinShade),
    );
    canvas.drawOval(oval(.5, .52, .38, .44), fill(skin));

    // Mái bằng.
    final bangs = Path()
      ..moveTo(.29 * s, .5 * s)
      ..cubicTo(.27 * s, .2 * s, .73 * s, .2 * s, .71 * s, .5 * s)
      ..lineTo(.69 * s, .41 * s)
      ..quadraticBezierTo(.64 * s, .45 * s, .59 * s, .41 * s)
      ..quadraticBezierTo(.545 * s, .45 * s, .5 * s, .41 * s)
      ..quadraticBezierTo(.455 * s, .45 * s, .41 * s, .41 * s)
      ..quadraticBezierTo(.36 * s, .45 * s, .31 * s, .41 * s)
      ..close();
    canvas.drawPath(bangs, fill(hair));
    // Vệt bóng tóc.
    canvas.drawArc(
      oval(.5, .37, .3, .16),
      math.pi * 1.15,
      math.pi * .35,
      false,
      stroke(hairShine, .025),
    );

    // Mắt, ánh mắt, mi.
    for (final dx in [-1.0, 1.0]) {
      final cx = .5 + dx * .085;
      canvas.drawOval(oval(cx, .535, .07, .09), fill(eye));
      canvas.drawCircle(p(cx + .015, .515), .016 * s, fill(Colors.white));
      canvas.drawCircle(p(cx - .012, .555), .008 * s, fill(Colors.white70));
      canvas.drawArc(
        oval(cx, .53, .09, .1),
        math.pi * (dx < 0 ? 1.05 : 1.45),
        math.pi * .5,
        false,
        stroke(eye, .016),
      );
    }

    // Má hồng và miệng cười.
    for (final dx in [-1.0, 1.0]) {
      canvas.drawOval(oval(.5 + dx * .125, .61, .075, .035), fill(blush));
    }
    canvas.drawArc(
      oval(.5, .625, .075, .045),
      math.pi * .15,
      math.pi * .7,
      false,
      stroke(lips, .02),
    );

    // Tai nghe có mic: dấu hiệu trợ lý AI.
    canvas.drawArc(
      oval(.5, .5, .52, .56),
      math.pi * 1.08,
      math.pi * .84,
      false,
      stroke(Colors.white, .028),
    );
    for (final x in [.245, .755]) {
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromCenter(center: p(x, .53), width: .075 * s, height: .13 * s),
          Radius.circular(.035 * s),
        ),
        fill(Colors.white),
      );
      canvas.drawCircle(p(x, .53), .018 * s, fill(accent));
    }
    final boom = Path()
      ..moveTo(.25 * s, .59 * s)
      ..quadraticBezierTo(.27 * s, .69 * s, .38 * s, .69 * s);
    canvas.drawPath(boom, stroke(Colors.white, .018));
    canvas.drawCircle(p(.39, .69), .022 * s, fill(accent));
  }

  @override
  bool shouldRepaint(covariant AssistantFacePainter oldDelegate) =>
      oldDelegate.accent != accent;
}
