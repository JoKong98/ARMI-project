import 'dart:math' as math;
import 'dart:ui';

import 'package:flutter/material.dart';

class VoiceWaveBar extends StatelessWidget {
  const VoiceWaveBar({
    super.key,
    required this.accent,
    required this.animationValue,
  });

  final Color accent;
  final double animationValue;

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(40),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.72),
            borderRadius: BorderRadius.circular(40),
            border: Border.all(color: accent.withValues(alpha: 0.20), width: 1.4),
            boxShadow: [
              BoxShadow(
                color: accent.withValues(alpha: 0.08),
                blurRadius: 24,
                offset: const Offset(0, 12),
              ),
            ],
          ),
          child: Row(
            children: [
              Container(
                width: 76,
                height: 76,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: accent.withValues(alpha: 0.08),
                  border: Border.all(
                    color: accent.withValues(alpha: 0.22),
                  ),
                ),
                child: Icon(Icons.mic_rounded, size: 38, color: accent),
              ),
              const SizedBox(width: 26),
              Expanded(
                child: SizedBox(
                  height: 48,
                  child: CustomPaint(
                    painter: _WavePainter(
                      accent: accent,
                      animationValue: animationValue,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _WavePainter extends CustomPainter {
  _WavePainter({
    required this.accent,
    required this.animationValue,
  });

  final Color accent;
  final double animationValue;

  @override
  void paint(Canvas canvas, Size size) {
    final base = Paint()
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeWidth = 2
      ..color = accent.withValues(alpha: 0.28);

    final baseline = size.height / 2;
    canvas.drawLine(
      Offset(0, baseline),
      Offset(size.width, baseline),
      base..color = accent.withValues(alpha: 0.10),
    );

    final barPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeWidth = 3
      ..color = accent;

    const barCount = 42;
    final step = size.width / barCount;
    for (var i = 0; i < barCount; i++) {
      final normalized = i / (barCount - 1);
      final wave = math.sin(animationValue * 5 + normalized * math.pi * 4);
      final secondary = math.sin(animationValue * 2.6 + normalized * math.pi * 9);
      final amplitude = (wave.abs() * 0.7 + secondary.abs() * 0.3) * size.height * 0.42;
      final x = i * step + step / 2;
      canvas.drawLine(
        Offset(x, baseline - amplitude / 2),
        Offset(x, baseline + amplitude / 2),
        barPaint..color = accent.withValues(alpha: i % 6 == 0 ? 0.95 : 0.72),
      );
    }
  }

  @override
  bool shouldRepaint(covariant _WavePainter oldDelegate) {
    return oldDelegate.accent != accent ||
        oldDelegate.animationValue != animationValue;
  }
}
