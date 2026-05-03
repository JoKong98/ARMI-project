import 'dart:math' as math;
import 'package:flutter/material.dart';

class ArmiHudBackground extends StatelessWidget {
  const ArmiHudBackground({
    super.key,
    required this.accent,
    required this.animationValue,
  });

  final Color accent;
  final double animationValue;

  @override
  Widget build(BuildContext context) {
    return TweenAnimationBuilder<Color?>(
      tween: ColorTween(end: accent),
      duration: const Duration(milliseconds: 560),
      builder: (context, color, child) {
        final resolved = color ?? accent;
        return CustomPaint(
          painter: _ArmiHudPainter(
            accent: resolved,
            animationValue: animationValue,
          ),
          child: child,
        );
      },
      child: const SizedBox.expand(),
    );
  }
}

class _ArmiHudPainter extends CustomPainter {
  _ArmiHudPainter({
    required this.accent,
    required this.animationValue,
  });

  final Color accent;
  final double animationValue;

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width * 0.42, size.height * 0.46);
    final outerRadius = size.shortestSide * 0.34;
    final background = Paint()
      ..shader = RadialGradient(
        colors: [
          accent.withValues(alpha: 0.10),
          accent.withValues(alpha: 0.045),
          Colors.white,
        ],
        stops: const [0.0, 0.42, 1.0],
      ).createShader(Rect.fromCircle(center: center, radius: outerRadius * 1.9));
    canvas.drawRect(Offset.zero & size, background);

    final glow = Paint()
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 42)
      ..color = accent.withValues(alpha: 0.10);
    canvas.drawCircle(center, outerRadius * 0.74, glow);

    final ringPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.2
      ..color = accent.withValues(alpha: 0.12);
    canvas.drawCircle(center, outerRadius, ringPaint);

    ringPaint
      ..strokeWidth = 1.0
      ..color = accent.withValues(alpha: 0.09);
    canvas.drawCircle(center, outerRadius * 0.82, ringPaint);

    _drawSegmentRing(
      canvas,
      center,
      outerRadius * 0.93,
      accent.withValues(alpha: 0.22),
      animationValue * 0.26,
      segmentCount: 42,
      sweepFactor: 0.42,
    );
    _drawSegmentRing(
      canvas,
      center,
      outerRadius * 0.73,
      accent.withValues(alpha: 0.18),
      -animationValue * 0.16,
      segmentCount: 28,
      sweepFactor: 0.34,
    );

    final dotsPaint = Paint()
      ..style = PaintingStyle.fill
      ..color = accent.withValues(alpha: 0.16);
    for (var i = 0; i < 10; i++) {
      final angle = animationValue * 0.2 + i * math.pi / 5;
      final radius = outerRadius * (1.08 + (i.isEven ? 0.03 : -0.02));
      final dot = Offset(
        center.dx + math.cos(angle) * radius,
        center.dy + math.sin(angle) * radius,
      );
      canvas.drawCircle(dot, i.isEven ? 4.2 : 3.0, dotsPaint);
    }

    final platformCenter = Offset(center.dx, size.height * 0.80);
    final platformRect = Rect.fromCenter(
      center: platformCenter,
      width: size.width * 0.42,
      height: size.height * 0.14,
    );

    final platformGlow = Paint()
      ..shader = RadialGradient(
        colors: [
          accent.withValues(alpha: 0.20),
          accent.withValues(alpha: 0.08),
          Colors.transparent,
        ],
        stops: const [0.0, 0.38, 1.0],
      ).createShader(platformRect.inflate(36));
    canvas.drawOval(platformRect.inflate(28), platformGlow);

    final platformStroke = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.4
      ..color = accent.withValues(alpha: 0.18);
    canvas.drawOval(platformRect, platformStroke);
    canvas.drawOval(platformRect.deflate(18), platformStroke..color = accent.withValues(alpha: 0.12));
    canvas.drawOval(platformRect.deflate(36), platformStroke..color = accent.withValues(alpha: 0.09));

    _drawPlatformSegments(canvas, platformRect, accent.withValues(alpha: 0.22));

    final beamRect = Rect.fromCenter(
      center: Offset(center.dx, (center.dy + platformCenter.dy) / 2),
      width: size.width * 0.11,
      height: platformCenter.dy - center.dy + 24,
    );
    final beam = Paint()
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [
          accent.withValues(alpha: 0.02),
          accent.withValues(alpha: 0.11),
          accent.withValues(alpha: 0.02),
        ],
      ).createShader(beamRect);
    canvas.drawRRect(
      RRect.fromRectAndRadius(beamRect, const Radius.circular(120)),
      beam,
    );
  }

  void _drawSegmentRing(
    Canvas canvas,
    Offset center,
    double radius,
    Color color,
    double rotation,
    {
      required int segmentCount,
      required double sweepFactor,
    }
  ) {
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeWidth = 2.1
      ..color = color;

    final rect = Rect.fromCircle(center: center, radius: radius);
    final segmentSweep = (math.pi * 2 / segmentCount) * sweepFactor;
    for (var i = 0; i < segmentCount; i++) {
      if (i % 3 == 0) {
        continue;
      }
      final start = rotation + i * (math.pi * 2 / segmentCount);
      canvas.drawArc(rect, start, segmentSweep, false, paint);
    }
  }

  void _drawPlatformSegments(Canvas canvas, Rect rect, Color color) {
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.8
      ..strokeCap = StrokeCap.round
      ..color = color;
    final step = 18;
    for (var i = 0; i < 360; i += step) {
      if (i % 54 == 0) {
        continue;
      }
      final start = i * math.pi / 180;
      canvas.drawArc(rect, start, 8 * math.pi / 180, false, paint);
    }
  }

  @override
  bool shouldRepaint(covariant _ArmiHudPainter oldDelegate) {
    return oldDelegate.accent != accent ||
        oldDelegate.animationValue != animationValue;
  }
}
