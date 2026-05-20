import 'dart:async';
import 'dart:math' show min, sqrt;
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import '../api/armi_tablet_session_store.dart';
import '../api/models/armi_api_models.dart';
import '../api/repositories/spring_armi_api_repository.dart';
import '../api/armi_api_exception.dart';
import '../voice/audio_capture_service.dart';
import '../voice/native_speaker_verification_client.dart';
import '../../screens/patient_tesseract_home_screen.dart';
import 'armi_loading_screen.dart';
import 'armi_result_screen.dart';
import 'toss_page_route.dart';

/// 발화자 등록 단계
enum _EnrollmentStep {
  /// 모델 초기화 중
  initializing,

  /// 문장 표시 + 짧은 준비 대기 (1.2s 후 마이크 활성)
  preRecording,

  /// 마이크 활성, 발화 시작 대기 (VAD)
  listening,

  /// 발화 감지됨 — PCM 수집 중
  recording,

  /// 임베딩 추출 / 등록 처리 중
  processing,

  /// 검증 테스트 대기 (수동 마이크 탭)
  verifyReady,

  /// 검증 녹음 중
  verifyRecording,

  /// 검증 결과 확인 중
  verifyProcessing,

  /// 완료 (검증 통과 여부는 [_verificationPassed] 참조)
  success,

  /// 오류
  failed,
}

/// 발화자 음성 등록 화면 (3문장 자동 등록 플로우).
///
/// 흐름:
/// 1. 모델 초기화 + 기존 프로필 확인
/// 2. 3개 문장 순서대로 자동 녹음
///    preRecording (1.2s 대기) → listening (VAD 대기) → recording (발화 감지 후)
///    → 무음 1.5s 지속 시 자동 종료 / fallback 15s
/// 3. 3개 임베딩 평균 → 등록
/// 4. 검증 테스트 — 추가 발화 후 본인 확인
/// 5. 성공 시 서버에 voiceRegistered 전송 → 다음 화면
class ArmiSpeakerEnrollmentScreen extends StatefulWidget {
  const ArmiSpeakerEnrollmentScreen({super.key, this.name, this.fromHome = false});

  /// 직전 단계에서 인식한 환자 이름. 결과 화면에 표시된다.
  final String? name;

  /// true = 홈 화면에서 진입 (음성 학습 메뉴).
  /// 완료 시 pushReplacement/pushAndRemoveUntil 대신 Navigator.pop()으로 복귀.
  final bool fromHome;

  @override
  State<ArmiSpeakerEnrollmentScreen> createState() =>
      _ArmiSpeakerEnrollmentScreenState();
}

class _ArmiSpeakerEnrollmentScreenState
    extends State<ArmiSpeakerEnrollmentScreen> with TickerProviderStateMixin {
  // ── 등록 문장 ────────────────────────────────────────────────────────────
  // 다양한 음소·길이·리듬을 커버해 화자 임베딩 품질 향상
  static const List<String> _sentences = [
    '아미야, 물 가져다줘.',
    '아미야, 간호사 불러줘.',
    '아미야, 고마워.',
    '아미야, 불편한 곳이 있어요.',
    '아미야, 화장실에 가고 싶어요.',
    '배가 아파서 불편해요.',
    '오늘 날씨가 좋네요.',
    '조금 더 쉬고 싶어요.',
    '이불이 너무 더워요.',
    '저는 지금 많이 피곤해요.',
    '창문 좀 열어 주세요.',
    '약을 먹어야 할 시간이에요.',
    '따뜻한 물 한 잔 마시고 싶어요.',
    '빨리 나아서 집에 가고 싶어요.',
    '오늘 점심이 맛있었어요.',
  ];

  // ── VAD 매개변수 ──────────────────────────────────────────────────────────

  /// 발화 시작 감지 RMS 임계값 (Float32 정규화, 0.0–1.0 범위).
  /// 보통 대화 음성의 RMS는 0.02–0.1, 배경 소음은 0.001–0.01.
  static const double _speechRmsThreshold = 0.020;

  /// 무음 감지 RMS 임계값 (발화 종료 후 이 값 이하 지속 시 녹음 종료).
  static const double _silenceRmsThreshold = 0.012;

  /// 무음이 이 시간(ms) 이상 지속되면 녹음 자동 종료.
  static const int _silenceDurationMs = 1500;

  /// 발화 감지 대기 fallback 최대 시간 (초).
  static const int _maxListeningSec = 15;

  /// 최소 유효 오디오 샘플 수 (16 kHz × 1.5초)
  static const int _minSentenceSamples = 24000;

  // ── 서비스 ───────────────────────────────────────────────────────────────
  final GlobalKey<ArmiAvatarWebViewState> _avatarKey =
      GlobalKey<ArmiAvatarWebViewState>();
  final AudioCaptureService _audioCaptureService = AudioCaptureService();
  final NativeSpeakerVerificationClient _nativeSpeakerVerClient =
      NativeSpeakerVerificationClient();

  // ── 상태 ─────────────────────────────────────────────────────────────────
  _EnrollmentStep _step = _EnrollmentStep.initializing;
  int _currentSample = 0; // 0, 1, 2 — 현재 문장 인덱스
  int _currentRound = 0;  // 현재 진행 중인 라운드
  /// 이번 세션에서 수행할 총 라운드 수.
  /// 초기 등록: 3라운드, 추가 학습: 1라운드 (가볍게 반복 가능)
  int _totalRounds = 1; // 15개 다양한 문장 × 1라운드
  final List<Float32List> _collectedSamples = [];
  bool _verificationPassed = false;
  /// _initialize()가 기존 임베딩 프로필을 발견하여 success로 바로 진입한 경우 true.
  bool _isExistingProfile = false;
  /// SharedPreferences에 저장된 누적 학습 완료 횟수.
  int _completedSessions = 0;
  static const String _sessionsKey = 'voice_enrollment_completed_sessions';
  String? _errorMessage;
  double _recordingDuration = 0.0;
  Timer? _durationTimer;

  /// true = 녹음 실패(오디오 짧음/발화 없음) → 현재 문장 재시도 가능
  /// false = 초기화/권한 오류 → 처음부터 재시작 필요
  bool _isRecordingFailure = false;

  String? _patientId;

  // ── VAD 상태 ──────────────────────────────────────────────────────────────
  StreamSubscription<Float32List>? _vadSubscription;

  /// 발화 감지 후 무음이 일정 시간 지속되면 녹음 종료하는 타이머.
  /// 음성이 다시 들리면 취소·재시작된다.
  Timer? _silenceTimer;

  /// listening → 녹음 시작 전 짧은 준비 딜레이 타이머.
  Timer? _prepareTimer;

  /// listening / recording fallback 최대 시간 타이머.
  Timer? _fallbackTimer;

  // ── 애니메이션 ────────────────────────────────────────────────────────────
  late final AnimationController _pulseCtrl;
  late final Animation<double> _pulseAnim;
  late final AnimationController _wave1;
  late final AnimationController _wave2;
  late final AnimationController _wave3;

  @override
  void initState() {
    super.initState();
    debugPrint('[SpeakerEnroll] screen opened');

    _pulseCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 800),
    )..repeat(reverse: true);
    _pulseAnim = Tween<double>(begin: 1.0, end: 1.10).animate(
      CurvedAnimation(parent: _pulseCtrl, curve: Curves.easeInOut),
    );
    _wave1 = AnimationController(
        vsync: this, duration: const Duration(milliseconds: 1300));
    _wave2 = AnimationController(
        vsync: this, duration: const Duration(milliseconds: 1300));
    _wave3 = AnimationController(
        vsync: this, duration: const Duration(milliseconds: 1300));

    unawaited(_initialize());
  }

  @override
  void dispose() {
    _cancelVad();
    _durationTimer?.cancel();
    _pulseCtrl.dispose();
    _wave1.dispose();
    _wave2.dispose();
    _wave3.dispose();
    _audioCaptureService.dispose();
    super.dispose();
  }

  // ── 초기화 ────────────────────────────────────────────────────────────────

  Future<void> _initialize() async {
    setState(() => _step = _EnrollmentStep.initializing);

    final micStatus = await Permission.microphone.request();
    if (!micStatus.isGranted) {
      _setError('마이크 권한이 필요합니다.');
      return;
    }

    if (!mounted) return;

    _patientId = ArmiTabletSessionStore.patientId?.toString() ??
        ArmiTabletSessionStore.tabletId ??
        'patient_default';

    debugPrint('[SpeakerEnroll] patientId=$_patientId');

    final prefs = await SharedPreferences.getInstance();
    _completedSessions = prefs.getInt('${_sessionsKey}_$_patientId') ?? 0;
    debugPrint('[SpeakerEnroll] completedSessions=$_completedSessions');

    final initialized = await _nativeSpeakerVerClient.initialize(_patientId!);
    debugPrint('[SpeakerEnroll] native initialize=$initialized');

    final hasEmbedding =
        await _nativeSpeakerVerClient.hasEmbeddingVoiceProfile(_patientId!);
    debugPrint('[SpeakerEnroll] native hasEmbeddingProfile=$hasEmbedding');

    if (!mounted) return;

    if (hasEmbedding) {
      debugPrint('[SpeakerEnroll] native 임베딩 프로파일 발견 → success로 바로 이동');
      _verificationPassed = true;
      _isExistingProfile = true;
      setState(() => _step = _EnrollmentStep.success);
      await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confirm);
      return;
    }

    debugPrint('[SpeakerEnroll] 등록 프로필 없음 → 1/3 준비 시작');

    _goToPreRecording();
  }

  // ── VAD 기반 자동 녹음 플로우 ──────────────────────────────────────────────

  /// 현재 [_currentSample] 문장 준비 상태로 진입.
  /// 재시도 시 _currentSample을 변경하지 않고 그대로 호출한다.
  void _goToPreRecording() {
    if (!mounted) return;
    _cancelVad();
    setState(() {
      _step = _EnrollmentStep.preRecording;
      _errorMessage = null;
      _recordingDuration = 0.0;
      _isRecordingFailure = false;
    });
    _avatarKey.currentState?.setAvatarState(ArmiAvatarState.idle);

    // 1.2초 후 자동으로 마이크 활성
    _prepareTimer = Timer(const Duration(milliseconds: 1200), () {
      if (mounted && _step == _EnrollmentStep.preRecording) {
        unawaited(_startListening());
      }
    });
  }

  /// 마이크를 활성화하고 VAD로 발화 시작을 대기한다.
  Future<void> _startListening() async {
    if (!mounted) return;
    _prepareTimer?.cancel();
    _prepareTimer = null;

    setState(() => _step = _EnrollmentStep.listening);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.idle);

    final started = await _audioCaptureService.startRecording();
    if (!started) {
      _setError('마이크를 시작할 수 없습니다.');
      return;
    }

    // PCM 스트림 VAD 구독
    _vadSubscription =
        _audioCaptureService.chunkStream?.listen(_onVadChunk);

    // Fallback: 최대 _maxListeningSec 초 후 강제 처리
    _fallbackTimer =
        Timer(Duration(seconds: _maxListeningSec), _onFallbackTimeout);

    debugPrint('[SpeakerEnroll] listening started (VAD active)');
  }

  /// 매 PCM 청크마다 RMS를 계산하여 발화 시작/무음 종료를 판단한다.
  void _onVadChunk(Float32List samples) {
    if (!mounted) return;
    final rms = _computeRms(samples);

    switch (_step) {
      case _EnrollmentStep.listening:
        if (rms >= _speechRmsThreshold) {
          // 발화 시작 감지 → recording 상태로 전환
          debugPrint(
              '[SpeakerEnroll] VAD speech start rms=${rms.toStringAsFixed(4)}');
          _beginRecordingFromVad();
        }
      case _EnrollmentStep.recording:
        if (rms >= _speechRmsThreshold) {
          // 발화 지속 — 무음 타이머 초기화
          _silenceTimer?.cancel();
          _silenceTimer = null;
        } else if (rms < _silenceRmsThreshold) {
          // 무음 감지 — 카운트다운 (null-aware: 이미 타이머 있으면 skip)
          _silenceTimer ??= Timer(
            const Duration(milliseconds: _silenceDurationMs),
            _onSilenceDetected,
          );
        }
      default:
        break;
    }
  }

  /// VAD가 발화 시작을 감지했을 때 recording 상태로 전환.
  void _beginRecordingFromVad() {
    if (!mounted || _step != _EnrollmentStep.listening) return;
    setState(() {
      _step = _EnrollmentStep.recording;
      _recordingDuration = _audioCaptureService.getRecordingDurationSec();
    });
    _startWaves();
    _avatarKey.currentState?.setAvatarState(ArmiAvatarState.listening);
    _durationTimer =
        Timer.periodic(const Duration(milliseconds: 200), (_) {
      if (!mounted || _step != _EnrollmentStep.recording) {
        _durationTimer?.cancel();
        return;
      }
      setState(() =>
          _recordingDuration =
              _audioCaptureService.getRecordingDurationSec());
    });
  }

  /// 발화 후 무음이 [_silenceDurationMs] 지속됨 → 녹음 자동 종료.
  void _onSilenceDetected() {
    _silenceTimer = null;
    if (!mounted || _step != _EnrollmentStep.recording) return;
    debugPrint('[SpeakerEnroll] VAD silence detected → stop recording');
    _vadSubscription?.cancel();
    _vadSubscription = null;
    unawaited(_stopRecording());
  }

  /// listening/recording fallback — 최대 시간 초과 시 처리.
  void _onFallbackTimeout() {
    if (!mounted) return;
    debugPrint('[SpeakerEnroll] fallback timeout step=$_step');
    _vadSubscription?.cancel();
    _vadSubscription = null;
    _silenceTimer?.cancel();
    _silenceTimer = null;
    _durationTimer?.cancel();
    _stopWaves();

    if (_step == _EnrollmentStep.listening) {
      // 발화 없음 — 마이크 정지 후 재시도 안내
      unawaited(_audioCaptureService.stopRecording());
      _setRecordingFailed('말씀하신 내용이 들리지 않았어요. 다시 시도해 주세요.');
    } else if (_step == _EnrollmentStep.recording) {
      unawaited(_stopRecording());
    }
  }

  // ── 문장 녹음 종료 ─────────────────────────────────────────────────────────

  Future<void> _stopRecording() async {
    if (_step != _EnrollmentStep.recording) return; // 중복 호출 방지
    _durationTimer?.cancel();
    _vadSubscription?.cancel();
    _vadSubscription = null;
    _silenceTimer?.cancel();
    _silenceTimer = null;
    _fallbackTimer?.cancel();
    _fallbackTimer = null;
    _stopWaves();

    setState(() => _step = _EnrollmentStep.processing);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.thinking);

    final samples = await _audioCaptureService.stopRecording();

    // 유효성 검사: 최소 1.5초(24000 samples) 미만이면 실패
    if (samples == null || samples.length < _minSentenceSamples) {
      _setRecordingFailed('음성이 너무 짧아요. 화면의 문장을 다시 한 번 읽어 주세요.');
      return;
    }

    _collectedSamples.add(samples);
    final totalCollected = _currentRound * _sentences.length + _currentSample + 1;
    debugPrint(
        '[SpeakerEnroll] 샘플 $totalCollected/${_totalRounds * _sentences.length} 수집 완료 '
        '(라운드 ${_currentRound + 1}/$_totalRounds, 문장 ${_currentSample + 1}/${_sentences.length}, '
        '오디오 ${samples.length} samples)');

    if (_currentSample < _sentences.length - 1) {
      // 현재 라운드 내 다음 문장
      _currentSample++;
      _goToPreRecording();
    } else if (_currentRound < _totalRounds - 1) {
      // 라운드 완료 → 다음 라운드 첫 문장
      _currentRound++;
      _currentSample = 0;
      _goToPreRecording();
    } else {
      // 5라운드 × 3문장 모두 완료 → 등록
      await _enroll();
    }
  }

  Future<void> _enroll() async {
    setState(() => _step = _EnrollmentStep.processing);
    final patientId = _patientId!;

    // Native 경로: 5라운드 × 3문장(총 15개) 샘플을 이어붙여 Kotlin에 전달 → ONNX 임베딩 추출 + 저장
    final combined = Float32List.fromList(
      _collectedSamples.expand((s) => s).toList(),
    );
    const sampleRate = 16000;
    final enrollResult = await _nativeSpeakerVerClient.enrollSamplesVoiceProfile(
      patientId: patientId,
      samples: combined,
      sampleRate: sampleRate,
    );
    debugPrint(
        '[SpeakerEnroll] native enroll success=${enrollResult.success} '
        'sampleCount=${enrollResult.sampleCount} '
        'rms=${enrollResult.rms.toStringAsFixed(4)}');

    if (!mounted) return;

    if (!enrollResult.success) {
      _setError('등록에 실패했습니다. 다시 시도해 주세요.');
      return;
    }

    // 등록 성공 → 누적 학습 횟수 증가
    final prefs = await SharedPreferences.getInstance();
    _completedSessions++;
    await prefs.setInt('${_sessionsKey}_$_patientId', _completedSessions);
    debugPrint('[SpeakerEnroll] completedSessions 저장: $_completedSessions');

    // 등록 성공 → 검증 테스트 단계
    setState(() => _step = _EnrollmentStep.verifyReady);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.idle);
  }

  // ── 검증 테스트 (수동 tap 기반, VAD 없음) ──────────────────────────────────

  Future<void> _startVerificationRecording() async {
    setState(() {
      _step = _EnrollmentStep.verifyRecording;
      _recordingDuration = 0.0;
    });
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.listening);
    _startWaves();

    final started = await _audioCaptureService.startRecording();
    if (!started) {
      _setError('마이크를 시작할 수 없습니다.');
      return;
    }

    _durationTimer =
        Timer.periodic(const Duration(milliseconds: 200), (_) {
      if (!mounted || _step != _EnrollmentStep.verifyRecording) {
        _durationTimer?.cancel();
        return;
      }
      setState(() =>
          _recordingDuration =
              _audioCaptureService.getRecordingDurationSec());
    });
  }

  Future<void> _stopVerificationRecording() async {
    _durationTimer?.cancel();
    _stopWaves();

    if (_recordingDuration < 1.0) {
      await _audioCaptureService.stopRecording();
      setState(() => _step = _EnrollmentStep.verifyReady);
      _showSnackBar('조금 더 길게 말씀해 주세요.');
      return;
    }

    setState(() => _step = _EnrollmentStep.verifyProcessing);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.thinking);

    final samples = await _audioCaptureService.stopRecording();
    if (samples == null || samples.isEmpty) {
      // 검증 실패해도 등록 자체는 유효 — success로 이동
      _verificationPassed = false;
      setState(() => _step = _EnrollmentStep.success);
      await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confirm);
      return;
    }

    const sampleRate = 16000;
    final verifyResult = await _nativeSpeakerVerClient.verifySamplesVoiceProfile(
      patientId: _patientId!,
      samples: samples,
      sampleRate: sampleRate,
    );
    final passed = verifyResult.accepted;
    debugPrint(
        '[SpeakerEnroll] ${passed ? "PASS" : "FAIL"} '
        'score=${verifyResult.score.toStringAsFixed(4)} '
        'threshold=${verifyResult.threshold.toStringAsFixed(2)} '
        'accepted=$passed '
        'reason=${verifyResult.reason}');
    _verificationPassed = passed;

    if (!mounted) return;
    setState(() => _step = _EnrollmentStep.success);
    await _avatarKey.currentState?.setAvatarState(
      passed ? ArmiAvatarState.confirm : ArmiAvatarState.idle,
    );
  }

  // ── 다음 단계 이동 ────────────────────────────────────────────────────────

  /// 홈에서 진입하여 추가 학습 완료 시: API 호출 후 pop.
  /// pushReplacement(LoadingScreen → ResultScreen) → new Home 경로를 타지 않아
  /// AudioCaptureService가 mic을 점유한 채로 새 홈이 wakeword를 잡으려는 충돌을 방지한다.
  Future<void> _finishFromHome() async {
    setState(() => _step = _EnrollmentStep.processing);

    final tabletId = ArmiTabletSessionStore.tabletId;
    final token = ArmiTabletSessionStore.accessToken;

    if (tabletId == null || tabletId.isEmpty || token == null || token.isEmpty) {
      if (mounted) Navigator.of(context).pop();
      return;
    }

    try {
      await SpringArmiApiRepository().completeVoiceRegistration(
        tabletId: tabletId,
        request: const VoiceRegistrationCompleteReqDto(voiceRegistered: true),
      );
    } on ArmiApiException catch (e) {
      final upperCode = (e.code ?? '').toUpperCase();
      final upperMessage = e.message.toUpperCase();
      final isAlreadyRegistered = e.statusCode == 409 &&
          (upperCode.contains('ALREADY_REGISTERED') ||
              upperMessage.contains('ALREADY_REGISTERED') ||
              upperMessage.contains('ALREADY REGISTERED'));
      if (!isAlreadyRegistered) {
        debugPrint('[SpeakerEnroll] 서버 등록 오류(무시): ${e.message}');
      }
    } catch (e) {
      debugPrint('[SpeakerEnroll] 서버 등록 오류(무시): $e');
    }

    if (!mounted) return;
    Navigator.of(context).pop();
  }

  Future<void> _proceedToNext() async {
    setState(() => _step = _EnrollmentStep.processing);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.thinking);

    final tabletId = ArmiTabletSessionStore.tabletId;
    final token = ArmiTabletSessionStore.accessToken;

    if (tabletId == null ||
        tabletId.isEmpty ||
        token == null ||
        token.isEmpty) {
      debugPrint('[SpeakerEnroll] MISSING TABLET SESSION');
      _showSnackBar('태블릿 인증 정보가 없습니다.');
      _setError('태블릿 인증 정보가 없습니다.');
      return;
    }

    try {
      await SpringArmiApiRepository().completeVoiceRegistration(
        tabletId: tabletId,
        request: const VoiceRegistrationCompleteReqDto(voiceRegistered: true),
      );
    } on ArmiApiException catch (e) {
      final upperCode = (e.code ?? '').toUpperCase();
      final upperMessage = e.message.toUpperCase();
      final isAlreadyRegistered = e.statusCode == 409 &&
          (upperCode.contains('ALREADY_REGISTERED') ||
              upperMessage.contains('ALREADY_REGISTERED') ||
              upperMessage.contains('ALREADY REGISTERED'));

      if (!isAlreadyRegistered) {
        _showSnackBar('서버 등록 실패: ${e.message}');
        _setError('서버 등록 실패');
        return;
      }
    } catch (e) {
      debugPrint('[SpeakerEnroll] 서버 등록 오류: $e');
      // 서버 오류는 무시하고 로컬 등록 유지
    }

    if (!mounted) return;

    Navigator.of(context).pushReplacement(
      TossPageRoute(
        page: ArmiLoadingScreen(
          message: '음성 정보를 확인하고 있어요',
          subMessage: '발화자 등록이 완료되었습니다.',
          nextPageBuilder: (_) => ArmiResultScreen(
            success: true,
            name: widget.name ?? '환자',
          ),
        ),
      ),
    );
  }

  // ── 재시작 ────────────────────────────────────────────────────────────────

  /// 처음부터 전체 다시 시작 (currentSample / currentRound 모두 리셋)
  void _resetAll() {
    _cancelVad();
    _durationTimer?.cancel();
    _stopWaves();
    _collectedSamples.clear();
    setState(() {
      _currentSample = 0;
      _currentRound = 0;
      _errorMessage = null;
      _recordingDuration = 0.0;
      _verificationPassed = false;
      _isExistingProfile = false;
      _isRecordingFailure = false;
    });
    _goToPreRecording();
  }

  /// 추가 학습 시작: 1라운드만 수행 후 임베딩을 누적한다.
  void _startAddEnrollment() {
    _totalRounds = 1;
    _resetAll();
  }

  /// 저장된 음성 프로필을 삭제하고 처음부터 다시 등록합니다.
  Future<void> _clearAndReset() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('음성 등록 초기화'),
        content: const Text('등록된 환자 음성을 초기화할까요?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('취소'),
          ),
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            style: TextButton.styleFrom(foregroundColor: Colors.red),
            child: const Text('초기화'),
          ),
        ],
      ),
    );

    if (confirmed != true || !mounted) return;

    if (_patientId != null) {
      await _nativeSpeakerVerClient.clearVoiceProfile(_patientId!);
      debugPrint('[SpeakerEnroll] 음성 프로필 초기화 완료: $_patientId');
    }

    // 누적 학습 횟수도 초기화
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('${_sessionsKey}_$_patientId');
    setState(() {
      _completedSessions = 0;
      _totalRounds = 1;
    });

    _showSnackBar('음성 등록이 초기화되었습니다.');
    _resetAll();
  }

  // ── 마이크 버튼 탭 ────────────────────────────────────────────────────────

void _onMicTap() {
  switch (_step) {
    case _EnrollmentStep.preRecording:
      _prepareTimer?.cancel();
      _prepareTimer = null;
      unawaited(_startListening());

    case _EnrollmentStep.listening:
      _vadSubscription?.cancel();
      _vadSubscription = null;
      _beginRecordingFromVad();

    case _EnrollmentStep.recording:
      _silenceTimer?.cancel();
      _silenceTimer = null;
      _vadSubscription?.cancel();
      _vadSubscription = null;
      unawaited(_stopRecording());

    case _EnrollmentStep.failed:
      if (_isRecordingFailure) {
        _goToPreRecording();
      }

    case _EnrollmentStep.verifyReady:
      unawaited(_startVerificationRecording());

    case _EnrollmentStep.verifyRecording:
      unawaited(_stopVerificationRecording());

    case _EnrollmentStep.success:
      if (widget.fromHome) {
        if (_isExistingProfile) {
          // 기존 프로필 확인만 → 그냥 pop
          Navigator.of(context).pop();
        } else {
          // 추가 학습 완료 → API 호출 후 pop (새 홈 생성 없이)
          unawaited(_finishFromHome());
        }
      } else {
        unawaited(_proceedToNext());
      }

    default:
      break;
  }
}

  // ── 헬퍼 ─────────────────────────────────────────────────────────────────

  /// 모든 VAD 관련 타이머 / 구독을 취소한다.
  void _skipToHome() {
    _cancelVad();
    unawaited(_audioCaptureService.stopRecording());
    if (!mounted) return;
    if (widget.fromHome) {
      // 홈에서 진입한 경우 → 그냥 pop (홈의 _navigateToVoiceTraining이 wakeword 재시작 처리)
      Navigator.of(context).pop();
    } else {
      Navigator.of(context).pushAndRemoveUntil(
        TossPageRoute(page: const PatientTesseractHomeScreen()),
        (_) => false,
      );
    }
  }

  void _cancelVad() {
    _prepareTimer?.cancel();
    _prepareTimer = null;
    _vadSubscription?.cancel();
    _vadSubscription = null;
    _silenceTimer?.cancel();
    _silenceTimer = null;
    _fallbackTimer?.cancel();
    _fallbackTimer = null;
  }

  /// PCM Float32 청크의 RMS(Root Mean Square)를 계산한다.
  static double _computeRms(Float32List samples) {
    if (samples.isEmpty) return 0.0;
    double sum = 0;
    for (final s in samples) {
      sum += s * s;
    }
    return sqrt(sum / samples.length);
  }

  /// 심각한 오류 — 처음부터 재시작 필요
  void _setError(String message) {
    if (!mounted) return;
    setState(() {
      _step = _EnrollmentStep.failed;
      _errorMessage = message;
      _isRecordingFailure = false;
    });
    _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused);
  }

  /// 녹음 실패 (오디오 짧음/발화 없음) — 현재 문장 재시도 가능
  void _setRecordingFailed(String message) {
    if (!mounted) return;
    setState(() {
      _step = _EnrollmentStep.failed;
      _errorMessage = message;
      _isRecordingFailure = true;
    });
    _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused);
  }

  void _showSnackBar(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message), duration: const Duration(seconds: 2)),
    );
  }

  void _startWaves() {
    _wave1.repeat();
    Future.delayed(
        const Duration(milliseconds: 340), () {
      if (mounted) _wave2.repeat();
    });
    Future.delayed(
        const Duration(milliseconds: 680), () {
      if (mounted) _wave3.repeat();
    });
  }

  void _stopWaves() {
    _wave1.stop();
    _wave2.stop();
    _wave3.stop();
  }

  // ── UI 헬퍼 ───────────────────────────────────────────────────────────────

  bool get _isRecording =>
      _step == _EnrollmentStep.recording ||
      _step == _EnrollmentStep.verifyRecording;

  /// 등록 문장 카드를 표시해야 하는 상태
  bool get _showSentenceCard =>
      _step == _EnrollmentStep.preRecording ||
      _step == _EnrollmentStep.listening ||
      _step == _EnrollmentStep.recording ||
      _step == _EnrollmentStep.processing ||
      (_step == _EnrollmentStep.failed && _isRecordingFailure);

  /// 헤더 진행 점을 표시해야 하는 상태
  bool get _showProgressDots =>
      _step == _EnrollmentStep.preRecording ||
      _step == _EnrollmentStep.listening ||
      _step == _EnrollmentStep.recording ||
      _step == _EnrollmentStep.processing ||
      (_step == _EnrollmentStep.failed && _isRecordingFailure);

  String get _statusTitle {
    switch (_step) {
      case _EnrollmentStep.initializing:
        return '음성 모델을 준비하고 있어요';
      case _EnrollmentStep.preRecording:
        return '화면의 문장을 읽어 주세요  (${_currentSample + 1}/${_sentences.length})';
      case _EnrollmentStep.listening:
        return '듣고 있어요  (${_currentSample + 1}/${_sentences.length})';
      case _EnrollmentStep.recording:
        return '녹음 중이에요  (${_currentSample + 1}/${_sentences.length})';
      case _EnrollmentStep.processing:
        return '음성을 분석하고 있어요';
      case _EnrollmentStep.verifyReady:
        return '등록 확인을 위해\n한 번 더 말씀해 주세요';
      case _EnrollmentStep.verifyRecording:
        return '자유롭게 말씀해 주세요';
      case _EnrollmentStep.verifyProcessing:
        return '등록 결과를 확인하고 있어요';
      case _EnrollmentStep.success:
        if (_verificationPassed && _isExistingProfile) return '음성이 이미 등록되어 있어요 ✅';
        return _verificationPassed ? '음성 등록이 완료되었어요! ✅' : '음성 등록 완료';
      case _EnrollmentStep.failed:
        return '다시 시도해 주세요';
    }
  }

  String get _statusSubtitle {
    switch (_step) {
      case _EnrollmentStep.initializing:
        return '잠시만 기다려주세요...';
      case _EnrollmentStep.preRecording:
        return '말씀해 주세요';
      case _EnrollmentStep.listening:
        return '말씀하시면 자동으로 시작됩니다';
      case _EnrollmentStep.recording:
        return '녹음 중이에요.';
      case _EnrollmentStep.processing:
        return '잠시만 기다려주세요...';
      case _EnrollmentStep.verifyReady:
        return '마이크 버튼을 누르고 자유롭게 말씀해 주세요';
      case _EnrollmentStep.verifyRecording:
        return '${_recordingDuration.toStringAsFixed(1)}초 녹음 중...';
      case _EnrollmentStep.verifyProcessing:
        return '잠시만 기다려주세요...';
      case _EnrollmentStep.success:
        if (_verificationPassed && _isExistingProfile) {
          return '지금까지 $_completedSessions번 학습했어요\n음성을 추가 학습하거나 초기화할 수 있어요';
        }
        return _verificationPassed
            ? '지금까지 $_completedSessions번 학습했어요\n확인 버튼을 눌러 시작하세요'
            : '음성 인식이 정확하지 않을 수 있어요\n그냥 진행하거나 다시 등록할 수 있어요';
      case _EnrollmentStep.failed:
        return _errorMessage ?? '처음부터 다시 시도해 주세요';
    }
  }

 IconData get _micIcon {
  if (_step == _EnrollmentStep.success) return Icons.check;
  if (_isRecording) return Icons.stop;
  return Icons.mic_rounded;
}

Color get _micColor {
  if (_step == _EnrollmentStep.success) return Colors.green;
  if (_step == _EnrollmentStep.failed && _isRecordingFailure) {
    return Colors.redAccent;
  }
  if (_isRecording) return Colors.red;
  return ArmiColors.primary;
}

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (ctx, c) {
            final w = c.maxWidth;
            final h = c.maxHeight;

            final avatarSize =
                min(w * 0.62, h * 0.88).clamp(220.0, 820.0);
            final avatarCY = h * 0.30;
            final hPad = w * 0.07;
            final headerTop = h * 0.024;
            final headerButtonSize = h * 0.058;
            final titleSize =
                min(h * 0.045, w * 0.032).clamp(22.0, 48.0);
            final bodySize =
                min(h * 0.028, w * 0.020).clamp(14.0, 30.0);
            final micAreaSize = h * 0.17;
            final micButtonSize = h * 0.125;
            final statusTop = h * 0.54;
            // 등록 문장 글씨 크기 — 침대에서도 잘 보이도록 크게
            final sentenceFontSize =
                (h * 0.040).clamp(30.0, 46.0);

            return Stack(
              clipBehavior: Clip.hardEdge,
              children: [
                // ── 배경 ──────────────────────────────────────────────────
                Positioned.fill(
                  child: Image.asset(
                    'assets/images/armi_onboarding_bg_blue.png',
                    fit: BoxFit.cover,
                    alignment: Alignment.center,
                  ),
                ),
                Positioned.fill(
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [
                          Colors.white.withValues(alpha: 0.10),
                          Colors.white.withValues(alpha: 0.00),
                          Colors.white.withValues(alpha: 0.34),
                        ],
                        stops: const [0.0, 0.48, 1.0],
                      ),
                    ),
                  ),
                ),

                // ── 상단 헤더 ──────────────────────────────────────────────
                Positioned(
                  top: headerTop,
                  left: hPad,
                  right: hPad,
                  child: Row(
                    children: [
                      _CircleButton(
                        onTap: () => Navigator.of(context).pop(),
                        size: headerButtonSize,
                        icon: Icons.arrow_back_ios_new_rounded,
                      ),
                      SizedBox(width: w * 0.024),
                      Text(
                        '음성 등록',
                        style: TextStyle(
                          fontSize: h * 0.032,
                          fontWeight: FontWeight.w700,
                          color: ArmiColors.textPrimary,
                        ),
                      ),
                      if (_showProgressDots) ...[
                        const Spacer(),
                        // 2라운드 이상일 때만 라운드 카운터 표시
                        if (_totalRounds > 1) ...[
                          Text(
                            '${_currentRound + 1} / $_totalRounds',
                            style: TextStyle(
                              fontSize: h * 0.020,
                              fontWeight: FontWeight.w700,
                              color: ArmiColors.textSecondary,
                            ),
                          ),
                          SizedBox(width: w * 0.016),
                        ],
                        _ProgressDots(
                          total: _sentences.length,
                          current: _currentSample,
                          completed: _currentSample,
                        ),
                      ],
                    ],
                  ),
                ),

                // ── 아바타 ────────────────────────────────────────────────
                Positioned(
                  left: (w - avatarSize) / 2,
                  top: avatarCY - avatarSize / 2,
                  width: avatarSize,
                  height: avatarSize,
                  child: ArmiAvatarWebView(
                    key: _avatarKey,
                    initialState: ArmiAvatarState.idle,
                  ),
                ),

                // ── 상태 텍스트 영역 ──────────────────────────────────────
                // bottom 제한: 마이크 패널(h*0.73) 위로만 표시
                Positioned(
                  left: hPad,
                  right: hPad,
                  top: statusTop,
                  bottom: h * 0.27,
                  child: SingleChildScrollView(
                    physics: const NeverScrollableScrollPhysics(),
                    child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      // 제목: 등록 문장 읽기 단계에서는 숨김
                      if (_step != _EnrollmentStep.preRecording &&
                          _step != _EnrollmentStep.listening &&
                          _step != _EnrollmentStep.recording &&
                          !(_step == _EnrollmentStep.failed &&
                              _isRecordingFailure)) ...[
                        Text(
                          _statusTitle,
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: titleSize,
                            fontWeight: FontWeight.w800,
                            color: _isRecording
                                ? ArmiColors.primaryDeep
                                : ArmiColors.textPrimary,
                            height: 1.14,
                            letterSpacing: -0.8,
                          ),
                        ),
                        SizedBox(height: h * 0.010),
                      ],

                      // ── 등록 문장 카드 (우측에 n/3 카운터 포함) ──────────
                      if (_showSentenceCard)
                        Container(
                          width: double.infinity,
                          margin: EdgeInsets.symmetric(
                              vertical: h * 0.008),
                          padding: EdgeInsets.symmetric(
                            horizontal: w * 0.05,
                            vertical: h * 0.022,
                          ),
                          decoration: BoxDecoration(
                            color: _isRecording
                                ? ArmiColors.primary
                                    .withValues(alpha: 0.12)
                                : ArmiColors.primaryTint
                                    .withValues(alpha: 0.72),
                            borderRadius: BorderRadius.circular(22),
                            border: Border.all(
                              color: _isRecording
                                  ? ArmiColors.primary
                                      .withValues(alpha: 0.55)
                                  : ArmiColors.primary
                                      .withValues(alpha: 0.28),
                              width: _isRecording ? 2.0 : 1.2,
                            ),
                            boxShadow: [
                              BoxShadow(
                                color: ArmiColors.primary
                                    .withValues(alpha: 0.10),
                                blurRadius: 14,
                                offset: const Offset(0, 4),
                              ),
                            ],
                          ),
                          child: Stack(
                            children: [
                              Center(
                                child: Text(
                                  _sentences[_currentSample],
                                  textAlign: TextAlign.center,
                                  style: TextStyle(
                                    fontSize: sentenceFontSize,
                                    fontWeight: FontWeight.w800,
                                    color: ArmiColors.primaryDeep,
                                    height: 1.50,
                                    letterSpacing: -0.4,
                                  ),
                                ),
                              ),
                              Positioned(
                                right: 0,
                                top: 0,
                                child: Text(
                                  '${_currentSample + 1} / ${_sentences.length}',
                                  style: TextStyle(
                                    fontSize: titleSize * 0.60,
                                    fontWeight: FontWeight.w800,
                                    color: ArmiColors.textPrimary,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),

                      SizedBox(height: h * 0.010),

                      // ── 상태별 보조 표시 ──────────────────────────────────
                      if (_step == _EnrollmentStep.failed &&
                          _isRecordingFailure) ...[
                        // 녹음 실패 — 에러 메시지
                        Text(
                          _errorMessage ?? '다시 녹음해 주세요.',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: bodySize,
                            fontWeight: FontWeight.w500,
                            color: Colors.red.shade700,
                            height: 1.35,
                          ),
                        ),
                      ] else if (!_showSentenceCard) ...[
                        // 등록 문장 카드가 없는 상태(검증/성공/초기화 오류)
                        Text(
                          _statusSubtitle,
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: bodySize,
                            fontWeight: FontWeight.w500,
                            color: _isRecording
                                ? ArmiColors.primary
                                : ArmiColors.textSecondary,
                            height: 1.32,
                            letterSpacing: -0.2,
                          ),
                        ),
                      ],
                    ],
                  ),
                  ),
                ),

                // ── 하단 컨트롤 ────────────────────────────────────────────
                Positioned(
                  left: 0,
                  right: 0,
                  bottom: 0,
                  child: Container(
                    padding: EdgeInsets.fromLTRB(
                        hPad, h * 0.012, hPad, h * 0.004),
                    decoration: BoxDecoration(
                      gradient: LinearGradient(
                        begin: Alignment.topCenter,
                        end: Alignment.bottomCenter,
                        colors: [
                          Colors.white.withValues(alpha: 0.00),
                          Colors.white.withValues(alpha: 0.76),
                          Colors.white.withValues(alpha: 0.94),
                        ],
                        stops: const [0.0, 0.38, 1.0],
                      ),
                    ),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        // 마이크 버튼 영역
                        SizedBox(
                          width: micAreaSize,
                          height: micAreaSize,
                          child: Stack(
                            alignment: Alignment.center,
                            clipBehavior: Clip.none,
                            children: [
                              if (_isRecording) ...[
                                _WaveRing(
                                    ctrl: _wave1,
                                    maxSize: h * 0.16,
                                    color: ArmiColors.primaryLight),
                                _WaveRing(
                                    ctrl: _wave2,
                                    maxSize: h * 0.13,
                                    color: ArmiColors.primaryLight),
                                _WaveRing(
                                    ctrl: _wave3,
                                    maxSize: h * 0.10,
                                    color: ArmiColors.primaryLight),
                              ],
                              ScaleTransition(
                                scale: _isRecording
                                    ? _pulseAnim
                                    : kAlwaysCompleteAnimation,
                                child: GestureDetector(
                                  onTap: _onMicTap,
                                  child: Container(
                                    width: micButtonSize,
                                    height: micButtonSize,
                                    decoration: BoxDecoration(
                                      shape: BoxShape.circle,
                                      color: _micColor,
                                      boxShadow: [
                                        BoxShadow(
                                          color: _micColor
                                              .withValues(alpha: 0.3),
                                          blurRadius: 16,
                                          spreadRadius: 4,
                                        ),
                                      ],
                                    ),
                                    child: Icon(
                                      _micIcon,
                                      color: Colors.white,
                                      size: micButtonSize * 0.4,
                                    ),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                        SizedBox(height: h * 0.010),

                        // ── 하단 보조 버튼 ──────────────────────────────────

                        // failed: 녹음 실패 (재시도 가능) — 마이크 탭으로 재시도
                        if (_step == _EnrollmentStep.failed &&
                            _isRecordingFailure) ...[
                          TextButton(
                            onPressed: _skipToHome,
                            child: Text(
                              '건너뛰기',
                              style: TextStyle(
                                  color: ArmiColors.textSecondary,
                                  fontSize: bodySize * 0.85),
                            ),
                          ),

                        // failed: 초기화/권한 오류 (전체 재시작 필요)
                        ] else if (_step == _EnrollmentStep.failed &&
                            !_isRecordingFailure) ...[
                          TextButton(
                            onPressed: _resetAll,
                            child: const Text('처음부터 다시 시도'),
                          ),
                          TextButton(
                            onPressed: _skipToHome,
                            child: Text(
                              '건너뛰기',
                              style: TextStyle(
                                  color: ArmiColors.textSecondary),
                            ),
                          ),

                        // success + 검증 통과
                        ] else if (_step == _EnrollmentStep.success &&
                            _verificationPassed) ...[
                          if (_isExistingProfile) ...[
                            // 홈에서 진입한 경우: 추가 학습 버튼
                            ElevatedButton.icon(
                              onPressed: _startAddEnrollment,
                              icon: const Icon(Icons.add_rounded, size: 20),
                              label: const Text('음성 추가 학습'),
                              style: ElevatedButton.styleFrom(
                                backgroundColor: ArmiColors.primary,
                                foregroundColor: Colors.white,
                                padding: EdgeInsets.symmetric(
                                  horizontal: bodySize * 1.5,
                                  vertical: bodySize * 0.6,
                                ),
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(24),
                                ),
                              ),
                            ),
                            SizedBox(height: bodySize * 0.2),
                          ],
                          TextButton(
                            onPressed: () =>
                                unawaited(_clearAndReset()),
                            child: Text(
                              '등록된 음성 초기화',
                              style: TextStyle(
                                color: ArmiColors.textSecondary,
                                fontSize: bodySize * 0.85,
                              ),
                            ),
                          ),

                        // success + 검증 미통과
                        ] else if (_step == _EnrollmentStep.success &&
                            !_verificationPassed) ...[
                          Row(
                            mainAxisAlignment:
                                MainAxisAlignment.center,
                            children: [
                              TextButton(
                                onPressed: () =>
                                    unawaited(_clearAndReset()),
                                child: const Text('다시 등록'),
                              ),
                              const SizedBox(width: 16),
                              ElevatedButton(
                                onPressed: () =>
                                    unawaited(_proceedToNext()),
                                style: ElevatedButton.styleFrom(
                                  backgroundColor: ArmiColors.primary,
                                  foregroundColor: Colors.white,
                                ),
                                child: const Text('그냥 진행하기'),
                              ),
                            ],
                          ),

                        // verifyReady: 건너뛰기
                        ] else if (_step ==
                            _EnrollmentStep.verifyReady) ...[
                          TextButton(
                            onPressed: _skipToHome,
                            child: Text(
                              '건너뛰기',
                              style: TextStyle(
                                color: ArmiColors.textSecondary,
                                fontSize: bodySize * 0.85,
                              ),
                            ),
                          ),

                        // preRecording / listening: 건너뛰기만 표시
                        ] else if (_step ==
                                _EnrollmentStep.preRecording ||
                            _step == _EnrollmentStep.listening) ...[
                          TextButton(
                            onPressed: _skipToHome,
                            child: Text(
                              '건너뛰기',
                              style: TextStyle(
                                color: ArmiColors.textSecondary,
                                fontSize: bodySize * 0.85,
                              ),
                            ),
                          ),
                        ],

                        SizedBox(height: h * 0.02),
                      ],
                    ),
                  ),
                ),

                // ── 로딩 오버레이 ──────────────────────────────────────────
                if (_step == _EnrollmentStep.initializing ||
                    _step == _EnrollmentStep.processing ||
                    _step == _EnrollmentStep.verifyProcessing)
                  Positioned.fill(
                    child: Container(
                      color: Colors.white.withValues(alpha: 0.5),
                      child: const Center(
                        child: CircularProgressIndicator(),
                      ),
                    ),
                  ),
              ],
            );
          },
        ),
      ),
    );
  }
}

// ── 진행 점 위젯 ──────────────────────────────────────────────────────────────

class _ProgressDots extends StatelessWidget {
  const _ProgressDots({
    required this.total,
    required this.current,
    required this.completed,
  });

  final int total;
  final int current;
  final int completed;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: List.generate(total, (i) {
        final isCompleted = i < completed;
        final isCurrent = i == current && !isCompleted;
        return Container(
          margin: const EdgeInsets.symmetric(horizontal: 3),
          width: 10,
          height: 10,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: isCompleted
                ? Colors.green
                : isCurrent
                    ? ArmiColors.primary
                    : Colors.grey.shade300,
          ),
        );
      }),
    );
  }
}

// ── 재사용 위젯 ───────────────────────────────────────────────────────────────

class _CircleButton extends StatelessWidget {
  const _CircleButton({
    required this.onTap,
    required this.size,
    required this.icon,
  });

  final VoidCallback onTap;
  final double size;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          color: Colors.white.withValues(alpha: 0.85),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.06),
              blurRadius: 8,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Icon(icon,
            size: size * 0.44, color: ArmiColors.textPrimary),
      ),
    );
  }
}

class _WaveRing extends StatelessWidget {
  const _WaveRing({
    required this.ctrl,
    required this.maxSize,
    required this.color,
  });

  final AnimationController ctrl;
  final double maxSize;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: ctrl,
      builder: (_, __) {
        final t = ctrl.value;
        final size = maxSize * (0.6 + 0.4 * t);
        return Container(
          width: size,
          height: size,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            border: Border.all(
              color: color.withValues(alpha: 1.0 - t),
              width: 2.0,
            ),
          ),
        );
      },
    );
  }
}
