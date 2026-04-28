import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import 'animated_pressable.dart';
import 'armi_screen_metrics.dart';
import 'armi_status_card.dart';

/// 인식한 요청을 큰 카드로 보여주고 예/아니오 선택을 받는 컴포넌트.
class ArmiConfirmCard extends StatelessWidget {
  const ArmiConfirmCard({
    super.key,
    required this.metrics,
    required this.requestLabel,
    required this.onYes,
    required this.onNo,
  });

  final ArmiScreenMetrics metrics;
  final String requestLabel;
  final VoidCallback onYes;
  final VoidCallback onNo;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        ArmiSurfaceCard(
          metrics: metrics,
          backgroundColor: ArmiColors.primaryTint,
          child: Row(
            children: [
              Container(
                width: metrics.promptIconCircle,
                height: metrics.promptIconCircle,
                decoration: const BoxDecoration(
                  color: Colors.white,
                  shape: BoxShape.circle,
                ),
                child: Icon(
                  Icons.format_quote_rounded,
                  color: ArmiColors.primary,
                  size: metrics.promptIconCircle * 0.5,
                ),
              ),
              SizedBox(width: metrics.smallGap),
              Expanded(
                child: Text(
                  requestLabel,
                  style: TextStyle(
                    fontSize: metrics.promptTextSize * 1.1,
                    fontWeight: FontWeight.w800,
                    color: ArmiColors.primaryDeep,
                    height: 1.3,
                    letterSpacing: -0.5,
                  ),
                ),
              ),
            ],
          ),
        ),
        SizedBox(height: metrics.cardGap),
        Row(
          children: [
            Expanded(
              child: _ConfirmButton(
                metrics: metrics,
                label: '아니에요',
                icon: Icons.close_rounded,
                onTap: onNo,
                isPrimary: false,
              ),
            ),
            SizedBox(width: metrics.cardGap),
            Expanded(
              flex: 2,
              child: _ConfirmButton(
                metrics: metrics,
                label: '네, 맞아요',
                icon: Icons.check_rounded,
                onTap: onYes,
                isPrimary: true,
              ),
            ),
          ],
        ),
      ],
    );
  }
}

class _ConfirmButton extends StatelessWidget {
  const _ConfirmButton({
    required this.metrics,
    required this.label,
    required this.icon,
    required this.onTap,
    required this.isPrimary,
  });

  final ArmiScreenMetrics metrics;
  final String label;
  final IconData icon;
  final VoidCallback onTap;
  final bool isPrimary;

  @override
  Widget build(BuildContext context) {
    final bg = isPrimary ? ArmiColors.primary : Colors.white;
    final fg = isPrimary ? Colors.white : ArmiColors.textSecondary;
    final border = isPrimary
        ? null
        : Border.all(color: ArmiColors.border, width: 1.6);

    return AnimatedPressable(
      onTap: onTap,
      child: Container(
        height: metrics.singleActionHeight,
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(metrics.singleActionHeight * 0.5),
          border: border,
          boxShadow: isPrimary
              ? [
                  BoxShadow(
                    color: ArmiColors.primary.withValues(alpha: 0.24),
                    blurRadius: 22,
                    offset: const Offset(0, 10),
                  ),
                ]
              : null,
        ),
        alignment: Alignment.center,
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: metrics.actionTextSize * 0.95, color: fg),
            SizedBox(width: metrics.smallGap * 0.6),
            Text(
              label,
              style: TextStyle(
                fontSize: metrics.actionTextSize * 0.92,
                fontWeight: FontWeight.w800,
                color: fg,
                letterSpacing: -0.5,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
