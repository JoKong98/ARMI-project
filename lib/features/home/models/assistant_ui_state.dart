import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';

/// 로봇 애니메이션 8개와 1:1 대응하는 상태
enum AssistantUiState {
  idle,      // 기본 대기
  yes,       // 긍정·인사·기쁨
  no,        // 부정·위로
  alert,     // 놀람·경고
  thinking,  // 생각 중
  jump,      // 주의·당황
  listening, // 듣는 중
  speaking,  // 말하는 중
}

extension AssistantUiStateX on AssistantUiState {
  String get title {
    switch (this) {
      case AssistantUiState.idle:
        return '무엇을 도와드릴까요?';
      case AssistantUiState.yes:
        return '안녕하세요!';
      case AssistantUiState.no:
        return '속상하시겠어요...';
      case AssistantUiState.alert:
        return '어머! 놀랐어요!';
      case AssistantUiState.thinking:
        return '생각 중이에요...';
      case AssistantUiState.jump:
        return '죄송해요, 이해하지 못했어요';
      case AssistantUiState.listening:
        return '듣고 있어요...';
      case AssistantUiState.speaking:
        return '말하고 있어요...';
    }
  }

  String get subtitle {
    switch (this) {
      case AssistantUiState.idle:
        return '화면을 눌러 말씀해 주세요';
      case AssistantUiState.yes:
        return '저는 ARMI 입니다';
      case AssistantUiState.no:
        return '제가 도와드릴게요';
      case AssistantUiState.alert:
        return '무슨 일이 있으신가요?';
      case AssistantUiState.thinking:
        return '잠시만 기다려 주세요';
      case AssistantUiState.jump:
        return '다시 설명해 주세요';
      case AssistantUiState.listening:
        return '말씀해 주세요';
      case AssistantUiState.speaking:
        return '잠시만 기다려 주세요';
    }
  }

  String get debugLabel {
    switch (this) {
      case AssistantUiState.idle:
        return '01. 기본';
      case AssistantUiState.yes:
        return '02. 긍정·인사';
      case AssistantUiState.no:
        return '03. 부정·위로';
      case AssistantUiState.alert:
        return '04. 놀람·경고';
      case AssistantUiState.thinking:
        return '05. 생각 중';
      case AssistantUiState.jump:
        return '06. 주의·당황';
      case AssistantUiState.listening:
        return '07. 듣는 중';
      case AssistantUiState.speaking:
        return '08. 말하는 중';
    }
  }

  Color get accentColor {
    switch (this) {
      case AssistantUiState.no:
        return const Color(0xFF6EB2DD);
      case AssistantUiState.yes:
        return ArmiColors.highlight;
      default:
        return ArmiColors.primary;
    }
  }

  bool get usesWaveLine {
    return this == AssistantUiState.yes || this == AssistantUiState.speaking;
  }

  bool get isFaceState {
    return this == AssistantUiState.jump || this == AssistantUiState.alert;
  }

  AssistantUiState get next {
    final values = AssistantUiState.values;
    return values[(index + 1) % values.length];
  }

  AssistantUiState get previous {
    final values = AssistantUiState.values;
    return values[(index - 1 + values.length) % values.length];
  }
}

class CoreMotionProfile {
  const CoreMotionProfile({
    required this.breathingAmplitude,
    required this.rotationSpeed,
    required this.glowStrength,
    required this.waveIntensity,
    required this.energy,
  });

  final double breathingAmplitude;
  final double rotationSpeed;
  final double glowStrength;
  final double waveIntensity;
  final double energy;

  factory CoreMotionProfile.fromState(AssistantUiState state) {
    switch (state) {
      case AssistantUiState.idle:
        return const CoreMotionProfile(
          breathingAmplitude: 0.014,
          rotationSpeed: 0.08,
          glowStrength: 0.58,
          waveIntensity: 0,
          energy: 0.56,
        );
      case AssistantUiState.yes:
        return const CoreMotionProfile(
          breathingAmplitude: 0.024,
          rotationSpeed: 0.14,
          glowStrength: 0.84,
          waveIntensity: 0.55,
          energy: 0.9,
        );
      case AssistantUiState.no:
        return const CoreMotionProfile(
          breathingAmplitude: 0.014,
          rotationSpeed: 0.12,
          glowStrength: 0.7,
          waveIntensity: 0.9,
          energy: 0.72,
        );
      case AssistantUiState.alert:
        return const CoreMotionProfile(
          breathingAmplitude: 0.028,
          rotationSpeed: 0.1,
          glowStrength: 0.9,
          waveIntensity: 0.05,
          energy: 0.94,
        );
      case AssistantUiState.thinking:
        return const CoreMotionProfile(
          breathingAmplitude: 0.012,
          rotationSpeed: 0.24,
          glowStrength: 0.66,
          waveIntensity: 0.02,
          energy: 0.62,
        );
      case AssistantUiState.jump:
        return const CoreMotionProfile(
          breathingAmplitude: 0.008,
          rotationSpeed: 0.05,
          glowStrength: 0.34,
          waveIntensity: 0,
          energy: 0.34,
        );
      case AssistantUiState.listening:
        return const CoreMotionProfile(
          breathingAmplitude: 0.024,
          rotationSpeed: 0.14,
          glowStrength: 0.82,
          waveIntensity: 0.52,
          energy: 0.88,
        );
      case AssistantUiState.speaking:
        return const CoreMotionProfile(
          breathingAmplitude: 0.03,
          rotationSpeed: 0.08,
          glowStrength: 0.86,
          waveIntensity: 1,
          energy: 0.96,
        );
    }
  }
}
