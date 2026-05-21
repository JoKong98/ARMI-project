import 'package:flutter/material.dart';

import '../theme/armi_colors.dart';

class ArmiEmergencyButton extends StatelessWidget {
  const ArmiEmergencyButton({
    super.key,
    required this.onTap,
  });

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return FilledButton.icon(
      onPressed: onTap,
      icon: const Icon(Icons.notifications_active_rounded, size: 28),
      label: const Text(
        '긴급 호출',
        style: TextStyle(
          fontSize: 26,
          fontWeight: FontWeight.w800,
        ),
      ),
      style: FilledButton.styleFrom(
        backgroundColor: ArmiColors.nurseCallBright,
        foregroundColor: Colors.white,
        padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 22),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(28),
        ),
        elevation: 0,
      ),
    );
  }
}
