import 'package:flutter/material.dart';
import 'package:lottie/lottie.dart';

import '../models/assistant_ui_state.dart';

enum _RobotExpression { idle, yes, no, alert, thinking, jump, listen, speaking }

_RobotExpression _toExpression(AssistantUiState state) {
  switch (state) {
    case AssistantUiState.idle:
      return _RobotExpression.idle;
    case AssistantUiState.yes:
      return _RobotExpression.yes;
    case AssistantUiState.no:
      return _RobotExpression.no;
    case AssistantUiState.alert:
      return _RobotExpression.alert;
    case AssistantUiState.thinking:
      return _RobotExpression.thinking;
    case AssistantUiState.jump:
      return _RobotExpression.jump;
    case AssistantUiState.listening:
      return _RobotExpression.listen;
    case AssistantUiState.speaking:
      return _RobotExpression.speaking;
  }
}

String _assetPath(_RobotExpression expression) {
  switch (expression) {
    case _RobotExpression.idle:
      return 'assets/animations/idle.json';
    case _RobotExpression.yes:
      return 'assets/animations/yes.json';
    case _RobotExpression.no:
      return 'assets/animations/no.json';
    case _RobotExpression.alert:
      return 'assets/animations/alert.json';
    case _RobotExpression.thinking:
      return 'assets/animations/thinking.json';
    case _RobotExpression.jump:
      return 'assets/animations/jump.json';
    case _RobotExpression.listen:
      return 'assets/animations/listen.json';
    case _RobotExpression.speaking:
      return 'assets/animations/speaking.json';
  }
}

double _stateScale(AssistantUiState state) {
  switch (state) {
    case AssistantUiState.alert:
    case AssistantUiState.jump:
      return 1.08;
    default:
      return 1.0;
  }
}

class ArmiLottieCore extends StatefulWidget {
  const ArmiLottieCore({
    super.key,
    required this.state,
    required this.size,
  });

  final AssistantUiState state;
  final double size;

  @override
  State<ArmiLottieCore> createState() => _ArmiLottieCoreState();
}

class _ArmiLottieCoreState extends State<ArmiLottieCore>
    with TickerProviderStateMixin {
  static const double _playbackSlowFactor = 2.0;

  late _RobotExpression _current;
  late AnimationController _lottieController;
  late final AnimationController _scaleController;
  late Animation<double> _scaleAnimation;
  late final AnimationController _fadeController;

  double _playbackFactorFor(_RobotExpression expression) {
    switch (expression) {
      case _RobotExpression.jump:
        return 1.0;
      default:
        return _playbackSlowFactor;
    }
  }

  @override
  void initState() {
    super.initState();
    _current = _toExpression(widget.state);
    _lottieController = AnimationController(vsync: this);

    final initialScale = _stateScale(widget.state);
    _scaleController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 580),
    );
    _scaleAnimation = Tween<double>(
      begin: initialScale,
      end: initialScale,
    ).animate(
      CurvedAnimation(parent: _scaleController, curve: Curves.easeOutBack),
    );

    _fadeController = AnimationController(
      vsync: this,
      value: 1.0,
      duration: const Duration(milliseconds: 160),
    );
  }

  @override
  void didUpdateWidget(covariant ArmiLottieCore oldWidget) {
    super.didUpdateWidget(oldWidget);

    final nextExpression = _toExpression(widget.state);
    final nextScale = _stateScale(widget.state);
    if (nextExpression != _current ||
        nextScale != _stateScale(oldWidget.state)) {
      _switchTo(nextExpression, nextScale);
    }
  }

  @override
  void dispose() {
    _lottieController.dispose();
    _scaleController.dispose();
    _fadeController.dispose();
    super.dispose();
  }

  Future<void> _switchTo(_RobotExpression next, double targetScale) async {
    if (!mounted) return;

    await _fadeController.reverse();
    if (!mounted) return;

    _lottieController.dispose();
    _lottieController = AnimationController(vsync: this);

    _scaleAnimation = Tween<double>(
      begin: _scaleAnimation.value,
      end: targetScale,
    ).animate(
      CurvedAnimation(parent: _scaleController, curve: Curves.easeOutBack),
    );
    _scaleController
      ..reset()
      ..forward();

    setState(() {
      _current = next;
    });

    _fadeController.forward();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: Listenable.merge([_scaleController, _fadeController]),
      builder: (_, child) => Transform.scale(
        scale: _scaleAnimation.value,
        child: Opacity(
          opacity: _fadeController.value.clamp(0.0, 1.0),
          child: child,
        ),
      ),
      child: SizedBox(
        width: widget.size,
        height: widget.size,
        child: Lottie.asset(
          _assetPath(_current),
          key: ValueKey(_current),
          controller: _lottieController,
          width: widget.size,
          height: widget.size,
          fit: BoxFit.contain,
          onLoaded: (composition) {
            if (!mounted) return;
            final playbackFactor = _playbackFactorFor(_current);
            _lottieController.duration = Duration(
              microseconds:
                  (composition.duration.inMicroseconds * playbackFactor)
                      .round(),
            );
            _lottieController.repeat();
          },
        ),
      ),
    );
  }
}
