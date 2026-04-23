import 'package:dotlottie_flutter/dotlottie_flutter.dart';
import 'package:flutter/material.dart';

import '../models/assistant_ui_state.dart';

enum _RobotExpression { idle, yes, no, alert, thinking, jump }

extension _Expr on _RobotExpression {
  double get startFrame {
    switch (this) {
      case _RobotExpression.idle:     return 0;
      case _RobotExpression.yes:      return 31;
      case _RobotExpression.no:       return 106;
      case _RobotExpression.alert:    return 181;
      case _RobotExpression.thinking: return 271;
      case _RobotExpression.jump:     return 391;
    }
  }

  double get endFrame {
    switch (this) {
      case _RobotExpression.idle:     return 29;
      case _RobotExpression.yes:      return 104;
      case _RobotExpression.no:       return 179;
      case _RobotExpression.alert:    return 269;
      case _RobotExpression.thinking: return 389;
      case _RobotExpression.jump:     return 478;
    }
  }
}

_RobotExpression _toExpression(AssistantUiState state) {
  switch (state) {
    case AssistantUiState.idle:
    case AssistantUiState.resting:
      return _RobotExpression.idle;
    case AssistantUiState.greeting:
    case AssistantUiState.joy:
    case AssistantUiState.thanks:
      return _RobotExpression.yes;
    case AssistantUiState.sorry:
    case AssistantUiState.worried:
      return _RobotExpression.no;
    case AssistantUiState.surprised:
    case AssistantUiState.speaking:
      return _RobotExpression.alert;
    case AssistantUiState.thinking:
    case AssistantUiState.listening:
      return _RobotExpression.thinking;
    case AssistantUiState.troubled:
      return _RobotExpression.jump;
  }
}

double _toScale(AssistantUiState state) {
  switch (state) {
    case AssistantUiState.surprised:
    case AssistantUiState.troubled:
      return 1.08;
    case AssistantUiState.resting:
      return 0.88;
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
  DotLottieViewController? _lottieCtrl;
  bool _animationReady = false;
  late _RobotExpression _current;

  late final AnimationController _scaleCtrl;
  late Animation<double> _scaleAnim;
  late final AnimationController _fadeCtrl;

  @override
  void initState() {
    super.initState();
    _current = _toExpression(widget.state);

    final initialScale = _toScale(widget.state);
    _scaleCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 580),
    );
    _scaleAnim = Tween<double>(begin: initialScale, end: initialScale)
        .animate(CurvedAnimation(parent: _scaleCtrl, curve: Curves.easeOutBack));

    _fadeCtrl = AnimationController(
      vsync: this,
      value: 1.0,
      duration: const Duration(milliseconds: 160),
    );
  }

  @override
  void didUpdateWidget(ArmiLottieCore old) {
    super.didUpdateWidget(old);
    final next = _toExpression(widget.state);
    final nextScale = _toScale(widget.state);
    if (next != _current || nextScale != _toScale(old.state)) {
      _switchTo(next, nextScale);
    }
  }

  @override
  void dispose() {
    _scaleCtrl.dispose();
    _fadeCtrl.dispose();
    super.dispose();
  }

  void _onViewCreated(DotLottieViewController controller) {
    _lottieCtrl = controller;
    _animationReady = true;
    _startSegmentLoop(_current);
  }

  void _startSegmentLoop(_RobotExpression expr) {
    if (!_animationReady || _lottieCtrl == null) return;
    _lottieCtrl!.setSegments(expr.startFrame, expr.endFrame);
    _lottieCtrl!.play();
  }

  Future<void> _switchTo(_RobotExpression next, double targetScale) async {
    if (!mounted) return;

    await _fadeCtrl.reverse();
    if (!mounted) return;

    _current = next;
    _startSegmentLoop(next);

    _scaleAnim = Tween<double>(
      begin: _scaleAnim.value,
      end: targetScale,
    ).animate(CurvedAnimation(parent: _scaleCtrl, curve: Curves.easeOutBack));
    _scaleCtrl
      ..reset()
      ..forward();

    _fadeCtrl.forward();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: Listenable.merge([_scaleCtrl, _fadeCtrl]),
      builder: (_, child) => Transform.scale(
        scale: _scaleAnim.value,
        child: Opacity(
          opacity: _fadeCtrl.value.clamp(0.0, 1.0),
          child: child,
        ),
      ),
      child: SizedBox(
        width: widget.size,
        height: widget.size,
        child: DotLottieView(
          // sourceType 'asset': package prepends 'assets/' automatically
          source: 'animations/armi_robot.lottie',
          sourceType: 'asset',
          loop: true,
          autoplay: false,
          onViewCreated: _onViewCreated,
        ),
      ),
    );
  }
}
