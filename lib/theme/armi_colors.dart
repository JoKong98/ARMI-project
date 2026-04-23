import 'package:flutter/material.dart';

class ArmiColors {
  const ArmiColors._();

  static const Color background = Color(0xFFFFFFFF);
  static const Color backgroundSoft = Color(0xFFF7FBFF);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceSoft = Color(0xFFF6FBFF);
  static const Color glassHighlight = Color(0x149FD3F1);

  static const Color primary = Color(0xFF67A9E6);
  static const Color primarySoft = Color(0xFF7FCD95);
  static const Color primaryLight = Color(0xFFC9E6FB);
  static const Color primaryTint = Color(0xFFEEF8FF);
  static const Color highlight = Color(0xFF8FD7A2);

  static const Color textPrimary = Color(0xFF223144);
  static const Color textSecondary = Color(0xFF6C7D90);

  static const Color emergency = Color(0xFFFF3B30);
  static const Color surfaceBorder = Color(0xFFD7E8F3);
  static const Color shadow = Color(0x1F5A7B9A);
}

extension ArmiColorOpacity on Color {
  Color withAlphaValue(double value) => withValues(alpha: value);
}
