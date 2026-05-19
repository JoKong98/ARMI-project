import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// 발화자 검증 결과 DTO.
class NativeVerificationResultDto {
  final bool accepted;
  final double score;
  final double threshold;
  final String? reason;

  /// 캡처 기반 검증(verifyCapturedVoiceProfileStub) 시 함께 반환되는 메타데이터.
  final int? sampleCount;
  final int? durationMs;
  final double? rms;

  const NativeVerificationResultDto({
    required this.accepted,
    required this.score,
    required this.threshold,
    this.reason,
    this.sampleCount,
    this.durationMs,
    this.rms,
  });

  factory NativeVerificationResultDto.fromMap(Map<Object?, Object?> map) {
    return NativeVerificationResultDto(
      accepted: map['accepted'] as bool? ?? false,
      score: (map['score'] as num?)?.toDouble() ?? 0.0,
      threshold: (map['threshold'] as num?)?.toDouble() ?? 0.60,
      reason: map['reason'] as String?,
      sampleCount: (map['sampleCount'] as num?)?.toInt(),
      durationMs: (map['durationMs'] as num?)?.toInt(),
      rms: (map['rms'] as num?)?.toDouble(),
    );
  }

  @override
  String toString() =>
      'NativeVerificationResultDto(accepted=$accepted, score=$score, '
      'threshold=$threshold, reason=$reason, '
      'sampleCount=$sampleCount, durationMs=$durationMs, rms=$rms)';
}

/// 캡처 기반 등록(enrollCapturedVoiceProfileStub) 결과 DTO.
class NativeCaptureEnrollResultDto {
  final bool success;
  final int sampleCount;
  final int durationMs;
  final double rms;
  final String? error;

  const NativeCaptureEnrollResultDto({
    required this.success,
    required this.sampleCount,
    required this.durationMs,
    required this.rms,
    this.error,
  });

  factory NativeCaptureEnrollResultDto.fromMap(Map<Object?, Object?> map) {
    return NativeCaptureEnrollResultDto(
      success: map['success'] as bool? ?? false,
      sampleCount: (map['sampleCount'] as num?)?.toInt() ?? 0,
      durationMs: (map['durationMs'] as num?)?.toInt() ?? 0,
      rms: (map['rms'] as num?)?.toDouble() ?? 0.0,
      error: map['error'] as String?,
    );
  }

  @override
  String toString() =>
      'NativeCaptureEnrollResultDto(success=$success, sampleCount=$sampleCount, '
      'durationMs=${durationMs}ms, rms=${rms.toStringAsFixed(4)}, error=$error)';
}

/// 오디오 캡처 결과 메타데이터 DTO (samples는 Native 내부용 — Flutter로 전달 안 됨).
class NativeAudioCaptureResultDto {
  final bool success;
  final int sampleRate;
  final int durationMs;
  final int sampleCount;
  final double rms;
  final String? error;

  const NativeAudioCaptureResultDto({
    required this.success,
    required this.sampleRate,
    required this.durationMs,
    required this.sampleCount,
    required this.rms,
    this.error,
  });

  factory NativeAudioCaptureResultDto.fromMap(Map<Object?, Object?> map) {
    return NativeAudioCaptureResultDto(
      success: map['success'] as bool? ?? false,
      sampleRate: (map['sampleRate'] as num?)?.toInt() ?? 0,
      durationMs: (map['durationMs'] as num?)?.toInt() ?? 0,
      sampleCount: (map['sampleCount'] as num?)?.toInt() ?? 0,
      rms: (map['rms'] as num?)?.toDouble() ?? 0.0,
      error: map['error'] as String?,
    );
  }

  @override
  String toString() =>
      'NativeAudioCaptureResultDto(success=$success, sampleRate=$sampleRate, '
      'durationMs=${durationMs}ms, sampleCount=$sampleCount, '
      'rms=${rms.toStringAsFixed(4)}, error=$error)';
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

  /// 오디오 캡처를 시작한다.
  /// [preferMic] true이면 MIC 소스를 우선 사용한다.
  ///   SpeechRecognizer와 동시에 실행할 때 VOICE_RECOGNITION 충돌을 피하기 위해 true로 전달한다.
  /// @return true: 시작 성공 / false: 권한 없음 또는 초기화 실패
  Future<bool> startNativeAudioCapture({bool preferMic = false}) async {
    if (!Platform.isAndroid) {
      debugPrint('[NativeSpeakerVerClient] non-Android: startNativeAudioCapture skipped');
      return false;
    }
    final result = await _channel.invokeMethod<bool>(
      'startNativeAudioCapture',
      {'preferMic': preferMic},
    );
    debugPrint('[NativeSpeakerVerClient] startNativeAudioCapture preferMic=$preferMic result=$result');
    return result ?? false;
  }

  /// 오디오 캡처를 중지하고 메타데이터를 반환한다.
  /// Native에서 join(2000) 대기 포함 — 백그라운드 처리 후 반환된다.
  Future<NativeAudioCaptureResultDto> stopNativeAudioCapture() async {
    if (!Platform.isAndroid) {
      return const NativeAudioCaptureResultDto(
        success: false,
        sampleRate: 0,
        durationMs: 0,
        sampleCount: 0,
        rms: 0.0,
        error: 'non_android',
      );
    }
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'stopNativeAudioCapture',
    );
    final dto = NativeAudioCaptureResultDto.fromMap(raw ?? {});
    debugPrint('[NativeSpeakerVerClient] stopNativeAudioCapture $dto');
    return dto;
  }

  /// 마지막 캡처 PCM을 WAV로 저장하고 파일 경로를 반환한다 (PoC 검증용).
  /// stopNativeAudioCapture() 이후 호출. 실패 시 null.
  Future<String?> saveLastCapturedWav() async {
    if (!Platform.isAndroid) return null;
    try {
      final path = await _channel.invokeMethod<String>('saveLastCapturedWav');
      debugPrint('[AUDIO RECORD] saveLastCapturedWav path=$path');
      return path;
    } catch (e) {
      debugPrint('[AUDIO RECORD] saveLastCapturedWav failed: $e');
      return null;
    }
  }

  /// 현재 오디오 캡처 상태를 조회한다.
  Future<Map<Object?, Object?>> getNativeAudioCaptureStatus() async {
    if (!Platform.isAndroid) return {};
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'getNativeAudioCaptureStatus',
    );
    return raw ?? {};
  }

  /// 마지막 캡처된 오디오로 stub 등록을 수행한다.
  /// stopNativeAudioCapture() 이후에 호출해야 한다.
  /// samples는 Kotlin 내부에서만 사용 — Flutter로 전달되지 않는다.
  Future<NativeCaptureEnrollResultDto> enrollCapturedVoiceProfileStub(
    String patientId,
  ) async {
    if (!Platform.isAndroid) {
      return const NativeCaptureEnrollResultDto(
        success: false,
        sampleCount: 0,
        durationMs: 0,
        rms: 0.0,
        error: 'non_android',
      );
    }
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'enrollCapturedVoiceProfileStub',
      {'patientId': patientId},
    );
    final dto = NativeCaptureEnrollResultDto.fromMap(raw ?? {});
    debugPrint('[NativeSpeakerVerClient] enrollCapturedStub $dto');
    return dto;
  }

  /// 마지막 캡처된 오디오로 stub 검증을 수행한다.
  /// stopNativeAudioCapture() 이후에 호출해야 한다.
  Future<NativeVerificationResultDto> verifyCapturedVoiceProfileStub(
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
      'verifyCapturedVoiceProfileStub',
      {'patientId': patientId},
    );
    final dto = NativeVerificationResultDto.fromMap(raw ?? {});
    debugPrint('[NativeSpeakerVerClient] verifyCapturedStub $dto');
    return dto;
  }

  /// 마지막 캡처된 오디오로 실제 임베딩 기반 등록을 수행한다.
  /// stopNativeAudioCapture() 이후에 호출해야 한다.
  Future<NativeCaptureEnrollResultDto> enrollCapturedVoiceProfile(
    String patientId,
  ) async {
    if (!Platform.isAndroid) {
      return const NativeCaptureEnrollResultDto(
        success: false,
        sampleCount: 0,
        durationMs: 0,
        rms: 0.0,
        error: 'non_android',
      );
    }
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'enrollCapturedVoiceProfile',
      {'patientId': patientId},
    );
    final dto = NativeCaptureEnrollResultDto.fromMap(raw ?? {});
    debugPrint('[NativeSpeakerVerClient] enrollCaptured(embedding) $dto');
    return dto;
  }

  /// 마지막 캡처된 오디오로 실제 임베딩 기반 검증을 수행한다.
  /// stopNativeAudioCapture() 이후에 호출해야 한다.
  Future<NativeVerificationResultDto> verifyCapturedVoiceProfile(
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
      'verifyCapturedVoiceProfile',
      {'patientId': patientId},
    );
    final dto = NativeVerificationResultDto.fromMap(raw ?? {});
    debugPrint('[NativeSpeakerVerClient] verifyCaptured(embedding) $dto');
    return dto;
  }

  // ── VAD 캡처 + LINEAR16 반환 API ─────────────────────────────────────────

  /// VAD 기반 자동 종료 오디오 캡처를 수행한다.
  /// 최소 [minMs]ms 녹음 후 [silenceMs]ms 연속 무음 또는 [maxMs]ms 초과 시 자동 종료.
  /// AudioRecord를 단독으로 사용한다 (SpeechRecognizer와 동시 실행 없음).
  /// 결과는 Kotlin 내부 lastResult에 저장되어 verifyCapturedVoiceProfile에서 참조된다.
  Future<NativeAudioCaptureResultDto> captureWithVad({
    int maxMs = 6000,
    int minMs = 800,
    int silenceMs = 1000,
    double rmsThreshold = 0.01,
  }) async {
    if (!Platform.isAndroid) {
      return const NativeAudioCaptureResultDto(
        success: false,
        sampleRate: 0,
        durationMs: 0,
        sampleCount: 0,
        rms: 0.0,
        error: 'non_android',
      );
    }
    debugPrint(
      '[AUDIO RECORD] captureWithVad maxMs=$maxMs minMs=$minMs '
      'silenceMs=$silenceMs rmsThreshold=$rmsThreshold',
    );
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'captureWithVad',
      {
        'maxMs': maxMs,
        'minMs': minMs,
        'silenceMs': silenceMs,
        'rmsThreshold': rmsThreshold,
      },
    );
    final dto = NativeAudioCaptureResultDto.fromMap(raw ?? {});
    debugPrint('[AUDIO RECORD] captureWithVad result=$dto');
    return dto;
  }

  /// 마지막 캡처 오디오를 LINEAR16 ByteArray로 반환한다 (Google STT 전달용).
  /// captureWithVad() 이후에 호출해야 한다.
  Future<Uint8List?> getLastCapturedLinear16() async {
    if (!Platform.isAndroid) return null;
    try {
      final bytes = await _channel.invokeMethod<Uint8List>('getLastCapturedLinear16');
      debugPrint('[AUDIO RECORD] getLastCapturedLinear16 bytes=${bytes?.length}');
      return bytes;
    } catch (e) {
      debugPrint('[AUDIO RECORD] getLastCapturedLinear16 error: $e');
      return null;
    }
  }

  // ── 직접 샘플 전달 API (Flutter PCM → Kotlin 임베딩 추출) ──────────────────

  /// [patientId]에 대한 실제 임베딩 프로파일이 존재하는지 확인한다.
  /// stub 프로파일(mode=native_capture_stub)은 false를 반환한다.
  Future<bool> hasEmbeddingVoiceProfile(String patientId) async {
    if (!Platform.isAndroid) return false;
    final result = await _channel.invokeMethod<bool>(
      'hasEmbeddingVoiceProfile',
      {'patientId': patientId},
    );
    debugPrint('[NativeSpeakerVerClient] hasEmbeddingVoiceProfile patientId=$patientId result=$result');
    return result ?? false;
  }

  /// Flutter에서 캡처한 PCM 샘플을 Kotlin으로 전달하여 임베딩 등록을 수행한다.
  ///
  /// [samples]는 Float32 정규화된 PCM (16 kHz). 3문장을 이어붙인 배열을 권장.
  /// Kotlin에서 ONNX 임베딩을 추출하여 프로파일로 저장한다.
  Future<NativeCaptureEnrollResultDto> enrollSamplesVoiceProfile({
    required String patientId,
    required Float32List samples,
    int sampleRate = 16000,
  }) async {
    if (!Platform.isAndroid) {
      return const NativeCaptureEnrollResultDto(
        success: false,
        sampleCount: 0,
        durationMs: 0,
        rms: 0.0,
        error: 'non_android',
      );
    }
    // Float32List → Uint8List (little-endian, Kotlin ByteBuffer.LITTLE_ENDIAN과 대응)
    final bytes = samples.buffer.asUint8List(
      samples.offsetInBytes,
      samples.lengthInBytes,
    );
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'enrollSamplesVoiceProfile',
      {'patientId': patientId, 'samples': bytes, 'sampleRate': sampleRate},
    );
    final dto = NativeCaptureEnrollResultDto.fromMap(raw ?? {});
    debugPrint('[NativeSpeakerVerClient] enrollSamples(embedding) $dto');
    return dto;
  }

  /// Flutter에서 캡처한 PCM 샘플을 Kotlin으로 전달하여 임베딩 검증을 수행한다.
  ///
  /// [samples]는 Float32 정규화된 PCM (16 kHz).
  /// Kotlin에서 쿼리 임베딩을 추출하고 저장된 프로파일과 cosine similarity를 비교한다.
  Future<NativeVerificationResultDto> verifySamplesVoiceProfile({
    required String patientId,
    required Float32List samples,
    int sampleRate = 16000,
  }) async {
    if (!Platform.isAndroid) {
      return const NativeVerificationResultDto(
        accepted: false,
        score: 0.0,
        threshold: 0.60,
        reason: 'non_android',
      );
    }
    final bytes = samples.buffer.asUint8List(
      samples.offsetInBytes,
      samples.lengthInBytes,
    );
    final raw = await _channel.invokeMethod<Map<Object?, Object?>>(
      'verifySamplesVoiceProfile',
      {'patientId': patientId, 'samples': bytes, 'sampleRate': sampleRate},
    );
    final dto = NativeVerificationResultDto.fromMap(raw ?? {});
    debugPrint('[NativeSpeakerVerClient] verifySamples(embedding) $dto');
    return dto;
  }
}
