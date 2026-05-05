import 'package:flutter/material.dart';

class ArmiColors {
  const ArmiColors._();

  static const Color pageBackground = Color(0xFFF3F8F5);
  static const Color background = Color(0xFFFFFFFF);
  static const Color backgroundSoft = Color(0xFFF7FBF8);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceSoft = Color(0xFFF5FAF7);

  static const Color primary = Color(0xFF27935A);
  static const Color primaryDeep = Color(0xFF1A6B3F);
  static const Color primaryLight = Color(0xFFA8DEC0);
  static const Color primaryTint = Color(0xFFE9F7EF);
  static const Color iconCircle = Color(0xFFDFF2E8);

  static const Color clinicalBlue = Color(0xFF0277BD);
  static const Color clinicalBlueSoft = Color(0xFFE1F5FE);
  static const Color clinicalTeal = Color(0xFF00838F);
  static const Color clinicalTealSoft = Color(0xFFE0F7FA);

  static const Color nurseCall = Color(0xFFD32F2F);
  static const Color nurseCallSoft = Color(0xFFFFEBEE);
  static const Color nurseCallBright = Color(0xFFE53935);
  static const Color warning = Color(0xFFF57C00);
  static const Color emergency = Color(0xFFB71C1C);

  static const Color textPrimary = Color(0xFF1C2B3A);
  static const Color textSecondary = Color(0xFF4D6070);
  static const Color textMuted = Color(0xFF7A8FA0);

  static const Color border = Color(0xFFCBE4D5);
  static const Color shadow = Color(0xFF0D3B22);
}

extension ArmiColorOpacity on Color {
  Color withAlphaValue(double value) => withValues(alpha: value);
}
