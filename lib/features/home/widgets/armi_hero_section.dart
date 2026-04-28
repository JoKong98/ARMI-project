import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import '../models/assistant_ui_state.dart';
import 'adaptive_ai_core.dart';
import 'armi_listening_pulse.dart';
import 'armi_screen_metrics.dart';

/// 좌측 텍스트 + 우측 캐릭터의 hero 영역.
/// listening 상태일 때 캐릭터 주변에 pulse ring이 자동 활성화.
class ArmiHeroSection extends StatelessWidget {
  const ArmiHeroSection({
    super.key,
    required this.metrics,
    required this.state,
    required this.headline,
    this.subtitle,
    this.helper,
    this.primaryAction,
    this.compactCharacter = false,
  });

  final ArmiScreenMetrics metrics;
  final AssistantUiState state;
  final String headline;
  final String? subtitle;
  final Widget? helper;
  final Widget? primaryAction;
  final bool compactCharacter;

  @override
  Widget build(BuildContext context) {
    final isListening = state == AssistantUiState.listening;

    return LayoutBuilder(
      builder: (context, c) {
        final h = c.maxHeight;
        final robotSize = (h > 0)
            ? (compactCharacter ? h * 0.80 : h * 0.96)
            : metrics.characterSize;

        return Row(
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            Expanded(
              flex: 40,
              child: Padding(
                padding: EdgeInsets.only(left: metrics.heroInset),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    AnimatedSwitcher(
                      duration: const Duration(milliseconds: 360),
                      switchInCurve: Curves.easeOutCubic,
                      switchOutCurve: Curves.easeInCubic,
                      transitionBuilder: (child, anim) => FadeTransition(
                        opacity: anim,
                        child: SlideTransition(
                          position: Tween<Offset>(
                            begin: const Offset(0, 0.06),
                            end: Offset.zero,
                          ).animate(anim),
                          child: child,
                        ),
                      ),
                      child: Text(
                        headline,
                        key: ValueKey(headline),
                        style: TextStyle(
                          fontSize: metrics.heroTitleSize,
                          fontWeight: FontWeight.w800,
                          height: 1.06,
                          color: ArmiColors.primaryDeep,
                          letterSpacing: -1.6,
                        ),
                      ),
                    ),
                    if (subtitle != null) ...[
                      SizedBox(height: metrics.textGap),
                      AnimatedSwitcher(
                        duration: const Duration(milliseconds: 320),
                        switchInCurve: Curves.easeOutCubic,
                        child: Text(
                          subtitle!,
                          key: ValueKey(subtitle),
                          style: TextStyle(
                            fontSize: metrics.heroSubtitleSize,
                            fontWeight: FontWeight.w500,
                            color: ArmiColors.textSecondary,
                            height: 1.45,
                            letterSpacing: -0.3,
                          ),
                        ),
                      ),
                    ],
                    if (helper != null) ...[
                      SizedBox(height: metrics.helperGap),
                      helper!,
                    ],
                    if (primaryAction != null) ...[
                      SizedBox(height: metrics.helperGap),
                      primaryAction!,
                    ],
                  ],
                ),
              ),
            ),
            Expanded(
              flex: 48,
              child: Center(
                child: RepaintBoundary(
                  child: ArmiListeningPulse(
                    active: isListening,
                    size: robotSize,
                    child: SizedBox(
                      width: robotSize,
                      height: robotSize,
                      child: AdaptiveAiCore(state: state, size: robotSize),
                    ),
                  ),
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}

/// 듣는 중 화면에서 노출되는 예시 칩.
class ArmiHelperChip extends StatelessWidget {
  const ArmiHelperChip({
    super.key,
    required this.metrics,
    required this.label,
    required this.icon,
  });

  final ArmiScreenMetrics metrics;
  final String label;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: metrics.helperHorizontalPadding,
        vertical: metrics.helperVerticalPadding,
      ),
      decoration: BoxDecoration(
        color: ArmiColors.primaryTint,
        borderRadius: BorderRadius.circular(999),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.shadow.withValues(alpha: 0.06),
            blurRadius: 16,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: metrics.helperIconCircle,
            height: metrics.helperIconCircle,
            decoration: const BoxDecoration(
              shape: BoxShape.circle,
              color: ArmiColors.iconCircle,
            ),
            child: Icon(
              icon,
              color: ArmiColors.primary,
              size: metrics.helperIconCircle * 0.52,
            ),
          ),
          SizedBox(width: metrics.smallGap),
          Text(
            label,
            style: TextStyle(
              fontSize: metrics.helperTextSize,
              fontWeight: FontWeight.w700,
              color: ArmiColors.primaryDeep,
              letterSpacing: -0.3,
            ),
          ),
        ],
      ),
    );
  }
}
