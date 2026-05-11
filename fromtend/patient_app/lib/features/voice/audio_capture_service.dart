import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:record/record.dart';

/// PCM 오디오 캡처 서비스.
///
/// `record` 패키지를 사용하여 16kHz, 16-bit Mono PCM 포맷으로
/// 마이크 오디오를 캡처합니다.
/// 발화자 검증을 위한 임베딩 추출에 사용됩니다.
class AudioCaptureService {
  final AudioRecorder _recorder = AudioRecorder();

  bool _isRecording = false;
  StreamSubscription<Uint8List>? _streamSubscription;
  final List<Float32List> _buffer = [];

  /// PCM 청크를 Float32List로 변환하여 외부로 브로드캐스트하는 스트림.
  /// [startRecording] 이후에 구독 가능하며 [stopRecording] 호출 시 닫힌다.
  /// VAD 등 실시간 오디오 분석에 활용된다.
  StreamController<Float32List>? _chunkController;
  Stream<Float32List>? get chunkStream => _chunkController?.stream;

  /// 현재 녹음 중인지 여부
  bool get isRecording => _isRecording;

  /// 녹음을 시작합니다 (16kHz, 16-bit Mono PCM 스트리밍).
  Future<bool> startRecording() async {
    try {
      final hasPermission = await _recorder.hasPermission();
      debugPrint('[AudioCapture] permission=$hasPermission');
      if (!hasPermission) {
        return false;
      }

      _buffer.clear();
      _chunkController = StreamController<Float32List>.broadcast();

      final stream = await _recorder.startStream(
        const RecordConfig(
          encoder: AudioEncoder.pcm16bits,
          sampleRate: 16000,
          numChannels: 1,
          bitRate: 16000 * 16,
        ),
      );

      _streamSubscription = stream.listen(
        (Uint8List pcmBytes) {
          final floatSamples = _pcm16ToFloat32(pcmBytes);
          _buffer.add(floatSamples);
          _chunkController?.add(floatSamples);
        },
        onError: (error) {
          debugPrint('[AudioCapture] 스트림 오류: $error');
        },
      );

      _isRecording = true;
      debugPrint('[AudioCapture] recording started');
      return true;
    } catch (e) {
      debugPrint('[AudioCapture] 녹음 시작 실패: $e');
      return false;
    }
  }

  /// 녹음을 중지하고 전체 오디오 데이터를 반환합니다.
  ///
  /// 반환값: Float32List (16kHz, -1.0 ~ 1.0 정규화된 오디오 샘플)
  Future<Float32List?> stopRecording() async {
    try {
      await _streamSubscription?.cancel();
      _streamSubscription = null;
      await _chunkController?.close();
      _chunkController = null;
      await _recorder.stop();
      _isRecording = false;

      if (_buffer.isEmpty) return null;
      final result = _concatenateChunks(_buffer);
      debugPrint('[AudioCapture] recording stopped samples=${result.length}');
      return result;
    } catch (e) {
      debugPrint('[AudioCapture] 녹음 중지 실패: $e');
      _isRecording = false;
      return null;
    }
  }

  /// 현재까지 녹음된 시간(초)
  double getRecordingDurationSec() {
    int totalSamples = 0;
    for (final chunk in _buffer) {
      totalSamples += chunk.length;
    }
    return totalSamples / 16000.0;
  }

  /// 리소스 해제
  void dispose() {
    _streamSubscription?.cancel();
    _chunkController?.close();
    _chunkController = null;
    _recorder.dispose();
  }

  // ── Private ────────────────────────────────────────────────────────────────

  /// 16-bit PCM → Float32 변환 (-1.0 ~ 1.0 정규화)
  static Float32List _pcm16ToFloat32(Uint8List pcmBytes) {
    final int numSamples = pcmBytes.length ~/ 2;
    final Float32List floatSamples = Float32List(numSamples);
    final byteData = ByteData.sublistView(pcmBytes);

    for (int i = 0; i < numSamples; i++) {
      final int sample = byteData.getInt16(i * 2, Endian.little);
      floatSamples[i] = sample / 32768.0;
    }

    return floatSamples;
  }

  /// 여러 청크를 하나로 합칩니다.
  static Float32List _concatenateChunks(List<Float32List> chunks) {
    if (chunks.isEmpty) return Float32List(0);
    if (chunks.length == 1) return chunks.first;

    final totalLength = chunks.fold<int>(0, (sum, c) => sum + c.length);
    final result = Float32List(totalLength);

    int offset = 0;
    for (final chunk in chunks) {
      result.setAll(offset, chunk);
      offset += chunk.length;
    }

    return result;
  }
}
