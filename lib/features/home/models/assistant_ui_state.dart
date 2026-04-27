import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';

enum AssistantUiState {
  idle,
  yes,
  no,
  alert,
  thinking,
  jump,
  listening,
  speaking,
}

extension AssistantUiStateX on AssistantUiState {
  String get label {
    switch (this) {
      case AssistantUiState.idle:
        return '기본 대기';
      case AssistantUiState.yes:
        return '기쁜 응답';
      case AssistantUiState.no:
        return '안내 응답';
      case AssistantUiState.alert:
        return '긴급 호출';
      case AssistantUiState.thinking:
        return '생각 중';
      case AssistantUiState.jump:
        return '다시 말하기';
      case AssistantUiState.listening:
        return '듣는 중';
      case AssistantUiState.speaking:
        return '말하는 중';
    }
  }

  Color get accentColor {
    switch (this) {
      case AssistantUiState.alert:
        return ArmiColors.nurseCall;
      case AssistantUiState.jump:
        return ArmiColors.warning;
      case AssistantUiState.yes:
        return ArmiColors.primary;
      default:
        return ArmiColors.primaryDeep;
    }
  }
}
