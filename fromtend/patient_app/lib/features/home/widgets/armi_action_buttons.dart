import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import 'animated_pressable.dart';
import 'armi_screen_metrics.dart';

/// Primary CTA — 캡슐형, 큰 아이콘 원, 굵은 라벨.
class PrimaryActionButton extends StatelessWidget {
  const PrimaryActionButton({
    super.key,
    required this.metrics,
    required this.label,
    required this.icon,
    required this.onTap,
    this.color = ArmiColors.primary,
  });

  final ArmiScreenMetrics metrics;
  final String label;
  final IconData icon;
  final VoidCallback onTap;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return AnimatedPressable(
      onTap: onTap,
      child: Container(
        height: metrics.actionHeight,
        padding: EdgeInsets.symmetric(
          horizontal: metrics.actionHorizontalPadding,
        ),
        decoration: BoxDecoration(
          color: color,
          borderRadius: BorderRadius.circular(metrics.actionHeight * 0.5),
          boxShadow: [
            BoxShadow(
              color: color.withValues(alpha: 0.22),
              blurRadius: 22,
              offset: const Offset(0, 10),
            ),
          ],
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Container(
              width: metrics.actionIconCircle,
              height: metrics.actionIconCircle,
              decoration: const BoxDecoration(
                color: Colors.white,
                shape: BoxShape.circle,
              ),
              child: Icon(
                icon,
                color: color,
                size: metrics.actionIconCircle * 0.52,
              ),
            ),
            SizedBox(width: metrics.smallGap),
            Text(
              label,
              style: TextStyle(
                fontSize: metrics.actionTextSize,
                fontWeight: FontWeight.w800,
                color: Colors.white,
                letterSpacing: -0.7,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Secondary CTA — 외곽선, 차분한 텍스트.
class SecondaryActionButton extends StatelessWidget {
  const SecondaryActionButton({
    super.key,
    required this.metrics,
    required this.label,
    required this.icon,
    required this.onTap,
  });

  final ArmiScreenMetrics metrics;
  final String label;
  final IconData icon;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return AnimatedPressable(
      onTap: onTap,
      child: Container(
        height: metrics.actionHeight,
        padding: EdgeInsets.symmetric(
          horizontal: metrics.actionHorizontalPadding,
        ),
        decoration: BoxDecoration(
          color: Colors.transparent,
          borderRadius: BorderRadius.circular(metrics.actionHeight * 0.5),
          border: Border.all(color: ArmiColors.border, width: 1.6),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              icon,
              size: metrics.secondaryIconSize,
              color: ArmiColors.textSecondary,
            ),
            SizedBox(width: metrics.smallGap * 0.7),
            Text(
              label,
              style: TextStyle(
                fontSize: metrics.actionTextSize * 0.9,
                fontWeight: FontWeight.w600,
                color: ArmiColors.textSecondary,
                letterSpacing: -0.5,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// 단독 가로 풀폭 버튼 — 보통 보조용 ("홈으로", "확인").
class SingleActionButton extends StatelessWidget {
  const SingleActionButton({
    super.key,
    required this.metrics,
    required this.label,
    required this.onTap,
    this.tone = SingleActionTone.soft,
  });

  final ArmiScreenMetrics metrics;
  final String label;
  final VoidCallback onTap;
  final SingleActionTone tone;

  @override
  Widget build(BuildContext context) {
    final isPrimary = tone == SingleActionTone.primary;

    final Color bg = isPrimary ? ArmiColors.primary : ArmiColors.primaryTint;
    final Color fg = isPrimary ? Colors.white : ArmiColors.primaryDeep;

    return AnimatedPressable(
      onTap: onTap,
      child: Container(
        width: double.infinity,
        height: metrics.singleActionHeight,
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(metrics.singleActionHeight * 0.5),
          border: isPrimary
              ? null
              : Border.all(color: ArmiColors.primaryLight, width: 2),
          boxShadow: isPrimary
              ? [
                  BoxShadow(
                    color: ArmiColors.primary.withValues(alpha: 0.22),
                    blurRadius: 20,
                    offset: const Offset(0, 8),
                  ),
                ]
              : null,
        ),
        alignment: Alignment.center,
        child: Text(
          label,
          style: TextStyle(
            fontSize: metrics.actionTextSize,
            fontWeight: FontWeight.w800,
            color: fg,
            letterSpacing: -0.5,
          ),
        ),
      ),
    );
  }
}

enum SingleActionTone { primary, soft }

/// primary + secondary 한 줄 배치
class ActionRow extends StatelessWidget {
  const ActionRow({
    super.key,
    required this.metrics,
    required this.primaryLabel,
    required this.primaryIcon,
    required this.onPrimaryTap,
    required this.secondaryLabel,
    required this.secondaryIcon,
    required this.onSecondaryTap,
    this.primaryColor = ArmiColors.primary,
  });

  final ArmiScreenMetrics metrics;
  final String primaryLabel;
  final IconData primaryIcon;
  final VoidCallback onPrimaryTap;
  final String secondaryLabel;
  final IconData secondaryIcon;
  final VoidCallback onSecondaryTap;
  final Color primaryColor;

  @override
  Widget build(BuildContext context) {
    if (metrics.isCompact) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          PrimaryActionButton(
            metrics: metrics,
            label: primaryLabel,
            icon: primaryIcon,
            onTap: onPrimaryTap,
            color: primaryColor,
          ),
          SizedBox(height: metrics.cardGap),
          SecondaryActionButton(
            metrics: metrics,
            label: secondaryLabel,
            icon: secondaryIcon,
            onTap: onSecondaryTap,
          ),
        ],
      );
    }

    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        PrimaryActionButton(
          metrics: metrics,
          label: primaryLabel,
          icon: primaryIcon,
          onTap: onPrimaryTap,
          color: primaryColor,
        ),
        SizedBox(width: metrics.cardGap),
        SecondaryActionButton(
          metrics: metrics,
          label: secondaryLabel,
          icon: secondaryIcon,
          onTap: onSecondaryTap,
        ),
      ],
    );
  }
}
