import 'package:flutter/material.dart';

import '../theme/armi_colors.dart';

class ArmiInteractionCard extends StatelessWidget {
  const ArmiInteractionCard({
    super.key,
    required this.child,
  });

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(28),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.82),
        borderRadius: BorderRadius.circular(32),
        border: Border.all(color: ArmiColors.border.withValues(alpha: 0.85)),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.clinicalBlue.withValues(alpha: 0.08),
            blurRadius: 24,
            offset: const Offset(0, 10),
          ),
        ],
      ),
      child: child,
    );
  }
}
