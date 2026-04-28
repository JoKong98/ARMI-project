import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import 'armi_screen_metrics.dart';
import 'armi_status_card.dart';

/// 완료 상태 카드.
/// 큰 체크 원이 한 번 부드럽게 등장 (scale + fade). 과한 축하 모션은 없음.
class ArmiCompletedCheck extends StatefulWidget {
  const ArmiCompletedCheck({
    super.key,
    required this.metrics,
    required this.message,
    this.subMessage = '필요한 게 더 있으면 다시 불러주세요',
  });

  final ArmiScreenMetrics metrics;
  final String message;
  final String subMessage;

  @override
  State<ArmiCompletedCheck> createState() => _ArmiCompletedCheckState();
}

class _ArmiCompletedCheckState extends State<ArmiCompletedCheck>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;
  late final Animation<double> _scale;
  late final Animation<double> _fade;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 520),
    );
    _scale = Tween<double>(begin: 0.7, end: 1.0).animate(
      CurvedAnimation(parent: _ctrl, curve: Curves.easeOutBack),
    );
    _fade = CurvedAnimation(parent: _ctrl, curve: Curves.easeOut);
    _ctrl.forward();
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ArmiSurfaceCard(
      metrics: widget.metrics,
      child: Row(
        children: [
          ScaleTransition(
            scale: _scale,
            child: FadeTransition(
              opacity: _fade,
              child: Container(
                width: widget.metrics.promptIconCircle,
                height: widget.metrics.promptIconCircle,
                decoration: BoxDecoration(
                  color: ArmiColors.primary,
                  shape: BoxShape.circle,
                  boxShadow: [
                    BoxShadow(
                      color: ArmiColors.primary.withValues(alpha: 0.30),
                      blurRadius: 22,
                      offset: const Offset(0, 8),
                    ),
                  ],
                ),
                child: Icon(
                  Icons.check_rounded,
                  color: Colors.white,
                  size: widget.metrics.promptIconCircle * 0.58,
                ),
              ),
            ),
          ),
          SizedBox(width: widget.metrics.smallGap),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  widget.message,
                  style: TextStyle(
                    fontSize: widget.metrics.promptTextSize * 1.05,
                    fontWeight: FontWeight.w800,
                    color: ArmiColors.primaryDeep,
                    height: 1.25,
                    letterSpacing: -0.5,
                  ),
                ),
                SizedBox(height: widget.metrics.smallGap * 0.4),
                Text(
                  widget.subMessage,
                  style: TextStyle(
                    fontSize: widget.metrics.promptTextSize * 0.78,
                    fontWeight: FontWeight.w500,
                    color: ArmiColors.textSecondary,
                    height: 1.4,
                    letterSpacing: -0.3,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
