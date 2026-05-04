import 'dart:ui';

import 'package:flutter/material.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import 'onboarding_reveal_line.dart';

class TesseractOnboardingShell extends StatelessWidget {
  const TesseractOnboardingShell({
    super.key,
    required this.avatarState,
    required this.title,
    required this.subtitle,
    required this.content,
    this.footer,
    this.avatarKey,
    this.onBack,
  });

  final String avatarState;
  final String title;
  final String subtitle;
  final Widget content;
  final Widget? footer;
  final GlobalKey<ArmiAvatarWebViewState>? avatarKey;
  final VoidCallback? onBack;

  @override
  Widget build(BuildContext context) {
    final accent = _accentForState(avatarState);

    return Scaffold(
      backgroundColor: const Color(0xFFF6FAFF),
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final compact = constraints.maxWidth < 1100;
            final horizontal = compact ? 20.0 : 30.0;
            final avatarSize = compact ? 360.0 : 520.0;

            return Padding(
              padding: EdgeInsets.fromLTRB(horizontal, 22, horizontal, 22),
              child: DecoratedBox(
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(compact ? 28 : 36),
                  border: Border.all(
                    color: ArmiColors.clinicalBlueSoft.withValues(alpha: 0.55),
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: accent.withValues(alpha: 0.08),
                      blurRadius: 48,
                      spreadRadius: 2,
                      offset: const Offset(0, 18),
                    ),
                  ],
                ),
                child: Stack(
                  children: [
                    const Positioned.fill(child: _AmbientGridBackground()),
                    Positioned.fill(
                      child: DecoratedBox(
                        decoration: BoxDecoration(
                          gradient: RadialGradient(
                            center: const Alignment(-0.22, -0.04),
                            radius: 1.06,
                            colors: [
                              accent.withValues(alpha: 0.12),
                              accent.withValues(alpha: 0.04),
                              Colors.white,
                            ],
                            stops: const [0.0, 0.38, 1.0],
                          ),
                        ),
                      ),
                    ),
                    Positioned(
                      left: horizontal,
                      right: horizontal,
                      top: 18,
                      child: _ShellHeader(
                        compact: compact,
                        onBack: onBack,
                      ),
                    ),
                    Padding(
                      padding: EdgeInsets.fromLTRB(
                        horizontal,
                        compact ? 84 : 96,
                        horizontal,
                        compact ? 18 : 24,
                      ),
                      child: Row(
                        children: [
                          Expanded(
                            flex: compact ? 7 : 8,
                            child: Stack(
                              alignment: Alignment.center,
                              children: [
                                _HudHalo(
                                  accent: accent,
                                  compact: compact,
                                ),
                                SizedBox(
                                  width: avatarSize,
                                  height: avatarSize,
                                  child: ArmiAvatarWebView(
                                    key: avatarKey,
                                    initialState: avatarState,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          SizedBox(width: compact ? 18 : 28),
                          Expanded(
                            flex: compact ? 5 : 4,
                            child: ClipRRect(
                              borderRadius:
                                  BorderRadius.circular(compact ? 28 : 34),
                              child: BackdropFilter(
                                filter: ImageFilter.blur(
                                  sigmaX: 18,
                                  sigmaY: 18,
                                ),
                                child: Container(
                                  padding: EdgeInsets.all(compact ? 24 : 30),
                                  decoration: BoxDecoration(
                                    color: Colors.white.withValues(alpha: 0.66),
                                    borderRadius: BorderRadius.circular(
                                      compact ? 28 : 34,
                                    ),
                                    border: Border.all(
                                      color: Colors.white.withValues(alpha: 0.82),
                                      width: 1.3,
                                    ),
                                    boxShadow: [
                                      BoxShadow(
                                        color: accent.withValues(alpha: 0.09),
                                        blurRadius: 36,
                                        offset: const Offset(0, 14),
                                      ),
                                    ],
                                  ),
                                  child: Column(
                                    crossAxisAlignment:
                                        CrossAxisAlignment.start,
                                    children: [
                                      OnboardingRevealLine(
                                        child: Text(
                                          title,
                                          style: TextStyle(
                                            fontSize: compact ? 34 : 42,
                                            fontWeight: FontWeight.w800,
                                            color: ArmiColors.textPrimary,
                                            letterSpacing: -1.2,
                                            height: 1.14,
                                          ),
                                        ),
                                      ),
                                      const SizedBox(height: 12),
                                      OnboardingRevealLine(
                                        delay:
                                            const Duration(milliseconds: 120),
                                        child: Text(
                                          subtitle,
                                          style: TextStyle(
                                            fontSize: compact ? 17 : 20,
                                            fontWeight: FontWeight.w600,
                                            color: ArmiColors.textSecondary,
                                            height: 1.5,
                                          ),
                                        ),
                                      ),
                                      SizedBox(height: compact ? 24 : 30),
                                      Expanded(
                                        child: SingleChildScrollView(
                                          physics:
                                              const BouncingScrollPhysics(),
                                          child: content,
                                        ),
                                      ),
                                      if (footer != null) ...[
                                        SizedBox(height: compact ? 16 : 20),
                                        footer!,
                                      ],
                                    ],
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}

class _ShellHeader extends StatelessWidget {
  const _ShellHeader({
    required this.compact,
    required this.onBack,
  });

  final bool compact;
  final VoidCallback? onBack;

  @override
  Widget build(BuildContext context) {
    final title = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          'ARMI',
          style: TextStyle(
            fontSize: compact ? 28 : 36,
            fontWeight: FontWeight.w800,
            color: ArmiColors.textPrimary,
            letterSpacing: -0.8,
          ),
        ),
        const SizedBox(height: 6),
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.72),
            borderRadius: BorderRadius.circular(999),
            border: Border.all(color: ArmiColors.border.withValues(alpha: 0.9)),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 8,
                height: 8,
                decoration: const BoxDecoration(
                  color: ArmiColors.primary,
                  shape: BoxShape.circle,
                ),
              ),
              const SizedBox(width: 8),
              Text(
                '연결됨',
                style: TextStyle(
                  fontSize: compact ? 14 : 16,
                  fontWeight: FontWeight.w700,
                  color: ArmiColors.textPrimary,
                ),
              ),
            ],
          ),
        ),
      ],
    );

    if (onBack == null) {
      return title;
    }

    return Row(
      children: [
        title,
        const Spacer(),
        IconButton.filledTonal(
          onPressed: onBack,
          style: IconButton.styleFrom(
            backgroundColor: Colors.white.withValues(alpha: 0.82),
            foregroundColor: ArmiColors.textPrimary,
          ),
          icon: const Icon(Icons.arrow_back_rounded),
        ),
      ],
    );
  }
}

class _HudHalo extends StatelessWidget {
  const _HudHalo({
    required this.accent,
    required this.compact,
  });

  final Color accent;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final ringSize = compact ? 430.0 : 620.0;
    final platformWidth = compact ? 400.0 : 560.0;

    return Stack(
      alignment: Alignment.center,
      children: [
        Container(
          width: ringSize,
          height: ringSize,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            gradient: RadialGradient(
              colors: [
                accent.withValues(alpha: 0.16),
                accent.withValues(alpha: 0.04),
                Colors.transparent,
              ],
            ),
          ),
        ),
        Container(
          width: ringSize * 0.94,
          height: ringSize * 0.94,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            border: Border.all(
              color: accent.withValues(alpha: 0.14),
              width: 1.2,
            ),
          ),
        ),
        Container(
          width: ringSize * 0.80,
          height: ringSize * 0.80,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            border: Border.all(
              color: accent.withValues(alpha: 0.10),
              width: 1,
            ),
          ),
        ),
        Positioned(
          bottom: compact ? 56 : 74,
          child: Container(
            width: platformWidth,
            height: compact ? 120 : 150,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(999),
              gradient: RadialGradient(
                colors: [
                  Colors.white.withValues(alpha: 0.75),
                  accent.withValues(alpha: 0.16),
                  Colors.transparent,
                ],
                stops: const [0.0, 0.42, 1.0],
              ),
            ),
          ),
        ),
      ],
    );
  }
}

class _AmbientGridBackground extends StatelessWidget {
  const _AmbientGridBackground();

  @override
  Widget build(BuildContext context) {
    return IgnorePointer(
      child: Stack(
        children: [
          Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: RadialGradient(
                  center: const Alignment(-0.28, -0.18),
                  radius: 1.18,
                  colors: [
                    ArmiColors.primary.withValues(alpha: 0.05),
                    ArmiColors.primaryLight.withValues(alpha: 0.03),
                    Colors.transparent,
                  ],
                  stops: const [0.0, 0.34, 1.0],
                ),
              ),
            ),
          ),
          Positioned.fill(
            child: CustomPaint(
              painter: _AmbientGridPainter(),
            ),
          ),
        ],
      ),
    );
  }
}

class _AmbientGridPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final gridPaint = Paint()
      ..color = ArmiColors.primary.withValues(alpha: 0.035)
      ..strokeWidth = 1;

    const spacing = 34.0;
    for (double x = 0; x <= size.width; x += spacing) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), gridPaint);
    }
    for (double y = 0; y <= size.height; y += spacing) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), gridPaint);
    }

    final circuitPaint = Paint()
      ..color = ArmiColors.primary.withValues(alpha: 0.07)
      ..strokeWidth = 1.2
      ..style = PaintingStyle.stroke;

    final path = Path()
      ..moveTo(size.width * 0.08, size.height * 0.22)
      ..lineTo(size.width * 0.24, size.height * 0.22)
      ..lineTo(size.width * 0.28, size.height * 0.16)
      ..lineTo(size.width * 0.42, size.height * 0.16)
      ..moveTo(size.width * 0.74, size.height * 0.72)
      ..lineTo(size.width * 0.62, size.height * 0.72)
      ..lineTo(size.width * 0.58, size.height * 0.78)
      ..lineTo(size.width * 0.46, size.height * 0.78);
    canvas.drawPath(path, circuitPaint);

    final dotPaint = Paint()
      ..color = ArmiColors.primary.withValues(alpha: 0.10)
      ..style = PaintingStyle.fill;
    for (final point in [
      Offset(size.width * 0.24, size.height * 0.22),
      Offset(size.width * 0.42, size.height * 0.16),
      Offset(size.width * 0.62, size.height * 0.72),
      Offset(size.width * 0.46, size.height * 0.78),
    ]) {
      canvas.drawCircle(point, 3.5, dotPaint);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

Color _accentForState(String state) {
  switch (state) {
    case ArmiAvatarState.listening:
      return const Color(0xFFC39A72);
    case ArmiAvatarState.thinking:
      return const Color(0xFF7C8DFF);
    case ArmiAvatarState.speaking:
      return const Color(0xFF5EA2FF);
    case ArmiAvatarState.searching:
      return const Color(0xFF436BFF);
    case ArmiAvatarState.moving:
      return const Color(0xFFFFB366);
    case ArmiAvatarState.grabbing:
      return const Color(0xFF78D9A6);
    case ArmiAvatarState.alert:
      return const Color(0xFFFF7E7E);
    case ArmiAvatarState.confirm:
      return const Color(0xFF7BD6C8);
    case ArmiAvatarState.confused:
      return const Color(0xFFD9B45C);
    case ArmiAvatarState.idle:
    default:
      return const Color(0xFF8FBFFF);
  }
}
