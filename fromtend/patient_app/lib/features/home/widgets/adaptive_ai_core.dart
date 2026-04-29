import 'package:flutter/material.dart';

import '../models/assistant_ui_state.dart';
import 'armi_lottie_core.dart';

/// AI 코어 위젯의 진입점.
/// 현재: ArmiLottieCore (로봇 Lottie 애니메이션)
/// 추후 교체 시 이 파일만 수정하면 됨.
class AdaptiveAiCore extends StatelessWidget {
  const AdaptiveAiCore({
    super.key,
    required this.state,
    required this.size,
    this.forceFallback = false,
  });

  final AssistantUiState state;
  final double size;
  final bool forceFallback;

  @override
  Widget build(BuildContext context) {
    return ArmiLottieCore(
      state: state,
      size: size,
    );
  }
}
