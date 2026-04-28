import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import '../models/quick_request.dart';
import 'animated_pressable.dart';
import 'armi_screen_metrics.dart';

/// 하단 원형 quick action dock.
/// 자주 쓰는 요청 버튼 4개 + 직접 입력 1개.
class ArmiQuickDock extends StatelessWidget {
  const ArmiQuickDock({
    super.key,
    required this.metrics,
    required this.requests,
    required this.onRequestTap,
    required this.onDirectInputTap,
    this.selectedRequest,
  });

  final ArmiScreenMetrics metrics;
  final List<QuickRequest> requests;
  final QuickRequest? selectedRequest;
  final ValueChanged<QuickRequest> onRequestTap;
  final VoidCallback onDirectInputTap;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: metrics.bottomDockHeight,
      child: Row(
        children: [
          for (int i = 0; i < requests.length; i++) ...[
            Expanded(
              child: _DockItem(
                metrics: metrics,
                label: requests[i].label,
                icon: requests[i].icon,
                isSelected: selectedRequest == requests[i],
                onTap: () => onRequestTap(requests[i]),
              ),
            ),
            SizedBox(width: metrics.dockGap),
          ],
          Expanded(
            child: _DockItem(
              metrics: metrics,
              label: '직접 입력',
              icon: Icons.keyboard_alt_outlined,
              isSelected: false,
              onTap: onDirectInputTap,
            ),
          ),
        ],
      ),
    );
  }
}

class _DockItem extends StatelessWidget {
  const _DockItem({
    required this.metrics,
    required this.label,
    required this.icon,
    required this.onTap,
    required this.isSelected,
  });

  final ArmiScreenMetrics metrics;
  final String label;
  final IconData icon;
  final VoidCallback onTap;
  final bool isSelected;

  @override
  Widget build(BuildContext context) {
    final fg = isSelected ? ArmiColors.primaryDeep : ArmiColors.textPrimary;

    return AnimatedPressable(
      onTap: onTap,
      scale: 0.95,
      child: SizedBox(
        height: metrics.bottomDockHeight,
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              curve: Curves.easeOutCubic,
              width: metrics.dockIconCircle,
              height: metrics.dockIconCircle,
              decoration: BoxDecoration(
                color: isSelected
                    ? ArmiColors.primary.withValues(alpha: 0.16)
                    : ArmiColors.iconCircle,
                shape: BoxShape.circle,
              ),
              child: Icon(
                icon,
                color: isSelected ? ArmiColors.primaryDeep : ArmiColors.primary,
                size: metrics.dockIconSize,
              ),
            ),
            SizedBox(height: metrics.dockLabelGap),
            Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: metrics.dockTextSize,
                fontWeight: FontWeight.w800,
                color: fg,
                letterSpacing: -0.4,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
