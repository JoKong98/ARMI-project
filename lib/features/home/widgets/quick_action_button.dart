import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';

class QuickActionButton extends StatelessWidget {
  const QuickActionButton({
    super.key,
    required this.label,
    required this.icon,
    required this.size,
    required this.onTap,
    this.accentColor = ArmiColors.primary,
    this.backgroundColor = Colors.white,
    this.isSelected = false,
  });

  final String label;
  final IconData icon;
  final Size size;
  final VoidCallback onTap;
  final Color accentColor;
  final Color backgroundColor;
  final bool isSelected;

  @override
  Widget build(BuildContext context) {
    final radius = size.height * 0.22;
    final iconSize = size.height * 0.32;
    final labelSize = size.height * 0.26;

    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(radius),
        onTap: onTap,
        child: Ink(
          width: size.width,
          height: size.height,
          decoration: BoxDecoration(
            color: backgroundColor,
            borderRadius: BorderRadius.circular(radius),
            border: Border.all(
              color: isSelected
                  ? accentColor
                  : ArmiColors.primaryTint.withAlphaValue(0.95),
              width: isSelected ? 2.8 : 1.6,
            ),
            boxShadow: [
              BoxShadow(
                color: (isSelected ? accentColor : ArmiColors.shadow)
                    .withAlphaValue(isSelected ? 0.2 : 0.12),
                blurRadius: isSelected ? 26 : 22,
                spreadRadius: 1,
                offset: const Offset(0, 10),
              ),
              BoxShadow(
                color: Colors.white.withAlphaValue(0.85),
                blurRadius: 8,
                offset: const Offset(0, -2),
              ),
            ],
          ),
          child: Padding(
            padding: EdgeInsets.symmetric(vertical: size.height * 0.08),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.spaceEvenly,
              children: [
                Icon(
                  icon,
                  size: iconSize,
                  color: accentColor,
                ),
                Padding(
                  padding: EdgeInsets.symmetric(horizontal: size.width * 0.08),
                  child: FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Text(
                      label,
                      maxLines: 1,
                      style: TextStyle(
                        color: isSelected ? accentColor : ArmiColors.textPrimary,
                        fontSize: labelSize,
                        fontWeight: FontWeight.w800,
                        letterSpacing: -0.6,
                      ),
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
