import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';

/// 감정 버블에 담길 데이터.
class EmotionBubbleData {
  const EmotionBubbleData({
    required this.emoji,
    required this.text,
    required this.id,
  });

  final String emoji;
  final String text;

  /// 고유 ID — [ValueKey]로 사용해 위젯을 재생성.
  final int id;
}

/// 로봇 위에 말풍선+이모지가 스프링 스케일로 등장, [duration] 후 자동 소멸.
class ArmiEmotionBubble extends StatefulWidget {
  const ArmiEmotionBubble({
    super.key,
    required this.data,
    required this.robotSize,
    this.duration = const Duration(seconds: 3),
    this.onDismissed,
  });

  final EmotionBubbleData data;

  /// 로봇 크기 기준 — 내부 폰트·패딩 비례 계산에 사용.
  final double robotSize;
  final Duration duration;
  final VoidCallback? onDismissed;

  @override
  State<ArmiEmotionBubble> createState() => _ArmiEmotionBubbleState();
}

class _ArmiEmotionBubbleState extends State<ArmiEmotionBubble>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;
  late final Animation<double> _scaleAnim;
  late final Animation<double> _fadeAnim;
  bool _dismissed = false;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 420),
    );
    _scaleAnim = CurvedAnimation(parent: _ctrl, curve: Curves.easeOutBack);
    _fadeAnim = CurvedAnimation(
      parent: _ctrl,
      curve: const Interval(0.0, 0.55, curve: Curves.easeOut),
    );
    _ctrl.forward();
    Future.delayed(widget.duration, _dismiss);
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  Future<void> _dismiss() async {
    if (!mounted || _dismissed) return;
    _dismissed = true;
    await _ctrl.reverse();
    widget.onDismissed?.call();
  }

  @override
  Widget build(BuildContext context) {
    final rs = widget.robotSize;
    final emojiSize = (rs * 0.065).clamp(16.0, 30.0);
    final textSize = (rs * 0.050).clamp(13.0, 22.0);
    final hPad = (rs * 0.060).clamp(12.0, 24.0);
    final vPad = (rs * 0.036).clamp(8.0, 16.0);
    final radius = (rs * 0.070).clamp(14.0, 28.0);

    return AnimatedBuilder(
      animation: _ctrl,
      builder: (_, child) => Transform.scale(
        scale: _scaleAnim.value,
        alignment: Alignment.bottomCenter,
        child: Opacity(
          opacity: _fadeAnim.value.clamp(0.0, 1.0),
          child: child,
        ),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // 말풍선 본체
          Container(
            padding: EdgeInsets.symmetric(horizontal: hPad, vertical: vPad),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(radius),
              boxShadow: [
                BoxShadow(
                  color: ArmiColors.shadow.withValues(alpha: 0.10),
                  blurRadius: 20,
                  offset: const Offset(0, 6),
                ),
              ],
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  widget.data.emoji,
                  style: TextStyle(fontSize: emojiSize),
                ),
                SizedBox(width: rs * 0.020),
                Text(
                  widget.data.text,
                  style: TextStyle(
                    fontSize: textSize,
                    fontWeight: FontWeight.w700,
                    color: ArmiColors.textPrimary,
                    letterSpacing: -0.3,
                  ),
                ),
              ],
            ),
          ),
          // 아래쪽 삼각형 꼬리
          CustomPaint(
            size: Size(rs * 0.055, rs * 0.028),
            painter: _TailPainter(),
          ),
        ],
      ),
    );
  }
}

class _TailPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = Colors.white
      ..style = PaintingStyle.fill;
    final path = Path()
      ..moveTo(0, 0)
      ..lineTo(size.width / 2, size.height)
      ..lineTo(size.width, 0)
      ..close();
    canvas.drawPath(path, paint);
  }

  @override
  bool shouldRepaint(_TailPainter old) => false;
}
