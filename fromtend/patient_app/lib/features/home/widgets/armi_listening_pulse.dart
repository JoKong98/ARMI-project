import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';

/// 캐릭터 주변에 부드럽게 퍼지는 pulse ring.
/// listening 상태일 때만 활성. [child]는 중심에 그대로 표시됨.
class ArmiListeningPulse extends StatefulWidget {
  const ArmiListeningPulse({
    super.key,
    required this.active,
    required this.size,
    required this.child,
  });

  final bool active;
  final double size;
  final Widget child;

  @override
  State<ArmiListeningPulse> createState() => _ArmiListeningPulseState();
}

class _ArmiListeningPulseState extends State<ArmiListeningPulse>
    with TickerProviderStateMixin {
  late final AnimationController _ctrl;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 2200),
    );
    if (widget.active) _ctrl.repeat();
  }

  @override
  void didUpdateWidget(covariant ArmiListeningPulse old) {
    super.didUpdateWidget(old);
    if (widget.active && !_ctrl.isAnimating) {
      _ctrl.repeat();
    } else if (!widget.active && _ctrl.isAnimating) {
      _ctrl.stop();
      _ctrl.value = 0;
    }
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: widget.size,
      height: widget.size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          if (widget.active) ...[
            _Ring(ctrl: _ctrl, size: widget.size, delay: 0.0),
            _Ring(ctrl: _ctrl, size: widget.size, delay: 0.33),
            _Ring(ctrl: _ctrl, size: widget.size, delay: 0.66),
          ],
          widget.child,
        ],
      ),
    );
  }
}

class _Ring extends StatelessWidget {
  const _Ring({
    required this.ctrl,
    required this.size,
    required this.delay,
  });

  final AnimationController ctrl;
  final double size;
  final double delay;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: ctrl,
      builder: (_, __) {
        final t = (ctrl.value + delay) % 1.0;
        // 0.62 → 1.0 까지 부드럽게 확장하고 사라짐
        final scale = 0.62 + 0.38 * t;
        final opacity = (1.0 - t).clamp(0.0, 1.0) * 0.55;
        return IgnorePointer(
          child: Transform.scale(
            scale: scale,
            child: Container(
              width: size,
              height: size,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                border: Border.all(
                  color: ArmiColors.primary.withValues(alpha: opacity),
                  width: 2.4,
                ),
              ),
            ),
          ),
        );
      },
    );
  }
}
