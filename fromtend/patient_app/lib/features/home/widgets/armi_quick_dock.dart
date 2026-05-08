import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import '../models/quick_request.dart';
import 'animated_pressable.dart';
import 'armi_screen_metrics.dart';

class ArmiQuickDock extends StatelessWidget {
  const ArmiQuickDock({
    super.key,
    required this.metrics,
    required this.requests,
    required this.onRequestTap,
    required this.onDirectInputTap,
    this.selectedRequest,
    this.showLabels = true,
  });

  final ArmiScreenMetrics metrics;
  final List<QuickRequest> requests;
  final QuickRequest? selectedRequest;
  final ValueChanged<QuickRequest> onRequestTap;
  final VoidCallback onDirectInputTap;
  final bool showLabels;

  @override
  Widget build(BuildContext context) {
    final items = [
      ...requests.map(
        (request) => (
          label: request.label,
          icon: request.icon,
          selected: selectedRequest == request,
          onTap: () => onRequestTap(request),
        ),
      ),
      (
        label: QuickRequest.directInput.label,
        icon: Icons.keyboard_alt_outlined,
        selected: false,
        onTap: onDirectInputTap,
      ),
    ];

    if (metrics.isPhone) {
      return SizedBox(
        height: metrics.bottomDockHeight,
        child: GridView.builder(
          physics: const NeverScrollableScrollPhysics(),
          itemCount: items.length,
          gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
            crossAxisCount: metrics.quickDockColumns,
            mainAxisSpacing: metrics.dockGap,
            crossAxisSpacing: metrics.dockGap,
            childAspectRatio: 0.92,
          ),
          itemBuilder: (context, index) => _DockItem(
            metrics: metrics,
            label: items[index].label,
            icon: items[index].icon,
            showLabel: showLabels,
            isSelected: items[index].selected,
            onTap: items[index].onTap,
          ),
        ),
      );
    }

    return SizedBox(
      height: metrics.bottomDockHeight,
      child: Row(
        children: [
          for (int i = 0; i < items.length; i++) ...[
            Expanded(
              child: _DockItem(
                metrics: metrics,
                label: items[i].label,
                icon: items[i].icon,
                showLabel: showLabels,
                isSelected: items[i].selected,
                onTap: items[i].onTap,
              ),
            ),
            if (i < items.length - 1) SizedBox(width: metrics.dockGap),
          ],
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
    required this.showLabel,
  });

  final ArmiScreenMetrics metrics;
  final String label;
  final IconData icon;
  final VoidCallback onTap;
  final bool isSelected;
  final bool showLabel;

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
            if (showLabel) ...[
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
          ],
        ),
      ),
    );
  }
}
