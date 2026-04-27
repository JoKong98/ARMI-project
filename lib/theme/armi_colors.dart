import 'package:flutter/material.dart';

class ArmiColors {
  const ArmiColors._();

  static const Color pageBackground = Color(0xFFEAF2FB);
  static const Color background = Color(0xFFFFFFFF);
  static const Color backgroundSoft = Color(0xFFF7FAFF);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceSoft = Color(0xFFF4F8FF);

  static const Color primary = Color(0xFF1E6FFF);
  static const Color primaryDeep = Color(0xFF154BCB);
  static const Color primaryLight = Color(0xFFCFE1FF);
  static const Color primaryTint = Color(0xFFE8F1FF);
  static const Color iconCircle = Color(0xFFEAF2FF);

  static const Color nurseCall = Color(0xFFFFB321);
  static const Color nurseCallSoft = Color(0xFFFFF6E1);
  static const Color warning = Color(0xFFFF8A65);
  static const Color emergency = Color(0xFFFF6B6B);

  static const Color textPrimary = Color(0xFF194086);
  static const Color textSecondary = Color(0xFF496DAB);
  static const Color textMuted = Color(0xFF7C96BF);

  static const Color border = Color(0xFFD9E6FF);
  static const Color shadow = Color(0x1F7DA7E8);
}

extension ArmiColorOpacity on Color {
  Color withAlphaValue(double value) => withValues(alpha: value);
}
