import 'package:flutter/material.dart';

import '../theme/armi_colors.dart';

class ArmiQuickActionItem {
  const ArmiQuickActionItem({
    required this.label,
    required this.icon,
  });

  final String label;
  final IconData icon;
}

class ArmiQuickActionPanel extends StatelessWidget {
  const ArmiQuickActionPanel({
    super.key,
    required this.items,
    required this.onTap,
  });

  final List<ArmiQuickActionItem> items;
  final ValueChanged<ArmiQuickActionItem> onTap;

  @override
  Widget build(BuildContext context) {
    return Column(
      children: items
          .map(
            (item) => Padding(
              padding: const EdgeInsets.only(bottom: 18),
              child: _QuickButton(
                item: item,
                onTap: () => onTap(item),
              ),
            ),
          )
          .toList(),
    );
  }
}

class _QuickButton extends StatelessWidget {
  const _QuickButton({
    required this.item,
    required this.onTap,
  });

  final ArmiQuickActionItem item;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      borderRadius: BorderRadius.circular(34),
      onTap: onTap,
      child: Container(
        height: 112,
        padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 18),
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.78),
          borderRadius: BorderRadius.circular(34),
          border: Border.all(color: ArmiColors.clinicalBlueSoft, width: 1.2),
          boxShadow: [
            BoxShadow(
              color: ArmiColors.clinicalBlue.withValues(alpha: 0.06),
              blurRadius: 18,
              offset: const Offset(0, 10),
            ),
          ],
        ),
        child: Row(
          children: [
            Container(
              width: 68,
              height: 68,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: ArmiColors.clinicalBlueSoft.withValues(alpha: 0.8),
              ),
              child: Icon(item.icon, size: 34, color: ArmiColors.clinicalBlue),
            ),
            const SizedBox(width: 20),
            Expanded(
              child: Text(
                item.label,
                style: const TextStyle(
                  fontSize: 26,
                  fontWeight: FontWeight.w800,
                  color: ArmiColors.textPrimary,
                ),
              ),
            ),
            Icon(
              Icons.chevron_right_rounded,
              size: 34,
              color: ArmiColors.clinicalBlue.withValues(alpha: 0.65),
            ),
          ],
        ),
      ),
    );
  }
}
