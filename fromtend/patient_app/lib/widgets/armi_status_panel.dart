import 'package:flutter/material.dart';

import '../theme/armi_colors.dart';

class ArmiStatusPanel extends StatelessWidget {
  const ArmiStatusPanel({
    super.key,
    required this.title,
    required this.subtitle,
  });

  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 24),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.72),
        borderRadius: BorderRadius.circular(28),
        border: Border.all(color: ArmiColors.border.withValues(alpha: 0.8)),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.clinicalBlue.withValues(alpha: 0.08),
            blurRadius: 24,
            offset: const Offset(0, 12),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: const TextStyle(
              fontSize: 34,
              fontWeight: FontWeight.w800,
              color: ArmiColors.textPrimary,
              letterSpacing: -0.6,
            ),
          ),
          const SizedBox(height: 10),
          Text(
            subtitle,
            style: const TextStyle(
              fontSize: 22,
              fontWeight: FontWeight.w500,
              color: ArmiColors.textSecondary,
              height: 1.45,
            ),
          ),
        ],
      ),
    );
  }
}
