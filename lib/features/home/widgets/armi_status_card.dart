import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import 'armi_screen_metrics.dart';

/// 라운드 + 부드러운 그림자가 있는 기본 표면 카드.
class ArmiSurfaceCard extends StatelessWidget {
  const ArmiSurfaceCard({
    super.key,
    required this.metrics,
    required this.child,
    this.backgroundColor = Colors.white,
  });

  final ArmiScreenMetrics metrics;
  final Widget child;
  final Color backgroundColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: EdgeInsets.symmetric(
        horizontal: metrics.surfacePaddingX,
        vertical: metrics.surfacePaddingY,
      ),
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: BorderRadius.circular(metrics.surfaceRadius),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.shadow.withValues(alpha: 0.07),
            blurRadius: 28,
            offset: const Offset(0, 10),
          ),
        ],
      ),
      child: child,
    );
  }
}

/// 좌측 아이콘 원 + 우측 본문의 안내 카드.
class ArmiPromptCard extends StatelessWidget {
  const ArmiPromptCard({
    super.key,
    required this.metrics,
    required this.label,
    required this.icon,
    this.tintColor = ArmiColors.primary,
    this.tintSoft = ArmiColors.primaryTint,
    this.backgroundColor = Colors.white,
  });

  final ArmiScreenMetrics metrics;
  final String label;
  final IconData icon;
  final Color tintColor;
  final Color tintSoft;
  final Color backgroundColor;

  @override
  Widget build(BuildContext context) {
    return ArmiSurfaceCard(
      metrics: metrics,
      backgroundColor: backgroundColor,
      child: Row(
        children: [
          Container(
            width: metrics.promptIconCircle,
            height: metrics.promptIconCircle,
            decoration: BoxDecoration(
              color: tintSoft,
              shape: BoxShape.circle,
            ),
            child: Icon(
              icon,
              color: tintColor,
              size: metrics.promptIconCircle * 0.48,
            ),
          ),
          SizedBox(width: metrics.smallGap),
          Expanded(
            child: Text(
              label,
              style: TextStyle(
                fontSize: metrics.promptTextSize,
                fontWeight: FontWeight.w600,
                color: ArmiColors.textPrimary,
                height: 1.4,
                letterSpacing: -0.5,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// 직접 입력 텍스트 카드.
class ArmiInputCard extends StatelessWidget {
  const ArmiInputCard({
    super.key,
    required this.metrics,
    required this.controller,
    this.hint = '예: 어제 수술한 부위가 조금 아파요',
  });

  final ArmiScreenMetrics metrics;
  final TextEditingController controller;
  final String hint;

  @override
  Widget build(BuildContext context) {
    return ArmiSurfaceCard(
      metrics: metrics,
      child: TextField(
        controller: controller,
        maxLines: 4,
        style: TextStyle(
          fontSize: metrics.inputTextSize,
          fontWeight: FontWeight.w500,
          color: ArmiColors.textPrimary,
          height: 1.5,
        ),
        decoration: InputDecoration(
          border: InputBorder.none,
          hintText: hint,
          hintStyle: TextStyle(
            fontSize: metrics.inputTextSize,
            fontWeight: FontWeight.w400,
            color: ArmiColors.textMuted,
            height: 1.5,
          ),
        ),
      ),
    );
  }
}
