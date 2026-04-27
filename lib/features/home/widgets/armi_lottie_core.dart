import 'package:flutter/material.dart';
import 'package:lottie/lottie.dart';

import '../models/assistant_ui_state.dart';

enum _RobotExpression { idle, yes, no, alert, thinking, jump, listen, speaking }

/// AssistantUiState → _RobotExpression 1:1 매핑
_RobotExpression _toExpression(AssistantUiState state) {
  switch (state) {
    case AssistantUiState.idle:      return _RobotExpression.idle;
    case AssistantUiState.yes:       return _RobotExpression.yes;
    case AssistantUiState.no:        return _RobotExpression.no;
    case AssistantUiState.alert:     return _RobotExpression.alert;
    case AssistantUiState.thinking:  return _RobotExpression.thinking;
    case AssistantUiState.jump:      return _RobotExpression.jump;
    case AssistantUiState.listening: return _RobotExpression.listen;
    case AssistantUiState.speaking:  return _RobotExpression.speaking;
  }
}

String _assetPath(_RobotExpression expr) {
  switch (expr) {
    case _RobotExpression.idle:     return 'assets/animations/idle.json';
    case _RobotExpression.yes:      return 'assets/animations/yes.json';
    case _RobotExpression.no:       return 'assets/animations/no.json';
    case _RobotExpression.alert:    return 'assets/animations/alert.json';
    case _RobotExpression.thinking: return 'assets/animations/thinking.json';
    case _RobotExpression.jump:     return 'assets/animations/jump.json';
    case _RobotExpression.listen:   return 'assets/animations/listen.json';
    case _RobotExpression.speaking: return 'assets/animations/speaking.json';
  }
}

double _toScale(AssistantUiState state) {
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
  late _RobotExpression _current;

  /// 현재 표시 중인 Lottie 전용 컨트롤러
  late AnimationController _lottieCtrl;

  late final AnimationController _scaleCtrl;
  late Animation<double> _scaleAnim;
  late final AnimationController _fadeCtrl;

  @override
  void initState() {
    super.initState();
    _current = _toExpression(widget.state);
    _lottieCtrl = AnimationController(vsync: this);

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
    _lottieCtrl.dispose();
    _scaleCtrl.dispose();
    _fadeCtrl.dispose();
    super.dispose();
  }

  Future<void> _switchTo(_RobotExpression next, double targetScale) async {
    if (!mounted) return;

    // 페이드 아웃
    await _fadeCtrl.reverse();
    if (!mounted) return;

    // 기존 컨트롤러 교체 (새 composition 용)
    _lottieCtrl.dispose();
    _lottieCtrl = AnimationController(vsync: this);

    // 스케일 애니메이션 갱신
    _scaleAnim = Tween<double>(
      begin: _scaleAnim.value,
      end: targetScale,
    ).animate(CurvedAnimation(parent: _scaleCtrl, curve: Curves.easeOutBack));
    _scaleCtrl
      ..reset()
      ..forward();

    // Lottie 위젯 교체 (ValueKey 변경 → 새 파일 로드)
    setState(() {
      _current = next;
    });

    // 페이드 인 (onLoaded 콜백에서 재생 시작 후 진행)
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
        child: Lottie.asset(
          _assetPath(_current),
          key: ValueKey(_current),  // 상태 변경 시 위젯 재생성
          controller: _lottieCtrl,
          width: widget.size,
          height: widget.size,
          fit: BoxFit.contain,
          onLoaded: (composition) {
            if (!mounted) return;
            _lottieCtrl.duration = composition.duration;
            _lottieCtrl.repeat();
          },
        ),
      ),
    );
  }
}
