import 'dart:math' as math;
import 'dart:ui';
import 'package:flutter/material.dart';

/// ARMI HUD background (hybrid asset + Flutter overlay)
///
/// What this does:
/// 1) Uses a premium PNG background asset.
/// 2) Neutralizes the overly-blue base tone so multiple status colors fit better.
/// 3) Adds living HUD motion with rotating rings / particles / platform pulse.
/// 4) Lets you move ONLY the rising light beam left/right without moving the
///    platform or avatar/HUD center.
///
/// ---------------------------------------------------------------------------
/// REQUIRED ASSET:
/// assets/images/armi_hud_background.png
///
/// pubspec.yaml:
/// flutter:
///   assets:
///     - assets/images/
/// ---------------------------------------------------------------------------
class ArmiHudBackground extends StatefulWidget {
  const ArmiHudBackground({
    super.key,
    required this.accent,
    required this.animationValue,

    /// Background asset path.
    this.assetPath = 'assets/images/armi_hud_background.png',

    /// Background image fit.
    this.fit = BoxFit.cover,

    /// Background image alignment.
    this.alignment = Alignment.center,

    /// ---------------------------------------------------------------------
    /// BACKGROUND IMAGE SIZE / POSITION CONTROL
    ///
    /// backgroundScale:
    /// - 1.00 = original size
    /// - 1.10 = 10% larger
    /// - 1.20 = 20% larger
    /// - 1.30 = 30% larger
    ///
    /// backgroundOffset:
    /// - Offset(0, 0) = original position
    /// - Offset(0, 40) = move background image DOWN 40px
    /// - Offset(0, -40) = move background image UP 40px
    /// - Offset(-30, 0) = move background image LEFT 30px
    /// - Offset(30, 0) = move background image RIGHT 30px
    ///
    /// This affects ONLY the PNG background image.
    /// It does NOT move the Flutter HUD rings, platform overlay, or beam.
    /// ---------------------------------------------------------------------
    this.backgroundScale = 1.15,
    this.backgroundOffset = const Offset(0, 50),

    /// Overall overlay strength (0.0 ~ 1.0)
    this.overlayOpacity = 1.0,

    /// Move ONLY the rising light beam left/right.
    ///
    /// Negative value -> move beam LEFT
    /// Positive value -> move beam RIGHT
    ///
    /// Recommended:
    /// -0.03   : very subtle left
    /// -0.055  : recommended current value
    /// -0.08   : stronger left move
    ///
    /// This does NOT move the platform or the main HUD circles.
    this.beamOffsetXFactor = 0.03,
  });

  final Color accent;

  /// Kept for compatibility with existing parent code.
  /// The widget now animates itself internally, so parent rebuilds are not
  /// required for the rings to rotate.
  final double animationValue;

  final String assetPath;
  final BoxFit fit;
  final Alignment alignment;

  /// PNG background image scale.
  /// Change this if you want the generated background image itself larger/smaller.
  final double backgroundScale;

  /// PNG background image position.
  /// Change this if you want the generated background image itself moved.
  final Offset backgroundOffset;

  final double overlayOpacity;

  /// Beam left/right position factor based on screen width.
  final double beamOffsetXFactor;

  @override
  State<ArmiHudBackground> createState() => _ArmiHudBackgroundState();
}

class _ArmiHudBackgroundState extends State<ArmiHudBackground>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;

  @override
  void initState() {
    super.initState();

    // Half speed version (previous 12s -> now 24s).
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 24),
    )..repeat();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return TweenAnimationBuilder<Color?>(
      tween: ColorTween(end: widget.accent),
      duration: const Duration(milliseconds: 560),
      curve: Curves.easeOutCubic,
      builder: (context, color, child) {
        final resolved = color ?? widget.accent;

        return Stack(
          fit: StackFit.expand,
          children: [
            // 1) Background image, slightly blurred and color-neutralized.
            // This reduces the "too obviously blue static image" feeling.
            //
            // -----------------------------------------------------------------
            // BACKGROUND IMAGE SIZE / POSITION APPLIED HERE
            //
            // To change from parent:
            // ArmiHudBackground(
            //   accent: accent,
            //   animationValue: 0,
            //   backgroundScale: 1.15,
            //   backgroundOffset: const Offset(0, 60),
            // )
            //
            // To change default value, edit constructor defaults above:
            // this.backgroundScale = 1.0
            // this.backgroundOffset = Offset.zero
            // -----------------------------------------------------------------
            Transform.translate(
              offset: widget.backgroundOffset,
              child: Transform.scale(
                scale: widget.backgroundScale,
                child: ImageFiltered(
                  imageFilter: ImageFilter.blur(sigmaX: 1.0, sigmaY: 1.0),
                  child: ColorFiltered(
                    colorFilter: const ColorFilter.matrix(<double>[
                      // Slight desaturation + brightness lift
                      0.72, 0.18, 0.10, 0, 18,
                      0.12, 0.76, 0.12, 0, 18,
                      0.10, 0.18, 0.72, 0, 18,
                      0.00, 0.00, 0.00, 1, 0,
                    ]),
                    child: Image.asset(
                      widget.assetPath,
                      fit: widget.fit,
                      alignment: widget.alignment,
                      filterQuality: FilterQuality.high,
                      errorBuilder: (context, error, stackTrace) {
                        return const DecoratedBox(
                          decoration: BoxDecoration(
                            gradient: LinearGradient(
                              begin: Alignment.topCenter,
                              end: Alignment.bottomCenter,
                              colors: [
                                Color(0xFFF8FAFD),
                                Color(0xFFF3F6FA),
                                Color(0xFFF9FBFD),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                ),
              ),
            ),

            // 2) Neutral white/silver wash to make various state colors fit.
            DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Colors.white.withValues(alpha: 0.22),
                    Colors.white.withValues(alpha: 0.10),
                    Colors.white.withValues(alpha: 0.18),
                  ],
                  stops: const [0.0, 0.50, 1.0],
                ),
              ),
            ),

            // 3) Light side veil to keep UI readable.
            DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.centerLeft,
                  end: Alignment.centerRight,
                  colors: [
                    Colors.white.withValues(alpha: 0.08),
                    Colors.transparent,
                    Colors.white.withValues(alpha: 0.08),
                  ],
                  stops: const [0.0, 0.48, 1.0],
                ),
              ),
            ),

            // 4) Animated overlay.
            AnimatedBuilder(
              animation: _controller,
              builder: (context, _) {
                return Opacity(
                  opacity: widget.overlayOpacity.clamp(0.0, 1.0),
                  child: CustomPaint(
                    painter: _ArmiHudOverlayPainter(
                      accent: resolved,
                      animationValue: _controller.value,
                      beamOffsetXFactor: widget.beamOffsetXFactor,
                    ),
                  ),
                );
              },
            ),
          ],
        );
      },
    );
  }
}

class _ArmiHudOverlayPainter extends CustomPainter {
  _ArmiHudOverlayPainter({
    required this.accent,
    required this.animationValue,
    required this.beamOffsetXFactor,
  });

  final Color accent;
  final double animationValue;
  final double beamOffsetXFactor;

  @override
  void paint(Canvas canvas, Size size) {
    // Position controls:
    // - avatarCenter: rotating HUD / avatar glow center
    // - platformCenter: bottom stage/platform center
    // - radius: main HUD ring size
    final avatarCenter = Offset(size.width * 0.5, size.height * 0.5);
    final platformCenter = Offset(size.width * 0.47, size.height * 0.80);
    final radius = size.shortestSide * 0.36;
    final pulse = 0.5 + 0.5 * math.sin(animationValue * math.pi * 2);

    _drawStateTint(canvas, size, avatarCenter, platformCenter, radius, pulse);
    _drawVisibleRotatingRings(canvas, avatarCenter, radius, pulse);
    _drawBeamPulse(canvas, size, avatarCenter, platformCenter, pulse);
    _drawFloatingParticles(canvas, size, avatarCenter, radius, pulse);
    _drawPlatformPulse(canvas, size, platformCenter, pulse);
  }

  void _drawStateTint(
    Canvas canvas,
    Size size,
    Offset avatarCenter,
    Offset platformCenter,
    double radius,
    double pulse,
  ) {
    // Connection halo around the avatar zone so the HTML tesseract,
    // Flutter overlay, and background image feel like one scene.
    final objectWhiteHalo = Paint()
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 46)
      ..color = Colors.white.withValues(alpha: 0.22 + pulse * 0.06);
    canvas.drawCircle(avatarCenter, radius * 0.60, objectWhiteHalo);

    final objectAccentHalo = Paint()
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 62)
      ..color = accent.withValues(alpha: 0.105 + pulse * 0.035);
    canvas.drawCircle(avatarCenter, radius * 0.82, objectAccentHalo);

    final avatarTint = Paint()
      ..shader = RadialGradient(
        colors: [
          accent.withValues(alpha: 0.070 + pulse * 0.020),
          accent.withValues(alpha: 0.026),
          Colors.transparent,
        ],
        stops: const [0.0, 0.45, 1.0],
      ).createShader(
        Rect.fromCircle(center: avatarCenter, radius: radius * 1.55),
      );
    canvas.drawCircle(avatarCenter, radius * 1.55, avatarTint);

    final platformRect = Rect.fromCenter(
      center: platformCenter,
      width: size.width * 0.58,
      height: size.height * 0.20,
    );
    final platformTint = Paint()
      ..shader = RadialGradient(
        colors: [
          Colors.white.withValues(alpha: 0.26 + pulse * 0.08),
          accent.withValues(alpha: 0.115 + pulse * 0.04),
          Colors.transparent,
        ],
        stops: const [0.0, 0.30, 1.0],
      ).createShader(platformRect.inflate(46));
    canvas.drawOval(platformRect.inflate(36), platformTint);
  }

  void _drawVisibleRotatingRings(
    Canvas canvas,
    Offset center,
    double radius,
    double pulse,
  ) {
    final fullTurn = math.pi * 2;

    _drawSegmentRing(
      canvas,
      center,
      radius * 1.12,
      accent.withValues(alpha: 0.46),
      animationValue * fullTurn * 1.00,
      segmentCount: 72,
      sweepFactor: 0.38,
      strokeWidth: 2.8,
      skipEvery: 4,
    );

    _drawSegmentRing(
      canvas,
      center,
      radius * 0.98,
      Colors.white.withValues(alpha: 0.62),
      -animationValue * fullTurn * 1.35,
      segmentCount: 60,
      sweepFactor: 0.30,
      strokeWidth: 2.1,
      skipEvery: 5,
    );

    _drawSegmentRing(
      canvas,
      center,
      radius * 0.80,
      accent.withValues(alpha: 0.34),
      animationValue * fullTurn * 1.80,
      segmentCount: 48,
      sweepFactor: 0.34,
      strokeWidth: 1.9,
      skipEvery: 3,
    );

    _drawSegmentRing(
      canvas,
      center,
      radius * 0.62,
      Colors.white.withValues(alpha: 0.46 + pulse * 0.12),
      -animationValue * fullTurn * 2.20,
      segmentCount: 40,
      sweepFactor: 0.26,
      strokeWidth: 1.4,
      skipEvery: 4,
    );

    _drawOrbitDots(
      canvas,
      center,
      radius * 1.12,
      animationValue * fullTurn * 1.00,
      accent.withValues(alpha: 0.70),
      dotCount: 10,
      dotRadius: 3.4,
    );

    _drawOrbitDots(
      canvas,
      center,
      radius * 0.80,
      -animationValue * fullTurn * 1.80,
      Colors.white.withValues(alpha: 0.66),
      dotCount: 8,
      dotRadius: 2.5,
    );

    final pulseRing = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5
      ..color = accent.withValues(alpha: 0.13 + pulse * 0.075);
    canvas.drawCircle(center, radius * (0.52 + pulse * 0.045), pulseRing);
  }

  void _drawBeamPulse(
    Canvas canvas,
    Size size,
    Offset avatarCenter,
    Offset platformCenter,
    double pulse,
  ) {
    // ======================================================================
    // BEAM LEFT/RIGHT CONTROL
    //
    // Modify ONLY this line if you want to move the rising light beam:
    // beamOffsetXFactor:
    //   negative -> beam goes LEFT
    //   positive -> beam goes RIGHT
    //
    // Example:
    // -0.03  = slight left
    // -0.055 = current recommended
    // -0.08  = more left
    //  0.03  = slight right
    // ======================================================================
    final beamCenterX = platformCenter.dx + size.width * beamOffsetXFactor;

    final beamRect = Rect.fromCenter(
      center: Offset(
        beamCenterX,
        (avatarCenter.dy + platformCenter.dy) / 2,
      ),
      width: size.width * 0.14,
      height: platformCenter.dy - avatarCenter.dy + size.height * 0.15,
    );

    final beam = Paint()
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [
          Colors.white.withValues(alpha: 0.00),
          Colors.white.withValues(alpha: 0.12 + pulse * 0.08),
          accent.withValues(alpha: 0.12 + pulse * 0.05),
          Colors.white.withValues(alpha: 0.00),
        ],
        stops: const [0.0, 0.26, 0.72, 1.0],
      ).createShader(beamRect);

    canvas.drawRRect(
      RRect.fromRectAndRadius(beamRect, const Radius.circular(160)),
      beam,
    );

    final coreRect = Rect.fromCenter(
      center: Offset(beamCenterX, beamRect.center.dy),
      width: beamRect.width * 0.32,
      height: beamRect.height * 0.96,
    );

    final core = Paint()
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [
          Colors.white.withValues(alpha: 0.00),
          Colors.white.withValues(alpha: 0.18 + pulse * 0.07),
          Colors.white.withValues(alpha: 0.00),
        ],
        stops: const [0.0, 0.55, 1.0],
      ).createShader(coreRect);

    canvas.drawRRect(
      RRect.fromRectAndRadius(coreRect, const Radius.circular(120)),
      core,
    );
  }

  void _drawPlatformPulse(
    Canvas canvas,
    Size size,
    Offset platformCenter,
    double pulse,
  ) {
    final platformRect = Rect.fromCenter(
      center: platformCenter,
      width: size.width * 0.58,
      height: size.height * 0.19,
    );

    final floorMist = Paint()
      ..shader = RadialGradient(
        colors: [
          Colors.white.withValues(alpha: 0.18 + pulse * 0.04),
          accent.withValues(alpha: 0.055 + pulse * 0.018),
          Colors.transparent,
        ],
        stops: const [0.0, 0.36, 1.0],
      ).createShader(platformRect.inflate(80));
    canvas.drawOval(platformRect.inflate(58), floorMist);

    final scan = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.6
      ..strokeCap = StrokeCap.round
      ..color = Colors.white.withValues(alpha: 0.28 + pulse * 0.12);

    final scanRect = Rect.fromCenter(
      center: platformCenter.translate(
        math.sin(animationValue * math.pi * 2) * 8,
        0,
      ),
      width: platformRect.width * (0.42 + pulse * 0.08),
      height: platformRect.height * (0.30 + pulse * 0.04),
    );
    canvas.drawOval(scanRect, scan);

    _drawPlatformTicks(
      canvas,
      platformRect.deflate(20),
      accent.withValues(alpha: 0.28),
      animationValue * math.pi * 2 * 1.15,
    );

    _drawPlatformTicks(
      canvas,
      platformRect.deflate(44),
      Colors.white.withValues(alpha: 0.34),
      -animationValue * math.pi * 2 * 1.55,
    );
  }

  void _drawFloatingParticles(
    Canvas canvas,
    Size size,
    Offset center,
    double radius,
    double pulse,
  ) {
    final particle = Paint()..style = PaintingStyle.fill;

    for (var i = 0; i < 16; i++) {
      final angle = animationValue * math.pi * 2 * 0.36 + i * (math.pi * 2 / 16);
      final r = radius * (1.00 + (i.isEven ? 0.18 : -0.06));
      final p = Offset(
        center.dx + math.cos(angle) * r,
        center.dy + math.sin(angle) * r + math.sin(animationValue * 2.0 + i) * 3,
      );

      particle.color = i.isEven
          ? Colors.white.withValues(alpha: 0.38 + pulse * 0.10)
          : accent.withValues(alpha: 0.16 + pulse * 0.06);
      canvas.drawCircle(p, i.isEven ? 2.8 : 1.9, particle);
    }

    for (var i = 0; i < 10; i++) {
      final progress = (animationValue + i * 0.137) % 1.0;
      final x = center.dx + math.sin(i * 1.7) * 42;
      final y = size.height * (0.82 - progress * 0.30);
      particle.color = Colors.white.withValues(alpha: (1.0 - progress) * 0.30);
      canvas.drawCircle(Offset(x, y), 1.6 + (i % 3) * 0.45, particle);
    }
  }

  void _drawOrbitDots(
    Canvas canvas,
    Offset center,
    double radius,
    double rotation,
    Color color, {
    required int dotCount,
    required double dotRadius,
  }) {
    final paint = Paint()
      ..style = PaintingStyle.fill
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 1.0)
      ..color = color;

    for (var i = 0; i < dotCount; i++) {
      final angle = rotation + i * math.pi * 2 / dotCount;
      final dot = Offset(
        center.dx + math.cos(angle) * radius,
        center.dy + math.sin(angle) * radius,
      );
      canvas.drawCircle(dot, dotRadius, paint);
    }
  }

  void _drawSegmentRing(
    Canvas canvas,
    Offset center,
    double radius,
    Color color,
    double rotation, {
    required int segmentCount,
    required double sweepFactor,
    required double strokeWidth,
    required int skipEvery,
  }) {
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeWidth = strokeWidth
      ..color = color;

    final rect = Rect.fromCircle(center: center, radius: radius);
    final segmentSweep = (math.pi * 2 / segmentCount) * sweepFactor;

    for (var i = 0; i < segmentCount; i++) {
      if (i % skipEvery == 0) continue;
      final start = rotation + i * (math.pi * 2 / segmentCount);
      canvas.drawArc(rect, start, segmentSweep, false, paint);
    }
  }

  void _drawPlatformTicks(
    Canvas canvas,
    Rect rect,
    Color color,
    double rotation,
  ) {
    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.55
      ..strokeCap = StrokeCap.round
      ..color = color;

    const step = 16;
    for (var i = 0; i < 360; i += step) {
      if (i % 64 == 0) continue;
      final start = rotation + i * math.pi / 180;
      canvas.drawArc(rect, start, 5 * math.pi / 180, false, paint);
    }
  }

  @override
  bool shouldRepaint(covariant _ArmiHudOverlayPainter oldDelegate) {
    return oldDelegate.accent != accent ||
        oldDelegate.animationValue != animationValue ||
        oldDelegate.beamOffsetXFactor != beamOffsetXFactor;
  }
}
