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

class ArmiQuickActionGrid extends StatelessWidget {
  const ArmiQuickActionGrid({
    super.key,
    required this.items,
    required this.onSelected,
  });

  final List<ArmiQuickActionItem> items;
  final ValueChanged<ArmiQuickActionItem> onSelected;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final crossAxisCount = constraints.maxWidth >= 1180 ? 5 : 3;
        final childAspectRatio = constraints.maxWidth >= 1180 ? 1.35 : 1.05;
        return GridView.builder(
          physics: const NeverScrollableScrollPhysics(),
          shrinkWrap: true,
          itemCount: items.length,
          gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
            crossAxisCount: crossAxisCount,
            mainAxisSpacing: 18,
            crossAxisSpacing: 18,
            childAspectRatio: childAspectRatio,
          ),
          itemBuilder: (context, index) {
            final item = items[index];
            return InkWell(
              borderRadius: BorderRadius.circular(28),
              onTap: () => onSelected(item),
              child: Ink(
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.78),
                  borderRadius: BorderRadius.circular(28),
                  border: Border.all(
                    color: ArmiColors.border.withValues(alpha: 0.9),
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: ArmiColors.clinicalBlue.withValues(alpha: 0.05),
                      blurRadius: 20,
                      offset: const Offset(0, 10),
                    ),
                  ],
                ),
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 18),
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Container(
                        width: 72,
                        height: 72,
                        decoration: BoxDecoration(
                          color: ArmiColors.clinicalBlueSoft.withValues(alpha: 0.82),
                          borderRadius: BorderRadius.circular(22),
                        ),
                        child: Icon(
                          item.icon,
                          size: 34,
                          color: ArmiColors.clinicalBlue,
                        ),
                      ),
                      const SizedBox(height: 14),
                      Text(
                        item.label,
                        textAlign: TextAlign.center,
                        style: const TextStyle(
                          fontSize: 24,
                          fontWeight: FontWeight.w700,
                          color: ArmiColors.textPrimary,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            );
          },
        );
      },
    );
  }
}
