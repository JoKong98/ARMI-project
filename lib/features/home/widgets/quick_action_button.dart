import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';

class QuickActionButton extends StatelessWidget {
  const QuickActionButton({
    super.key,
    required this.label,
    required this.icon,
    required this.onTap,
    required this.size,
    this.isSelected = false,
  });

  final String label;
  final IconData icon;
  final VoidCallback onTap;
  final Size size;
  final bool isSelected;

  @override
  Widget build(BuildContext context) {
    final radius = size.width * 0.12;

    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(radius),
        onTap: onTap,
        child: Ink(
          width: size.width,
          height: size.height,
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(radius),
            border: Border.all(
              color: isSelected ? ArmiColors.primary : ArmiColors.border,
              width: isSelected ? 2.6 : 1.3,
            ),
            boxShadow: [
              BoxShadow(
                color: ArmiColors.shadow.withAlphaValue(0.15),
                blurRadius: 28,
                offset: const Offset(0, 14),
              ),
            ],
          ),
          child: Padding(
            padding: EdgeInsets.symmetric(
              horizontal: size.width * 0.1,
              vertical: size.height * 0.12,
            ),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Container(
                  width: size.height * 0.48,
                  height: size.height * 0.48,
                  decoration: const BoxDecoration(
                    color: ArmiColors.iconCircle,
                    shape: BoxShape.circle,
                  ),
                  child: Icon(
                    icon,
                    color: ArmiColors.primary,
                    size: size.height * 0.24,
                  ),
                ),
                FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Text(
                    label,
                    style: TextStyle(
                      fontSize: size.height * 0.18,
                      fontWeight: FontWeight.w800,
                      color: ArmiColors.textPrimary,
                      letterSpacing: -0.6,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
