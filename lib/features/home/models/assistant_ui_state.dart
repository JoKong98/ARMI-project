import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';

enum AssistantUiState {
  idle,
  greeting,
  joy,
  thanks,
  thinking,
  troubled,
  sorry,
  worried,
  surprised,
  speaking,
  listening,
  resting,
}

extension AssistantUiStateX on AssistantUiState {
  String get title {
    switch (this) {
      case AssistantUiState.idle:
        return '무엇을 도와드릴까요?';
      case AssistantUiState.greeting:
        return '안녕하세요!';
      case AssistantUiState.joy:
        return '기뻐요!';
      case AssistantUiState.thanks:
        return '감사합니다!';
      case AssistantUiState.thinking:
        return '생각 중이에요...';
      case AssistantUiState.troubled:
        return '죄송해요, 이해하지 못했어요';
      case AssistantUiState.sorry:
        return '속상하시겠어요...';
      case AssistantUiState.worried:
        return '걱정 마세요';
      case AssistantUiState.surprised:
        return '어머! 놀랐어요!';
      case AssistantUiState.speaking:
        return '말하고 있어요...';
      case AssistantUiState.listening:
        return '듣고 있어요...';
      case AssistantUiState.resting:
        return '잠시 휴식 중이에요';
    }
  }

  String get subtitle {
    switch (this) {
      case AssistantUiState.idle:
        return '화면을 눌러 말씀해 주세요';
      case AssistantUiState.greeting:
        return '저는 ARMI 입니다';
      case AssistantUiState.joy:
        return '무엇을 도와드릴까요?';
      case AssistantUiState.thanks:
        return '더 좋은 서비스로 보답할게요';
      case AssistantUiState.thinking:
        return '잠시만 기다려 주세요';
      case AssistantUiState.troubled:
        return '다시 설명해 주세요';
      case AssistantUiState.sorry:
        return '제가 도와드릴게요';
      case AssistantUiState.worried:
        return '차근차근 해결해 드릴게요';
      case AssistantUiState.surprised:
        return '무슨 일이 있으신가요?';
      case AssistantUiState.speaking:
        return '잠시만 기다려 주세요';
      case AssistantUiState.listening:
        return '말씀해 주세요';
      case AssistantUiState.resting:
        return '곧 다시 만나요!';
    }
  }

  String get debugLabel {
    switch (this) {
      case AssistantUiState.idle:
        return '01. 기본';
      case AssistantUiState.greeting:
        return '02. 반가워요';
      case AssistantUiState.joy:
        return '03. 기뻐요';
      case AssistantUiState.thanks:
        return '04. 고마워요';
      case AssistantUiState.thinking:
        return '05. 생각 중';
      case AssistantUiState.troubled:
        return '06. 고민돼요';
      case AssistantUiState.sorry:
        return '07. 속상해요';
      case AssistantUiState.worried:
        return '08. 걱정돼요';
      case AssistantUiState.surprised:
        return '09. 놀랐어요';
      case AssistantUiState.speaking:
        return '10. 말하는 중';
      case AssistantUiState.listening:
        return '11. 듣는 중';
      case AssistantUiState.resting:
        return '12. 휴식 중';
    }
  }

  Color get accentColor {
    switch (this) {
      case AssistantUiState.troubled:
      case AssistantUiState.sorry:
        return const Color(0xFF6EB2DD);
      case AssistantUiState.joy:
      case AssistantUiState.thanks:
      case AssistantUiState.resting:
        return ArmiColors.highlight;
      default:
        return ArmiColors.primary;
    }
  }

  bool get usesWaveLine {
    return this == AssistantUiState.greeting ||
        this == AssistantUiState.sorry ||
        this == AssistantUiState.resting;
  }

  bool get isFaceState {
    return this == AssistantUiState.troubled ||
        this == AssistantUiState.surprised;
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
      case AssistantUiState.greeting:
        return const CoreMotionProfile(
          breathingAmplitude: 0.02,
          rotationSpeed: 0.14,
          glowStrength: 0.78,
          waveIntensity: 0.55,
          energy: 0.82,
        );
      case AssistantUiState.joy:
        return const CoreMotionProfile(
          breathingAmplitude: 0.024,
          rotationSpeed: 0.12,
          glowStrength: 0.84,
          waveIntensity: 0.08,
          energy: 0.9,
        );
      case AssistantUiState.thanks:
        return const CoreMotionProfile(
          breathingAmplitude: 0.016,
          rotationSpeed: 0.09,
          glowStrength: 0.72,
          waveIntensity: 0.04,
          energy: 0.74,
        );
      case AssistantUiState.thinking:
        return const CoreMotionProfile(
          breathingAmplitude: 0.012,
          rotationSpeed: 0.24,
          glowStrength: 0.66,
          waveIntensity: 0.02,
          energy: 0.62,
        );
      case AssistantUiState.troubled:
        return const CoreMotionProfile(
          breathingAmplitude: 0.008,
          rotationSpeed: 0.05,
          glowStrength: 0.34,
          waveIntensity: 0,
          energy: 0.34,
        );
      case AssistantUiState.sorry:
        return const CoreMotionProfile(
          breathingAmplitude: 0.014,
          rotationSpeed: 0.12,
          glowStrength: 0.7,
          waveIntensity: 0.9,
          energy: 0.72,
        );
      case AssistantUiState.worried:
        return const CoreMotionProfile(
          breathingAmplitude: 0.015,
          rotationSpeed: 0.16,
          glowStrength: 0.74,
          waveIntensity: 0.12,
          energy: 0.76,
        );
      case AssistantUiState.surprised:
        return const CoreMotionProfile(
          breathingAmplitude: 0.028,
          rotationSpeed: 0.1,
          glowStrength: 0.9,
          waveIntensity: 0.05,
          energy: 0.94,
        );
      case AssistantUiState.speaking:
        return const CoreMotionProfile(
          breathingAmplitude: 0.03,
          rotationSpeed: 0.08,
          glowStrength: 0.86,
          waveIntensity: 1,
          energy: 0.96,
        );
      case AssistantUiState.listening:
        return const CoreMotionProfile(
          breathingAmplitude: 0.024,
          rotationSpeed: 0.14,
          glowStrength: 0.82,
          waveIntensity: 0.52,
          energy: 0.88,
        );
      case AssistantUiState.resting:
        return const CoreMotionProfile(
          breathingAmplitude: 0.01,
          rotationSpeed: 0.05,
          glowStrength: 0.46,
          waveIntensity: 0.7,
          energy: 0.44,
        );
    }
  }
}
