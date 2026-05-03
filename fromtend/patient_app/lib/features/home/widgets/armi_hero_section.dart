import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import '../models/assistant_ui_state.dart';
import 'adaptive_ai_core.dart';
import 'armi_emotion_bubble.dart';
import 'armi_listening_pulse.dart';
import 'armi_screen_metrics.dart';

/// 좌측 텍스트 + 우측 캐릭터의 hero 영역.
/// [isSleeping] 시 로봇 위에 어두운 오버레이 + ZZZ 부유 효과.
/// [bubble] 이 있으면 로봇 위에 말풍선이 스프링 애니메이션으로 등장.
class ArmiHeroSection extends StatelessWidget {
  const ArmiHeroSection({
    super.key,
    required this.metrics,
    required this.state,
    required this.headline,
    this.subtitle,
    this.helper,
    this.primaryAction,
    this.statusChips = const [],
    this.compactCharacter = false,
    this.isSleeping = false,
    this.bubble,
    this.onBubbleDismissed,
  });

  final ArmiScreenMetrics metrics;
  final AssistantUiState state;
  final String headline;
  final String? subtitle;
  final Widget? helper;
  final Widget? primaryAction;
  final List<String> statusChips;
  final bool compactCharacter;

  /// 수면 상태 — 로봇 위에 dim 오버레이 + ZZZ 부유.
  final bool isSleeping;

  /// null 이 아니면 로봇 위에 말풍선 표시.
  final EmotionBubbleData? bubble;
  final VoidCallback? onBubbleDismissed;

  @override
  Widget build(BuildContext context) {
    final isListening = state == AssistantUiState.listening;

    return LayoutBuilder(
      builder: (context, c) {
        final h = c.maxHeight;
        final robotSize = (h > 0)
            ? (compactCharacter ? h * 0.86 : h * 1.02)
            : metrics.characterSize;
        final displayScale = compactCharacter ? 2.0 : 2.35;

        final useColumn = metrics.isCompact;

        return Flex(
          direction: useColumn ? Axis.vertical : Axis.horizontal,
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            // ── 좌측: 텍스트 컬럼 ──────────────────────────────────────
            Flexible(
              flex: useColumn ? 0 : 40,
              child: Padding(
                padding: EdgeInsets.only(
                  left: metrics.heroInset,
                  bottom: useColumn ? metrics.sectionGap : 0,
                ),
                child: Column(
                  mainAxisAlignment:
                      useColumn ? MainAxisAlignment.start : MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisSize: MainAxisSize.min,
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
                            color: isSleeping
                                ? ArmiColors.textMuted
                                : ArmiColors.textSecondary,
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
                    if (statusChips.isNotEmpty) ...[
                      SizedBox(height: metrics.helperGap * 0.8),
                      Wrap(
                        spacing: metrics.smallGap,
                        runSpacing: metrics.smallGap,
                        children: [
                          for (final chip in statusChips)
                            _StatusChip(
                              metrics: metrics,
                              label: chip,
                            ),
                        ],
                      ),
                    ],
                    if (primaryAction != null) ...[
                      SizedBox(height: metrics.helperGap),
                      primaryAction!,
                    ],
                  ],
                ),
              ),
            ),

            // ── 우측: 캐릭터 + 버블/ZZZ ────────────────────────────────
            Flexible(
              flex: useColumn ? 0 : 48,
              child: Align(
                alignment: useColumn ? Alignment.center : const Alignment(0.08, 0.0),
                child: Stack(
                  alignment: Alignment.center,
                  clipBehavior: Clip.none,
                  children: [
                    // 로봇 + pulse ring (수면 시 opacity 감소)
                    RepaintBoundary(
                      child: AnimatedOpacity(
                        opacity: isSleeping ? 0.45 : 1.0,
                        duration: const Duration(milliseconds: 600),
                        child: ArmiListeningPulse(
                          active: isListening,
                          size: robotSize,
                          child: Transform.scale(
                            scale: displayScale,
                            child: SizedBox(
                              width: robotSize,
                              height: robotSize,
                              child: AdaptiveAiCore(
                                state: state,
                                size: robotSize,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),

                    // ZZZ 부유 (수면 시)
                    if (isSleeping)
                      Positioned(
                        bottom: robotSize,
                        left: 0,
                        right: 0,
                        child: Center(
                          child: _ZzzFloat(robotSize: robotSize),
                        ),
                      ),

                    // 감정 버블 (깨어 있을 때)
                    if (bubble != null && !isSleeping)
                      Positioned(
                        bottom: robotSize,
                        left: 0,
                        right: 0,
                        child: Center(
                          child: Padding(
                            padding: EdgeInsets.only(bottom: robotSize * 0.04),
                            child: ArmiEmotionBubble(
                              key: ValueKey(bubble!.id),
                              data: bubble!,
                              robotSize: robotSize,
                              onDismissed: onBubbleDismissed,
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
            ),
          ],
        );
      },
    );
  }
}

class _StatusChip extends StatelessWidget {
  const _StatusChip({
    required this.metrics,
    required this.label,
  });

  final ArmiScreenMetrics metrics;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: metrics.helperHorizontalPadding * 0.86,
        vertical: metrics.helperVerticalPadding * 0.76,
      ),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(
          color: ArmiColors.primary.withValues(alpha: 0.18),
        ),
      ),
      child: Text(
        label,
        style: TextStyle(
          fontSize: metrics.helperTextSize * 0.92,
          fontWeight: FontWeight.w700,
          color: ArmiColors.primaryDeep,
          letterSpacing: -0.2,
        ),
      ),
    );
  }
}

// ── ZZZ 부유 위젯 ────────────────────────────────────────────────────────────

class _ZzzFloat extends StatefulWidget {
  const _ZzzFloat({required this.robotSize});
  final double robotSize;

  @override
  State<_ZzzFloat> createState() => _ZzzFloatState();
}

class _ZzzFloatState extends State<_ZzzFloat> with TickerProviderStateMixin {
  late final List<AnimationController> _ctrls;

  static const _delays = [0, 700, 1400];

  @override
  void initState() {
    super.initState();
    _ctrls = List.generate(3, (i) {
      final ctrl = AnimationController(
        vsync: this,
        duration: const Duration(milliseconds: 2200),
      );
      Future.delayed(Duration(milliseconds: _delays[i]), () {
        if (mounted) ctrl.repeat();
      });
      return ctrl;
    });
  }

  @override
  void dispose() {
    for (final c in _ctrls) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final rs = widget.robotSize;
    final baseSize = (rs * 0.085).clamp(12.0, 36.0);

    // 3개의 Z를 오른쪽 상단 대각선으로 배치
    final configs = [
      (size: baseSize * 0.65, dx: 0.0, dy: 0.0),
      (size: baseSize * 0.82, dx: baseSize * 0.7, dy: -baseSize * 0.4),
      (size: baseSize * 1.0, dx: baseSize * 1.5, dy: -baseSize * 0.9),
    ];

    return SizedBox(
      width: baseSize * 3.5,
      height: baseSize * 3.5,
      child: Stack(
        clipBehavior: Clip.none,
        children: List.generate(3, (i) {
          final cfg = configs[i];
          return AnimatedBuilder(
            animation: _ctrls[i],
            builder: (_, __) {
              final t = _ctrls[i].value;
              final opacity = (t < 0.15
                      ? t / 0.15
                      : t > 0.65
                          ? 1.0 - (t - 0.65) / 0.35
                          : 1.0)
                  .clamp(0.0, 1.0);
              final rise = t * baseSize * 1.8;

              return Positioned(
                left: cfg.dx,
                bottom: cfg.dy + rise,
                child: Opacity(
                  opacity: opacity,
                  child: Text(
                    'Z',
                    style: TextStyle(
                      fontSize: cfg.size,
                      fontWeight: FontWeight.w900,
                      color: ArmiColors.primaryLight,
                      letterSpacing: 0,
                    ),
                  ),
                ),
              );
            },
          );
        }),
      ),
    );
  }
}

// ── 공통 UI 부품 ─────────────────────────────────────────────────────────────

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
