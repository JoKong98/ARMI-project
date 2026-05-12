import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// 발화자 검증 결과 DTO.
class NativeVerificationResultDto {
  final bool accepted;
  final double score;
  final double threshold;
  final String? reason;

  const NativeVerificationResultDto({
    required this.accepted,
    required this.score,
    required this.threshold,
    this.reason,
  });

  factory NativeVerificationResultDto.fromMap(Map<Object?, Object?> map) {
    return NativeVerificationResultDto(
      accepted: map['accepted'] as bool? ?? false,
      score: (map['score'] as num?)?.toDouble() ?? 0.0,
      threshold: (map['threshold'] as num?)?.toDouble() ?? 0.60,
      reason: map['reason'] as String?,
    );
  }

  @override
  String toString() =>
      'NativeVerificationResultDto(accepted=$accepted, score=$score, '
      'threshold=$threshold, reason=$reason)';
}

/// Android 네이티브 발화자 검증 MethodChannel 클라이언트.
///
/// Channel: armi/native_speaker_verification
/// Android 이외 플랫폼에서는 각 메서드가 즉시 반환(no-op)된다.
class NativeSpeakerVerificationClient {
  static const MethodChannel _channel =
      MethodChannel('armi/native_speaker_verification');

  /// 서비스를 초기화한다. [patientId]를 내부 상태에 설정한다.
  /// @return 초기화 성공 여부
  Future<bool> initialize(String patientId) async {
    if (!Platform.isAndroid) {
      debugPrint('[NativeSpeakerVerClient] non-Android: initialize skipped');
      return false;
    }
    final result = await _channel.invokeMethod<bool>(
      'initializeSpeakerVerification',
      {'patientId': patientId},
    );
    debugPrint('[NativeSpeakerVerClient] initialize patientId=$patientId result=$result');
    return result ?? false;
  }

  /// 현재 서비스 상태를 조회한다.
  Future<Map<Object?, Object?>> getStatus() async {
    if (!Platform.isAndroid) return {};
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'getSpeakerVerificationStatus',
    );
    return raw ?? {};
  }

  /// [patientId]에 대한 등록 프로파일이 존재하는지 확인한다.
  Future<bool> hasVoiceProfile(String patientId) async {
    if (!Platform.isAndroid) return false;
    final result = await _channel.invokeMethod<bool>(
      'hasVoiceProfile',
      {'patientId': patientId},
    );
    return result ?? false;
  }

  /// [patientId]의 등록 프로파일을 삭제한다.
  Future<void> clearVoiceProfile(String patientId) async {
    if (!Platform.isAndroid) return;
    await _channel.invokeMethod<void>(
      'clearVoiceProfile',
      {'patientId': patientId},
    );
  }

  /// Stub 등록: 더미 프로파일 파일을 생성한다.
  Future<NativeVerificationResultDto> enrollVoiceProfileStub(
    String patientId,
  ) async {
    if (!Platform.isAndroid) {
      return const NativeVerificationResultDto(
        accepted: false,
        score: 0.0,
        threshold: 0.60,
        reason: 'non_android',
      );
    }
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'enrollVoiceProfileStub',
      {'patientId': patientId},
    );
    return NativeVerificationResultDto.fromMap(raw ?? {});
  }

  /// Stub 검증: 프로파일 존재 여부로 결과를 반환한다.
  Future<NativeVerificationResultDto> verifyVoiceProfileStub(
    String patientId,
  ) async {
    if (!Platform.isAndroid) {
      return const NativeVerificationResultDto(
        accepted: false,
        score: 0.0,
        threshold: 0.60,
        reason: 'non_android',
      );
    }
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'verifyVoiceProfileStub',
      {'patientId': patientId},
    );
    return NativeVerificationResultDto.fromMap(raw ?? {});
  }
}
