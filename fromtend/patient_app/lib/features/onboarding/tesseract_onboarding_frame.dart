import 'dart:ui';

import 'package:flutter/material.dart';

import '../../widgets/armi_avatar_webview.dart';
import '../../widgets/armi_hud_background.dart';
import '../../widgets/voice_wave_bar.dart';

class TesseractOnboardingFrame extends StatelessWidget {
  const TesseractOnboardingFrame({
    super.key,
    required this.accent,
    required this.animationValue,
    required this.avatarState,
    required this.cardChild,
    this.avatarKey,
    this.bottomChild,
    this.title = 'ARMI',
  });

  final Color accent;
  final double animationValue;
  final String avatarState;
  final Widget cardChild;
  final Widget? bottomChild;
  final GlobalKey<ArmiAvatarWebViewState>? avatarKey;
  final String title;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFFF4F8FC),
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final width = constraints.maxWidth;
            final height = constraints.maxHeight;
            final outerPadding = width * 0.02;
            final avatarSize = width >= 1200 ? width * 0.44 : width * 0.52;
            final cardWidth = width >= 1200 ? width * 0.30 : width * 0.34;

            return Padding(
              padding: EdgeInsets.all(outerPadding),
              child: Container(
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(36),
                  boxShadow: [
                    BoxShadow(
                      color: accent.withValues(alpha: 0.06),
                      blurRadius: 32,
                      offset: const Offset(0, 16),
                    ),
                  ],
                ),
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(36),
                  child: Stack(
                    children: [
                      Positioned.fill(
                        child: ArmiHudBackground(
                          accent: accent,
                          animationValue: animationValue,
                        ),
                      ),
                      Positioned(
                        left: 38,
                        top: 30,
                        child: Row(
                          children: [
                            Text(
                              title,
                              style: const TextStyle(
                                fontSize: 34,
                                fontWeight: FontWeight.w900,
                                color: Color(0xFF1E5DFF),
                                letterSpacing: -0.8,
                              ),
                            ),
                            const SizedBox(width: 18),
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 14,
                                vertical: 10,
                              ),
                              decoration: BoxDecoration(
                                color: Colors.white.withValues(alpha: 0.80),
                                borderRadius: BorderRadius.circular(999),
                                border: Border.all(
                                  color: const Color(0xFFDCEAF7),
                                ),
                              ),
                              child: const Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Icon(
                                    Icons.circle,
                                    size: 10,
                                    color: Color(0xFF1AB06B),
                                  ),
                                  SizedBox(width: 8),
                                  Text(
                                    '연결됨',
                                    style: TextStyle(
                                      fontSize: 16,
                                      fontWeight: FontWeight.w700,
                                      color: Color(0xFF1C2B3A),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                      Positioned(
                        left: width * 0.07,
                        top: height * 0.16,
                        width: avatarSize,
                        height: avatarSize,
                        child: ArmiAvatarWebView(
                          key: avatarKey,
                          initialState: avatarState,
                        ),
                      ),
                      Positioned(
                        right: 34,
                        top: 120,
                        width: cardWidth,
                        bottom: bottomChild == null ? 46 : 168,
                        child: _GlassCard(child: cardChild),
                      ),
                      if (bottomChild != null)
                        Positioned(
                          left: 38,
                          right: 38,
                          bottom: 28,
                          height: 110,
                          child: bottomChild!,
                        ),
                    ],
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}

class _GlassCard extends StatelessWidget {
  const _GlassCard({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(34),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 24, sigmaY: 24),
        child: Container(
          padding: const EdgeInsets.all(28),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(34),
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [
                Colors.white.withValues(alpha: 0.84),
                Colors.white.withValues(alpha: 0.58),
              ],
            ),
            border: Border.all(
              color: Colors.white.withValues(alpha: 0.86),
              width: 1.2,
            ),
            boxShadow: const [
              BoxShadow(
                color: Color(0x0F0B3A72),
                blurRadius: 28,
                offset: Offset(0, 16),
              ),
            ],
          ),
          child: child,
        ),
      ),
    );
  }
}

class TesseractBottomVoiceBar extends StatelessWidget {
  const TesseractBottomVoiceBar({
    super.key,
    required this.accent,
    required this.animationValue,
    this.onTap,
  });

  final Color accent;
  final double animationValue;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: VoiceWaveBar(
        accent: accent,
        animationValue: animationValue,
      ),
    );
  }
}
