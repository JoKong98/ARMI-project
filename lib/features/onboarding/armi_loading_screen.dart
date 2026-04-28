import 'dart:async';

import 'package:flutter/material.dart';

import '../../theme/armi_colors.dart';
import '../home/models/assistant_ui_state.dart';
import '../home/widgets/adaptive_ai_core.dart';
import 'onboarding_metrics.dart';
import 'onboarding_reveal_line.dart';
import 'toss_page_route.dart';

class ArmiLoadingScreen extends StatefulWidget {
  const ArmiLoadingScreen({
    super.key,
    required this.message,
    this.subMessage = '',
    required this.nextPageBuilder,
    this.delay = const Duration(milliseconds: 1800),
    this.robotState = AssistantUiState.thinking,
    this.clearStack = false,
  });

  final String message;
  final String subMessage;
  final WidgetBuilder nextPageBuilder;
  final Duration delay;
  final AssistantUiState robotState;
  final bool clearStack;

  @override
  State<ArmiLoadingScreen> createState() => _ArmiLoadingScreenState();
}

class _ArmiLoadingScreenState extends State<ArmiLoadingScreen>
    with TickerProviderStateMixin {
  late final AnimationController _dotsCtrl;
  late final AnimationController _fadeCtrl;
  Timer? _timer;

  @override
  void initState() {
    super.initState();

    _dotsCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    )..repeat();

    _fadeCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 500),
    )..forward();

    _timer = Timer(widget.delay, _proceed);
  }

  @override
  void dispose() {
    _dotsCtrl.dispose();
    _fadeCtrl.dispose();
    _timer?.cancel();
    super.dispose();
  }

  void _proceed() {
    if (!mounted) return;
    final next = widget.nextPageBuilder(context);
    if (widget.clearStack) {
      Navigator.of(context).pushAndRemoveUntil(
        TossPageRoute(page: next),
        (_) => false,
      );
    } else {
      Navigator.of(context).pushReplacement(
        TossPageRoute(page: next),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (ctx, c) {
            final h = c.maxHeight;
            final metrics = OnboardingMetrics.fromHeight(h);
            return FadeTransition(
              opacity: CurvedAnimation(
                parent: _fadeCtrl,
                curve: Curves.easeOut,
              ),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.center,
                children: [
                  const Spacer(flex: 2),
                  Transform.scale(
                    scale: metrics.characterScale,
                    child: SizedBox(
                      width: metrics.characterSize,
                      height: metrics.characterSize,
                      child: AdaptiveAiCore(
                        state: widget.robotState,
                        size: metrics.characterSize,
                      ),
                    ),
                  ),
                  SizedBox(height: h * 0.042),
                  OnboardingRevealLine(
                    delay: const Duration(milliseconds: 220),
                    child: Text(
                      widget.message,
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: metrics.titleSize,
                        fontWeight: FontWeight.w800,
                        color: ArmiColors.textPrimary,
                        letterSpacing: -0.5,
                      ),
                    ),
                  ),
                  if (widget.subMessage.isNotEmpty) ...[
                    SizedBox(height: h * 0.013),
                    OnboardingRevealLine(
                      delay: const Duration(milliseconds: 420),
                      child: Text(
                        widget.subMessage,
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          fontSize: metrics.bodySize,
                          fontWeight: FontWeight.w500,
                          color: ArmiColors.textSecondary,
                        ),
                      ),
                    ),
                  ],
                  SizedBox(height: h * 0.042),
                  OnboardingRevealLine(
                    delay: const Duration(milliseconds: 620),
                    child: _AnimatedDots(ctrl: _dotsCtrl, dotSize: h * 0.020),
                  ),
                  const Spacer(flex: 3),
                  Padding(
                    padding: EdgeInsets.only(bottom: h * 0.04),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Container(
                          width: 9,
                          height: 9,
                          decoration: const BoxDecoration(
                            color: ArmiColors.primary,
                            shape: BoxShape.circle,
                          ),
                        ),
                        const SizedBox(width: 7),
                        Text(
                          'ARMI Care',
                          style: TextStyle(
                            fontSize: h * 0.021,
                            fontWeight: FontWeight.w700,
                            color: ArmiColors.primaryDeep,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            );
          },
        ),
      ),
    );
  }
}

class _AnimatedDots extends StatelessWidget {
  const _AnimatedDots({required this.ctrl, required this.dotSize});

  final AnimationController ctrl;
  final double dotSize;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: ctrl,
      builder: (_, __) {
        return Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: List.generate(3, (i) {
            final delay = i / 3.0;
            final t = ((ctrl.value - delay + 1.0) % 1.0);
            final scale = 0.45 + 0.55 * (t < 0.5 ? 2 * t : 2 * (1 - t));
            return Padding(
              padding: const EdgeInsets.symmetric(horizontal: 6),
              child: Transform.scale(
                scale: scale,
                child: Container(
                  width: dotSize,
                  height: dotSize,
                  decoration: const BoxDecoration(
                    color: ArmiColors.primary,
                    shape: BoxShape.circle,
                  ),
                ),
              ),
            );
          }),
        );
      },
    );
  }
}
