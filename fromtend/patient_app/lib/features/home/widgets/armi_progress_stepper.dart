import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';
import 'armi_screen_metrics.dart';
import 'armi_status_card.dart';

/// 단계별 진행 카드.
/// [currentStep] 0~steps.length-1.
/// 활성 노드는 부드러운 펄스 + 외곽 글로우.
class ArmiProgressStepper extends StatelessWidget {
  const ArmiProgressStepper({
    super.key,
    required this.metrics,
    required this.steps,
    required this.currentStep,
  });

  final ArmiScreenMetrics metrics;
  final List<String> steps;
  final int currentStep;

  @override
  Widget build(BuildContext context) {
    if (metrics.isCompact) {
      return ArmiSurfaceCard(
        metrics: metrics,
        child: Column(
          children: [
            for (int i = 0; i < steps.length; i++) ...[
              _CompactNode(
                metrics: metrics,
                index: i,
                label: '${i + 1}. ${steps[i]}',
                state: _stateFor(i),
              ),
              if (i < steps.length - 1)
                Padding(
                  padding: EdgeInsets.symmetric(vertical: metrics.smallGap),
                  child: Container(
                    width: 3,
                    height: metrics.sectionGap * 1.2,
                    decoration: BoxDecoration(
                      color: i < currentStep
                          ? ArmiColors.primary
                          : ArmiColors.primaryLight,
                      borderRadius: BorderRadius.circular(4),
                    ),
                  ),
                ),
            ],
          ],
        ),
      );
    }

    return ArmiSurfaceCard(
      metrics: metrics,
      child: Row(
        children: [
          for (int i = 0; i < steps.length; i++) ...[
            Expanded(
              child: _Node(
                metrics: metrics,
                index: i,
                label: '${i + 1}. ${steps[i]}',
                state: _stateFor(i),
              ),
            ),
            if (i < steps.length - 1)
              _Line(metrics: metrics, active: i < currentStep),
          ],
        ],
      ),
    );
  }

  _NodeState _stateFor(int i) {
    if (i < currentStep) return _NodeState.done;
    if (i == currentStep) return _NodeState.active;
    return _NodeState.pending;
  }
}

class _CompactNode extends StatelessWidget {
  const _CompactNode({
    required this.metrics,
    required this.index,
    required this.label,
    required this.state,
  });

  final ArmiScreenMetrics metrics;
  final int index;
  final String label;
  final _NodeState state;

  @override
  Widget build(BuildContext context) {
    final isDone = state == _NodeState.done;
    final isActive = state == _NodeState.active;
    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Container(
          width: metrics.progressNodeSize,
          height: metrics.progressNodeSize,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: isDone ? ArmiColors.primary : Colors.white,
            border: Border.all(
              color: isDone || isActive
                  ? ArmiColors.primary
                  : ArmiColors.primaryLight,
              width: isActive ? 4 : 2.4,
            ),
          ),
          child: Center(
            child: isDone
                ? Icon(
                    Icons.check_rounded,
                    color: Colors.white,
                    size: metrics.progressNodeSize * 0.44,
                  )
                : Container(
                    width: metrics.progressNodeSize * 0.30,
                    height: metrics.progressNodeSize * 0.30,
                    decoration: BoxDecoration(
                      color: isActive
                          ? ArmiColors.primary
                          : ArmiColors.primaryLight.withValues(alpha: 0.65),
                      shape: BoxShape.circle,
                    ),
                  ),
          ),
        ),
        SizedBox(width: metrics.cardGap),
        Expanded(
          child: Text(
            label,
            style: TextStyle(
              fontSize: metrics.progressLabelSize,
              fontWeight: FontWeight.w700,
              color: isActive
                  ? ArmiColors.primaryDeep
                  : ArmiColors.textSecondary,
              letterSpacing: -0.4,
            ),
          ),
        ),
      ],
    );
  }
}

enum _NodeState { done, active, pending }

class _Node extends StatefulWidget {
  const _Node({
    required this.metrics,
    required this.index,
    required this.label,
    required this.state,
  });

  final ArmiScreenMetrics metrics;
  final int index;
  final String label;
  final _NodeState state;

  @override
  State<_Node> createState() => _NodeStateCls();
}

class _NodeStateCls extends State<_Node> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse;

  @override
  void initState() {
    super.initState();
    _pulse = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1400),
    );
    if (widget.state == _NodeState.active) _pulse.repeat(reverse: true);
  }

  @override
  void didUpdateWidget(covariant _Node old) {
    super.didUpdateWidget(old);
    if (widget.state == _NodeState.active) {
      if (!_pulse.isAnimating) _pulse.repeat(reverse: true);
    } else {
      if (_pulse.isAnimating) _pulse.stop();
      _pulse.value = 0;
    }
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isDone = widget.state == _NodeState.done;
    final isActive = widget.state == _NodeState.active;

    return Column(
      children: [
        AnimatedBuilder(
          animation: _pulse,
          builder: (_, __) {
            final pulseT = isActive ? _pulse.value : 0.0;
            return AnimatedContainer(
              duration: const Duration(milliseconds: 280),
              curve: Curves.easeOutCubic,
              width: widget.metrics.progressNodeSize,
              height: widget.metrics.progressNodeSize,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: isDone ? ArmiColors.primary : Colors.white,
                border: Border.all(
                  color: isActive || isDone
                      ? ArmiColors.primary
                      : ArmiColors.primaryLight,
                  width: isActive ? 4 : 2.4,
                ),
                boxShadow: isActive
                    ? [
                        BoxShadow(
                          color: ArmiColors.primary
                              .withValues(alpha: 0.18 + 0.18 * pulseT),
                          blurRadius: 14 + 10 * pulseT,
                          spreadRadius: 1 + 2 * pulseT,
                          offset: const Offset(0, 4),
                        ),
                      ]
                    : null,
              ),
              child: Center(
                child: isDone
                    ? Icon(
                        Icons.check_rounded,
                        color: Colors.white,
                        size: widget.metrics.progressNodeSize * 0.46,
                      )
                    : Container(
                        width: widget.metrics.progressNodeSize *
                            (isActive ? 0.34 : 0.3),
                        height: widget.metrics.progressNodeSize *
                            (isActive ? 0.34 : 0.3),
                        decoration: BoxDecoration(
                          color: isActive
                              ? ArmiColors.primary
                              : ArmiColors.primaryLight
                                  .withValues(alpha: 0.65),
                          shape: BoxShape.circle,
                        ),
                      ),
              ),
            );
          },
        ),
        SizedBox(height: widget.metrics.smallGap),
        AnimatedDefaultTextStyle(
          duration: const Duration(milliseconds: 280),
          style: TextStyle(
            fontSize: widget.metrics.progressLabelSize,
            fontWeight: FontWeight.w700,
            color: isActive
                ? ArmiColors.primaryDeep
                : ArmiColors.textSecondary,
            letterSpacing: -0.4,
          ),
          child: Text(widget.label, textAlign: TextAlign.center),
        ),
      ],
    );
  }
}

class _Line extends StatelessWidget {
  const _Line({required this.metrics, required this.active});

  final ArmiScreenMetrics metrics;
  final bool active;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 320),
        curve: Curves.easeOutCubic,
        height: active ? 4 : 2,
        margin: EdgeInsets.only(bottom: metrics.progressNodeSize * 0.58),
        decoration: BoxDecoration(
          color: active ? ArmiColors.primary : ArmiColors.primaryLight,
          borderRadius: BorderRadius.circular(4),
        ),
      ),
    );
  }
}
