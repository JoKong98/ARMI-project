import 'package:flutter/material.dart';

class ArmiColors {
  const ArmiColors._();

  static const Color pageBackground = Color(0xFFF4F9FF);
  static const Color background = Color(0xFFFFFFFF);
  static const Color backgroundSoft = Color(0xFFF8FBFF);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceSoft = Color(0xFFF5FAFF);

  static const Color primary = Color(0xFF78B6FF);
  static const Color primaryDeep = Color(0xFF2F80D8);
  static const Color primaryLight = Color(0xFFB9DCFF);
  static const Color primaryTint = Color(0xFFEEF7FF);
  static const Color iconCircle = Color(0xFFDDEEFF);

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

  static const Color border = Color(0xFFB9DCFF);
  static const Color shadow = Color(0xFF2F80D8);
}

extension ArmiColorOpacity on Color {
  Color withAlphaValue(double value) => withValues(alpha: value);
}
