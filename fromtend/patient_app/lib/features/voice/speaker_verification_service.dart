import 'dart:io';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart' show rootBundle;
import 'package:path_provider/path_provider.dart';
import 'package:sherpa_onnx/sherpa_onnx.dart' as sherpa_onnx;

/// 발화자 검증 상태
enum SpeakerVerificationState {
  /// 초기화 전
  uninitialized,

  /// 모델 로딩 중
  loading,

  /// 준비 완료 (등록 안 됨)
  readyNoEnrollment,

  /// 준비 완료 (등록됨)
  readyEnrolled,

  /// 오류
  error,
}

/// sherpa_onnx 기반 온디바이스 발화자 검증 서비스.
///
/// 흐름:
/// 1. [initialize] — 모델 초기화 (프로필 자동 로드 없음)
/// 2. [hasVoiceProfile] / [loadProfile] — 저장된 프로필 확인 및 로드
/// 3. [enrollFromMultipleSamples] — 3문장 샘플 평균 임베딩으로 등록
/// 4. [verify] — 음성이 등록된 환자의 것인지 검증
class SpeakerVerificationService {
  // ── 모델 설정 ──────────────────────────────────────────────────────────────
  static const String _modelAssetPath =
      'assets/models/3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx';

  /// 검증 임계값 (0.0 ~ 1.0)
  static const double defaultThreshold = 0.6;

  /// 등록 시 문장당 최소 녹음 시간 (초)
  static const int minEnrollmentDurationSec = 3;

  /// 샘플 레이트
  static const int sampleRate = 16000;

  // ── 내부 상태 ──────────────────────────────────────────────────────────────
  static bool _bindingsInitialized = false;

  sherpa_onnx.SpeakerEmbeddingExtractor? _extractor;
  sherpa_onnx.SpeakerEmbeddingManager? _manager;

  SpeakerVerificationState _state = SpeakerVerificationState.uninitialized;
  String? _errorMessage;
  String? _enrolledPatientId;
  double _threshold = defaultThreshold;

  // ── Getters ────────────────────────────────────────────────────────────────
  SpeakerVerificationState get state => _state;
  String? get errorMessage => _errorMessage;
  String? get enrolledPatientId => _enrolledPatientId;
  bool get isInitialized =>
      _state != SpeakerVerificationState.uninitialized &&
      _state != SpeakerVerificationState.loading;
  bool get isEnrolled => _state == SpeakerVerificationState.readyEnrolled;
  double get threshold => _threshold;

  void setThreshold(double value) => _threshold = value.clamp(0.0, 1.0);

  // ── 초기화 ─────────────────────────────────────────────────────────────────

  /// 모델을 초기화합니다.
  ///
  /// 프로필 로드는 포함하지 않습니다.
  /// 초기화 후 [hasVoiceProfile] → [loadProfile] 을 별도로 호출하세요.
  Future<void> initialize() async {
    if (_state == SpeakerVerificationState.loading) return;

    debugPrint('[SpeakerVerification] initialize start');
    _state = SpeakerVerificationState.loading;
    _errorMessage = null;

    try {
      if (!_bindingsInitialized) {
        debugPrint('[SpeakerVerification] sherpa initBindings start');
        sherpa_onnx.initBindings();
        _bindingsInitialized = true;
        debugPrint('[SpeakerVerification] sherpa initBindings done');
      }

      final modelPath = await _copyAssetToCache(_modelAssetPath);
      debugPrint('[SpeakerVerification] model path=$modelPath');

      final config = sherpa_onnx.SpeakerEmbeddingExtractorConfig(
        model: modelPath,
        numThreads: 2,
        debug: false,
        provider: 'cpu',
      );

      _extractor = sherpa_onnx.SpeakerEmbeddingExtractor(config: config);
      debugPrint('[SpeakerVerification] extractor created dim=${_extractor!.dim}');

      _manager = sherpa_onnx.SpeakerEmbeddingManager(_extractor!.dim);

      _state = SpeakerVerificationState.readyNoEnrollment;
      debugPrint('[SpeakerVerification] initialize 완료');
    } catch (e) {
      _state = SpeakerVerificationState.error;
      _errorMessage = '발화자 검증 모델 초기화 실패: $e';
      debugPrint('[SpeakerVerification] initialize failed: $e');
    }
  }

  // ── 프로필 관리 ────────────────────────────────────────────────────────────

  /// 저장된 음성 프로필 파일이 존재하는지 확인합니다.
  Future<bool> hasVoiceProfile(String patientId) async {
    try {
      final file = await _profileFile(patientId);
      return file.exists();
    } catch (e) {
      debugPrint('[SpeakerVerification] hasVoiceProfile 오류: $e');
      return false;
    }
  }

  /// 저장된 음성 프로필을 로드합니다.
  ///
  /// 반환값: 로드 성공 여부
  Future<bool> loadProfile(String patientId) async {
    debugPrint('[SpeakerVerification] loadProfile patientId=$patientId');
    if (_extractor == null || _manager == null) {
      debugPrint('[SpeakerVerification] loadProfile 실패 — 초기화되지 않음');
      return false;
    }

    try {
      final file = await _profileFile(patientId);
      if (!await file.exists()) {
        debugPrint('[SpeakerVerification] loadProfile 파일 없음');
        return false;
      }

      final bytes = await file.readAsBytes();
      final embedding = Float32List.view(Uint8List.fromList(bytes).buffer);
      if (embedding.isEmpty) {
        debugPrint('[SpeakerVerification] loadProfile 임베딩 비어 있음');
        return false;
      }

      // 기존 등록 제거
      if (_enrolledPatientId != null) {
        _manager!.remove(_enrolledPatientId!);
      }

      final success = _manager!.add(name: patientId, embedding: embedding);
      if (success) {
        _enrolledPatientId = patientId;
        _state = SpeakerVerificationState.readyEnrolled;
        debugPrint('[SpeakerVerification] loadProfile 완료: $patientId');
      }
      return success;
    } catch (e) {
      debugPrint('[SpeakerVerification] loadProfile 실패: $e');
      return false;
    }
  }

  /// 음성 프로필을 삭제합니다.
  Future<void> clearProfile(String patientId) async {
    try {
      if (_enrolledPatientId == patientId && _manager != null) {
        _manager!.remove(patientId);
        _enrolledPatientId = null;
        _state = SpeakerVerificationState.readyNoEnrollment;
      }
      final file = await _profileFile(patientId);
      if (await file.exists()) await file.delete();
      debugPrint('[SpeakerVerification] clearProfile 완료: $patientId');
    } catch (e) {
      debugPrint('[SpeakerVerification] clearProfile 실패: $e');
    }
  }

  // ── 등록 ───────────────────────────────────────────────────────────────────

  /// 단일 오디오 샘플로 환자 음성을 등록합니다.
  ///
  /// [audioSamples] - 16kHz, Float32 정규화된 오디오 샘플 (-1.0 ~ 1.0)
  /// [patientId]    - 환자 식별자
  Future<bool> enrollPatient({
    required Float32List audioSamples,
    required String patientId,
  }) async {
    if (_extractor == null || _manager == null) {
      _errorMessage = '서비스가 초기화되지 않았습니다.';
      return false;
    }

    final durationSec = audioSamples.length / sampleRate;
    if (durationSec < minEnrollmentDurationSec) {
      _errorMessage =
          '녹음 시간이 너무 짧습니다. (${durationSec.toStringAsFixed(1)}초 / 최소 $minEnrollmentDurationSec초)';
      return false;
    }

    try {
      final embedding = _computeEmbedding(audioSamples);
      if (embedding == null) {
        _errorMessage = '임베딩 추출에 실패했습니다. 다시 녹음해주세요.';
        return false;
      }
      return await _addAndSave(patientId, embedding);
    } catch (e) {
      _errorMessage = '등록 중 오류: $e';
      debugPrint('[SpeakerVerification] enrollPatient 오류: $e');
      return false;
    }
  }

  /// 여러 오디오 샘플에서 임베딩을 추출하고 평균을 내어 등록합니다.
  ///
  /// 3문장 등록 플로우에서 사용합니다.
  Future<bool> enrollFromMultipleSamples({
    required List<Float32List> audioSamplesList,
    required String patientId,
  }) async {
    if (_extractor == null || _manager == null) {
      _errorMessage = '서비스가 초기화되지 않았습니다.';
      return false;
    }
    if (audioSamplesList.isEmpty) {
      _errorMessage = '오디오 샘플이 없습니다.';
      return false;
    }

    debugPrint(
        '[SpeakerVerification] enrollFromMultipleSamples: ${audioSamplesList.length}개 샘플');

    try {
      final embeddings = <Float32List>[];
      for (int i = 0; i < audioSamplesList.length; i++) {
        final emb = _computeEmbedding(audioSamplesList[i]);
        if (emb != null) {
          embeddings.add(emb);
          debugPrint(
              '[SpeakerVerification] 샘플 ${i + 1}/${audioSamplesList.length} 임베딩 추출 완료');
        } else {
          debugPrint(
              '[SpeakerVerification] 샘플 ${i + 1}/${audioSamplesList.length} 임베딩 추출 실패');
        }
      }

      if (embeddings.isEmpty) {
        _errorMessage = '유효한 임베딩을 추출하지 못했습니다. 다시 녹음해 주세요.';
        return false;
      }

      final avgEmbedding = _averageEmbeddings(embeddings);
      debugPrint(
          '[SpeakerVerification] 평균 임베딩 생성 완료 (${embeddings.length}/${audioSamplesList.length}개 유효)');

      return await _addAndSave(patientId, avgEmbedding);
    } catch (e) {
      _errorMessage = '등록 중 오류: $e';
      debugPrint('[SpeakerVerification] enrollFromMultipleSamples 오류: $e');
      return false;
    }
  }

  // ── 검증 ───────────────────────────────────────────────────────────────────

  /// 음성이 등록된 환자의 것인지 검증합니다.
  ///
  /// [audioSamples] - 16kHz, Float32 정규화된 오디오 샘플
  bool verify(Float32List audioSamples) {
    if (_extractor == null || _manager == null || _enrolledPatientId == null) {
      return false;
    }

    try {
      final embedding = _computeEmbedding(audioSamples);
      if (embedding == null) {
        debugPrint('[SpeakerVerification] verify: 임베딩 추출 실패 (오디오 너무 짧거나 무음)');
        return false;
      }

      // 임계값별 결과를 로그로 출력해 실제 유사도 범위를 파악한다.
      final at30 = _manager!.verify(name: _enrolledPatientId!, embedding: embedding, threshold: 0.30);
      final at40 = _manager!.verify(name: _enrolledPatientId!, embedding: embedding, threshold: 0.40);
      final at50 = _manager!.verify(name: _enrolledPatientId!, embedding: embedding, threshold: 0.50);
      final at60 = _manager!.verify(name: _enrolledPatientId!, embedding: embedding, threshold: 0.60);
      debugPrint('[SpeakerVerification] verify @0.30=$at30 @0.40=$at40 @0.50=$at50 @0.60=$at60 (active=$_threshold)');

      final result = _manager!.verify(
        name: _enrolledPatientId!,
        embedding: embedding,
        threshold: _threshold,
      );
      return result;
    } catch (e) {
      debugPrint('[SpeakerVerification] 검증 오류: $e');
      return false;
    }
  }

  /// 검증 점수를 반환합니다.
  ///
  /// Note: sherpa_onnx API는 실수 유사도 점수를 직접 제공하지 않아
  /// threshold=0.0 으로 verify 호출 결과(1.0 / 0.0)를 반환합니다.
  /// 오류 또는 초기화 미완료 시 -1.0 반환.
  double getScore(Float32List audioSamples) {
    if (_extractor == null || _manager == null || _enrolledPatientId == null) {
      return -1.0;
    }

    try {
      final embedding = _computeEmbedding(audioSamples);
      if (embedding == null) return -1.0;

      final passed = _manager!.verify(
        name: _enrolledPatientId!,
        embedding: embedding,
        threshold: 0.0,
      );
      final score = passed ? 1.0 : 0.0;
      debugPrint('[SpeakerVerification] score=$score');
      return score;
    } catch (e) {
      debugPrint('[SpeakerVerification] score 계산 오류: $e');
      return -1.0;
    }
  }

  // ── 등록 삭제 ──────────────────────────────────────────────────────────────

  /// 현재 등록된 환자의 프로필을 삭제합니다.
  Future<void> removeEnrollment() async {
    if (_enrolledPatientId != null) {
      await clearProfile(_enrolledPatientId!);
    }
    debugPrint('[SpeakerVerification] 등록 삭제 완료');
  }

  // ── 리소스 해제 ────────────────────────────────────────────────────────────

  void dispose() {
    _manager?.free();
    _extractor?.free();
    _manager = null;
    _extractor = null;
    _state = SpeakerVerificationState.uninitialized;
  }

  // ── Private 메서드 ─────────────────────────────────────────────────────────

  /// 임베딩 매니저에 추가하고 파일로 저장합니다.
  Future<bool> _addAndSave(String patientId, Float32List embedding) async {
    if (_enrolledPatientId != null) {
      _manager!.remove(_enrolledPatientId!);
    }

    final success = _manager!.add(name: patientId, embedding: embedding);
    if (success) {
      _enrolledPatientId = patientId;
      _state = SpeakerVerificationState.readyEnrolled;
      _errorMessage = null;
      await _saveEmbedding(patientId, embedding);
      debugPrint('[SpeakerVerification] enrolled: $patientId');
    } else {
      _errorMessage = '매니저에 등록 실패';
      debugPrint('[SpeakerVerification] _addAndSave 실패: $patientId');
    }
    return success;
  }

  /// 오디오 샘플에서 임베딩 벡터를 추출합니다.
  Float32List? _computeEmbedding(Float32List audioSamples) {
    if (_extractor == null) return null;

    final stream = _extractor!.createStream();
    stream.acceptWaveform(samples: audioSamples, sampleRate: sampleRate);
    stream.inputFinished();

    if (!_extractor!.isReady(stream)) {
      stream.free();
      return null;
    }

    final embedding = _extractor!.compute(stream);
    stream.free();
    return embedding;
  }

  /// 여러 임베딩의 요소별 평균을 계산합니다.
  static Float32List _averageEmbeddings(List<Float32List> embeddings) {
    if (embeddings.length == 1) return embeddings.first;

    final dim = embeddings.first.length;
    final avg = Float32List(dim);

    for (final emb in embeddings) {
      for (int i = 0; i < dim; i++) {
        avg[i] += emb[i];
      }
    }
    for (int i = 0; i < dim; i++) {
      avg[i] /= embeddings.length;
    }
    return avg;
  }

  /// assets 파일을 캐시 디렉토리로 복사하고 경로를 반환합니다.
  Future<String> _copyAssetToCache(String assetPath) async {
    final cacheDir = await getApplicationCacheDirectory();
    final fileName = assetPath.split('/').last;
    final targetFile = File('${cacheDir.path}/$fileName');

    if (await targetFile.exists()) {
      debugPrint('[SpeakerVerification] 캐시된 모델 사용: ${targetFile.path}');
      return targetFile.path;
    }

    debugPrint(
        '[SpeakerVerification] 모델 복사 중: $assetPath → ${targetFile.path}');
    final byteData = await rootBundle.load(assetPath);
    await targetFile.writeAsBytes(
      byteData.buffer.asUint8List(byteData.offsetInBytes, byteData.lengthInBytes),
    );
    debugPrint('[SpeakerVerification] 모델 복사 완료');
    return targetFile.path;
  }

  /// patientId 기반 프로필 파일 객체를 반환합니다.
  Future<File> _profileFile(String patientId) async {
    final dir = await getApplicationDocumentsDirectory();
    return File('${dir.path}/armi_voice_profile_$patientId.bin');
  }

  /// 임베딩을 patientId 기반 파일로 저장합니다.
  Future<void> _saveEmbedding(String patientId, Float32List embedding) async {
    try {
      final file = await _profileFile(patientId);
      await file.writeAsBytes(embedding.buffer.asUint8List());
      debugPrint('[SpeakerVerification] 임베딩 저장 완료: ${file.path}');
    } catch (e) {
      debugPrint('[SpeakerVerification] 임베딩 저장 실패: $e');
    }
  }
}
