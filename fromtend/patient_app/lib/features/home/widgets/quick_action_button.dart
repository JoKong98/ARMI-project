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
    final radius = (size.width * 0.09).clamp(16.0, 28.0);

    // 세로가 낮은 카드에서도 overflow 안 나게 보수적으로 제한
    final iconCircle = (size.height * 0.48).clamp(40.0, 56.0);
    final iconSize = iconCircle * 0.46;
    final labelSize = (size.height * 0.22).clamp(18.0, 28.0);

    return Material(
      color: Colors.transparent,
      child: InkWell(
        borderRadius: BorderRadius.circular(radius),
        splashColor: ArmiColors.primary.withAlphaValue(0.12),
        highlightColor: ArmiColors.primaryTint.withAlphaValue(0.5),
        onTap: onTap,
        child: Ink(
          width: size.width,
          height: size.height,
          decoration: BoxDecoration(
            color: isSelected ? ArmiColors.primaryTint : Colors.white,
            borderRadius: BorderRadius.circular(radius),
            border: isSelected
                ? Border.all(color: ArmiColors.primary, width: 2.4)
                : null,
            boxShadow: [
              BoxShadow(
                color: ArmiColors.shadow.withAlphaValue(
                  isSelected ? 0.08 : 0.10,
                ),
                blurRadius: isSelected ? 16 : 22,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: Padding(
            padding: EdgeInsets.symmetric(
              horizontal: size.width * 0.10,
              vertical: size.height * 0.08,
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Container(
                  width: iconCircle,
                  height: iconCircle,
                  decoration: BoxDecoration(
                    color: isSelected
                        ? ArmiColors.primary.withAlphaValue(0.15)
                        : ArmiColors.iconCircle,
                    shape: BoxShape.circle,
                  ),
                  child: Icon(
                    icon,
                    color: isSelected
                        ? ArmiColors.primaryDeep
                        : ArmiColors.primary,
                    size: iconSize,
                  ),
                ),
                SizedBox(width: size.width * 0.06),
                Flexible(
                  child: Text(
                    label,
                    textAlign: TextAlign.left,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: labelSize,
                      fontWeight: FontWeight.w700,
                      color: isSelected
                          ? ArmiColors.primaryDeep
                          : ArmiColors.textPrimary,
                      letterSpacing: -0.4,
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