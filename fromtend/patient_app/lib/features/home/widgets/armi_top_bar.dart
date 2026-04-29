import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import 'animated_pressable.dart';
import 'armi_screen_metrics.dart';

class ArmiTopBar extends StatelessWidget {
  const ArmiTopBar({
    super.key,
    required this.metrics,
    required this.onNurseCallTap,
    this.roomLabel = '행복병원 | 501호',
    this.statusLabel = '간호 스테이션 연결됨',
  });

  final ArmiScreenMetrics metrics;
  final VoidCallback onNurseCallTap;
  final String roomLabel;
  final String statusLabel;

  @override
  Widget build(BuildContext context) {
    if (metrics.isCompact) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _RoomStatus(metrics: metrics, roomLabel: roomLabel, statusLabel: statusLabel),
          SizedBox(height: metrics.cardGap),
          Align(
            alignment: Alignment.centerRight,
            child: _NurseCallButton(metrics: metrics, onTap: onNurseCallTap),
          ),
        ],
      );
    }

    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        _RoomStatus(metrics: metrics, roomLabel: roomLabel, statusLabel: statusLabel),
        const Spacer(),
        _NurseCallButton(metrics: metrics, onTap: onNurseCallTap),
      ],
    );
  }
}

class _RoomStatus extends StatelessWidget {
  const _RoomStatus({
    required this.metrics,
    required this.roomLabel,
    required this.statusLabel,
  });

  final ArmiScreenMetrics metrics;
  final String roomLabel;
  final String statusLabel;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          roomLabel,
          style: TextStyle(
            fontSize: metrics.topLabelSize,
            fontWeight: FontWeight.w800,
            color: ArmiColors.textPrimary,
            letterSpacing: -0.4,
          ),
        ),
        SizedBox(height: metrics.smallGap * 0.3),
        Row(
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
            const SizedBox(width: 6),
            Flexible(
              child: Text(
                statusLabel,
                style: TextStyle(
                  fontSize: metrics.topLabelSize * 0.60,
                  fontWeight: FontWeight.w600,
                  color: ArmiColors.textSecondary,
                  letterSpacing: -0.2,
                ),
              ),
            ),
          ],
        ),
      ],
    );
  }
}

class _NurseCallButton extends StatelessWidget {
  const _NurseCallButton({required this.metrics, required this.onTap});

  final ArmiScreenMetrics metrics;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return AnimatedPressable(
      onTap: onTap,
      child: Container(
        height: metrics.nurseCallHeight,
        padding: EdgeInsets.symmetric(
          horizontal: metrics.nurseCallHorizontalPadding,
          vertical: metrics.nurseCallVerticalPadding,
        ),
        decoration: BoxDecoration(
          color: ArmiColors.nurseCall,
          borderRadius: BorderRadius.circular(metrics.nurseCallHeight * 0.5),
          boxShadow: [
            BoxShadow(
              color: ArmiColors.nurseCall.withValues(alpha: 0.32),
              blurRadius: 18,
              offset: const Offset(0, 6),
            ),
          ],
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.notifications_active_rounded,
              size: metrics.nurseCallIconSize,
              color: Colors.white,
            ),
            SizedBox(width: metrics.smallGap * 0.8),
            Text(
              '간호사 호출',
              style: TextStyle(
                fontSize: metrics.nurseCallTextSize,
                fontWeight: FontWeight.w800,
                color: Colors.white,
                letterSpacing: -0.4,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
