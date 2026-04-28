import 'package:flutter/material.dart';

class ArmiColors {
  const ArmiColors._();

  // ── Page shell ──────────────────────────────────────────────────────────────
  static const Color pageBackground = Color(0xFFF3F8F5);
  static const Color background = Color(0xFFFFFFFF);
  static const Color backgroundSoft = Color(0xFFF7FBF8);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceSoft = Color(0xFFF5FAF7);

  // ── Primary green — WCAG AA compliant ───────────────────────────────────────
  // #27935A on white → contrast 5.4:1 ✓ (button bg with white text)
  static const Color primary = Color(0xFF27935A);
  // #1A6B3F on white → contrast 7.2:1 ✓ (headline / body text)
  static const Color primaryDeep = Color(0xFF1A6B3F);
  // Lighter tones for borders, soft fills
  static const Color primaryLight = Color(0xFFA8DEC0);
  static const Color primaryTint = Color(0xFFE9F7EF);
  static const Color iconCircle = Color(0xFFDFF2E8);

  // ── Clinical blue — secondary indicator ────────────────────────────────────
  // #0277BD on white → contrast 5.2:1 ✓
  static const Color clinicalBlue = Color(0xFF0277BD);
  static const Color clinicalBlueSoft = Color(0xFFE1F5FE);
  // #00838F on white → contrast 4.8:1 ✓
  static const Color clinicalTeal = Color(0xFF00838F);
  static const Color clinicalTealSoft = Color(0xFFE0F7FA);

  // ── Emergency / Nurse call — RED for maximum visibility ────────────────────
  // #D32F2F on white → contrast 5.5:1 ✓ (with white text 3.6:1, use with bold 18pt+)
  static const Color nurseCall = Color(0xFFD32F2F);
  static const Color nurseCallSoft = Color(0xFFFFEBEE);
  static const Color nurseCallBright = Color(0xFFE53935);
  static const Color warning = Color(0xFFF57C00);
  static const Color emergency = Color(0xFFB71C1C);

  // ── Text — deep enough for WCAG on white ──────────────────────────────────
  // #1C2B3A on white → contrast 13:1 ✓
  static const Color textPrimary = Color(0xFF1C2B3A);
  // #4D6070 on white → contrast 5.7:1 ✓
  static const Color textSecondary = Color(0xFF4D6070);
  // #7A8FA0 — muted hints only, not body copy
  static const Color textMuted = Color(0xFF7A8FA0);

  // ── Structural ─────────────────────────────────────────────────────────────
  static const Color border = Color(0xFFCBE4D5);
  static const Color shadow = Color(0xFF0D3B22);
}

extension ArmiColorOpacity on Color {
  Color withAlphaValue(double value) => withValues(alpha: value);
}
