import 'dart:async';
import 'dart:math' show min;
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import '../api/armi_tablet_session_store.dart';
import '../api/models/armi_api_models.dart';
import '../api/repositories/spring_armi_api_repository.dart';
import '../api/armi_api_exception.dart';
import '../voice/audio_capture_service.dart';
import '../voice/speaker_verification_service.dart';
import 'armi_loading_screen.dart';
import 'armi_result_screen.dart';
import 'toss_page_route.dart';

/// 발화자 등록 단계
enum _EnrollmentStep {
  /// 모델 초기화 중
  initializing,

  /// 문장 안내 중 — 마이크 버튼 대기
  preRecording,

  /// 문장 녹음 중
  recording,

  /// 임베딩 추출 / 등록 처리 중
  processing,

  /// 검증 테스트 대기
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

/// 발화자 음성 등록 화면 (3문장 등록 플로우).
///
/// 흐름:
/// 1. 모델 초기화 + 기존 프로필 확인
/// 2. 3개 문장 순서대로 녹음 (각 1초 이상)
/// 3. 3개 임베딩 평균 → 등록
/// 4. 검증 테스트 — 추가 발화 후 본인 확인
/// 5. 성공 시 서버에 voiceRegistered 전송 → 다음 화면
class ArmiSpeakerEnrollmentScreen extends StatefulWidget {
  const ArmiSpeakerEnrollmentScreen({super.key});

  @override
  State<ArmiSpeakerEnrollmentScreen> createState() =>
      _ArmiSpeakerEnrollmentScreenState();
}

class _ArmiSpeakerEnrollmentScreenState
    extends State<ArmiSpeakerEnrollmentScreen> with TickerProviderStateMixin {
  // ── 등록 문장 ────────────────────────────────────────────────────────────
  static const List<String> _sentences = [
    '아미야, 내 목소리를 등록할게요.',
    '아미야, 물이 필요하면 도와주세요.',
    '아미야, 간호사에게 알려주세요.',
  ];

  /// 문장당 최소 녹음 시간 (초)
  static const double _minSentenceSec = 1.0;

  // ── 서비스 ───────────────────────────────────────────────────────────────
  final GlobalKey<ArmiAvatarWebViewState> _avatarKey =
      GlobalKey<ArmiAvatarWebViewState>();
  final SpeakerVerificationService _verificationService =
      SpeakerVerificationService();
  final AudioCaptureService _audioCaptureService = AudioCaptureService();

  // ── 상태 ─────────────────────────────────────────────────────────────────
  _EnrollmentStep _step = _EnrollmentStep.initializing;
  int _currentSample = 0; // 0, 1, 2
  final List<Float32List> _collectedSamples = [];
  bool _verificationPassed = false;
  String? _errorMessage;
  double _recordingDuration = 0.0;
  Timer? _durationTimer;
  String? _patientId;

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
    _durationTimer?.cancel();
    _pulseCtrl.dispose();
    _wave1.dispose();
    _wave2.dispose();
    _wave3.dispose();
    _audioCaptureService.dispose();
    _verificationService.dispose();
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

    await _verificationService.initialize();

    if (_verificationService.state == SpeakerVerificationState.error) {
      _setError(
          _verificationService.errorMessage ?? '음성 인식 모델을 찾을 수 없습니다.');
      return;
    }

    if (!mounted) return;

    _patientId = ArmiTabletSessionStore.patientId?.toString() ??
        ArmiTabletSessionStore.tabletId ??
        'patient_default';

    debugPrint('[SpeakerEnroll] patientId=$_patientId');

    // 기존 등록 프로필 확인
    final hasProfile =
        await _verificationService.hasVoiceProfile(_patientId!);
    debugPrint('[SpeakerEnroll] hasVoiceProfile=$hasProfile');

    if (hasProfile) {
      final loaded = await _verificationService.loadProfile(_patientId!);
      debugPrint('[SpeakerEnroll] loadProfile result=$loaded  isEnrolled=${_verificationService.isEnrolled}');
    }

    if (!mounted) return;

    if (_verificationService.isEnrolled) {
      debugPrint('[SpeakerEnroll] 기존 등록 프로필 발견 → success로 바로 이동');
      _verificationPassed = true;
      setState(() => _step = _EnrollmentStep.success);
      await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confirm);
      return;
    }

    debugPrint('[SpeakerEnroll] 등록 프로필 없음 → 1/3 녹음 단계 시작');
    _goToPreRecording();
  }

  // ── 문장 녹음 ─────────────────────────────────────────────────────────────

  Future<void> _startRecording() async {
    setState(() {
      _step = _EnrollmentStep.recording;
      _recordingDuration = 0.0;
    });
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.listening);
    _startWaves();

    final started = await _audioCaptureService.startRecording();
    if (!started) {
      _setError('마이크를 시작할 수 없습니다.');
      return;
    }

    _durationTimer = Timer.periodic(const Duration(milliseconds: 200), (_) {
      if (!mounted || _step != _EnrollmentStep.recording) {
        _durationTimer?.cancel();
        return;
      }
      setState(
          () => _recordingDuration = _audioCaptureService.getRecordingDurationSec());
    });
  }

  Future<void> _stopRecording() async {
    _durationTimer?.cancel();
    _stopWaves();

    if (_recordingDuration < _minSentenceSec) {
      await _audioCaptureService.stopRecording();
      _goToPreRecording();
      _showSnackBar(
          '${_minSentenceSec.toStringAsFixed(0)}초 이상 말씀해 주세요.');
      return;
    }

    setState(() => _step = _EnrollmentStep.processing);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.thinking);

    final samples = await _audioCaptureService.stopRecording();
    if (samples == null || samples.isEmpty) {
      _setError('녹음 데이터가 없습니다. 다시 시도해주세요.');
      return;
    }

    _collectedSamples.add(samples);
    debugPrint(
        '[SpeakerEnroll] 샘플 ${_currentSample + 1}/3 수집 완료 (${samples.length} samples)');

    if (_currentSample < _sentences.length - 1) {
      _currentSample++;
      _goToPreRecording();
    } else {
      await _enroll();
    }
  }

  Future<void> _enroll() async {
    setState(() => _step = _EnrollmentStep.processing);
    final patientId = _patientId!;

    final success = await _verificationService.enrollFromMultipleSamples(
      audioSamplesList: _collectedSamples,
      patientId: patientId,
    );

    if (!mounted) return;

    if (!success) {
      _setError(_verificationService.errorMessage ?? '등록에 실패했습니다. 다시 시도해 주세요.');
      return;
    }

    // 등록 성공 → 검증 테스트 단계
    setState(() => _step = _EnrollmentStep.verifyReady);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.idle);
  }

  // ── 검증 테스트 ───────────────────────────────────────────────────────────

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

    _durationTimer = Timer.periodic(const Duration(milliseconds: 200), (_) {
      if (!mounted || _step != _EnrollmentStep.verifyRecording) {
        _durationTimer?.cancel();
        return;
      }
      setState(
          () => _recordingDuration = _audioCaptureService.getRecordingDurationSec());
    });
  }

  Future<void> _stopVerificationRecording() async {
    _durationTimer?.cancel();
    _stopWaves();

    if (_recordingDuration < _minSentenceSec) {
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

    final passed = _verificationService.verify(samples);
    _verificationPassed = passed;
    debugPrint('[SpeakerEnroll] 검증 결과: $passed');

    if (!mounted) return;
    setState(() => _step = _EnrollmentStep.success);
    await _avatarKey.currentState?.setAvatarState(
      passed ? ArmiAvatarState.confirm : ArmiAvatarState.idle,
    );
  }

  // ── 다음 단계 이동 ────────────────────────────────────────────────────────

  void _goToPreRecording() {
    if (!mounted) return;
    setState(() {
      _step = _EnrollmentStep.preRecording;
      _errorMessage = null;
      _recordingDuration = 0.0;
    });
    _avatarKey.currentState?.setAvatarState(ArmiAvatarState.idle);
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
          nextPageBuilder: (_) => const ArmiResultScreen(
            success: true,
            name: '환자',
          ),
        ),
      ),
    );
  }

  // ── 재시작 ────────────────────────────────────────────────────────────────

  void _resetAll() {
    _stopWaves();
    _durationTimer?.cancel();
    _collectedSamples.clear();
    setState(() {
      _currentSample = 0;
      _errorMessage = null;
      _recordingDuration = 0.0;
      _verificationPassed = false;
    });
    _goToPreRecording();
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
      await _verificationService.clearProfile(_patientId!);
      debugPrint('[SpeakerEnroll] 음성 프로필 초기화 완료: $_patientId');
    }

    _showSnackBar('음성 등록이 초기화되었습니다.');
    _resetAll();
  }

  // ── 마이크 버튼 탭 ────────────────────────────────────────────────────────

  void _onMicTap() {
    switch (_step) {
      case _EnrollmentStep.preRecording:
        unawaited(_startRecording());
      case _EnrollmentStep.recording:
        unawaited(_stopRecording());
      case _EnrollmentStep.verifyReady:
        unawaited(_startVerificationRecording());
      case _EnrollmentStep.verifyRecording:
        unawaited(_stopVerificationRecording());
      case _EnrollmentStep.success:
        unawaited(_proceedToNext());
      default:
        break;
    }
  }

  // ── 헬퍼 ─────────────────────────────────────────────────────────────────

  void _setError(String message) {
    if (!mounted) return;
    setState(() {
      _step = _EnrollmentStep.failed;
      _errorMessage = message;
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
    Future.delayed(const Duration(milliseconds: 340),
        () { if (mounted) _wave2.repeat(); });
    Future.delayed(const Duration(milliseconds: 680),
        () { if (mounted) _wave3.repeat(); });
  }

  void _stopWaves() {
    _wave1.stop();
    _wave2.stop();
    _wave3.stop();
  }

  // ── UI ────────────────────────────────────────────────────────────────────

  bool get _isRecording =>
      _step == _EnrollmentStep.recording ||
      _step == _EnrollmentStep.verifyRecording;

  String get _statusTitle {
    switch (_step) {
      case _EnrollmentStep.initializing:
        return '음성 모델을 준비하고 있어요';
      case _EnrollmentStep.preRecording:
        return '이렇게 말씀해 주세요 (${_currentSample + 1}/3)';
      case _EnrollmentStep.recording:
        return '말씀해 주세요 (${_currentSample + 1}/3)';
      case _EnrollmentStep.processing:
        return '음성을 분석하고 있어요';
      case _EnrollmentStep.verifyReady:
        return '등록 확인을 위해\n한 번 더 말씀해 주세요';
      case _EnrollmentStep.verifyRecording:
        return '자유롭게 말씀해 주세요';
      case _EnrollmentStep.verifyProcessing:
        return '등록 결과를 확인하고 있어요';
      case _EnrollmentStep.success:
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
        return _sentences[_currentSample];
      case _EnrollmentStep.recording:
        return '${_recordingDuration.toStringAsFixed(1)}초 녹음 중...';
      case _EnrollmentStep.processing:
        return '잠시만 기다려주세요...';
      case _EnrollmentStep.verifyReady:
        return '마이크 버튼을 누르고 자유롭게 말씀해 주세요';
      case _EnrollmentStep.verifyRecording:
        return '${_recordingDuration.toStringAsFixed(1)}초 녹음 중...';
      case _EnrollmentStep.verifyProcessing:
        return '잠시만 기다려주세요...';
      case _EnrollmentStep.success:
        return _verificationPassed
            ? '확인 버튼을 눌러 시작하세요'
            : '음성 인식이 정확하지 않을 수 있어요\n그냥 진행하거나 다시 등록할 수 있어요';
      case _EnrollmentStep.failed:
        return _errorMessage ?? '처음부터 다시 시도해 주세요';
    }
  }

  IconData get _micIcon {
    if (_step == _EnrollmentStep.success) return Icons.check;
    if (_isRecording) return Icons.stop;
    return Icons.mic;
  }

  Color get _micColor {
    if (_step == _EnrollmentStep.success) return Colors.green;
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

            final avatarSize = min(w * 0.62, h * 0.88).clamp(220.0, 820.0);
            final avatarCY = h * 0.30;
            final hPad = w * 0.07;
            final headerTop = h * 0.024;
            final headerButtonSize = h * 0.058;
            final titleSize = min(h * 0.045, w * 0.032).clamp(22.0, 48.0);
            final bodySize = min(h * 0.028, w * 0.020).clamp(14.0, 30.0);
            final micAreaSize = h * 0.17;
            final micButtonSize = h * 0.125;
            final statusTop = h * 0.56;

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
                      // 진행 점 (문장 등록 단계에서만 표시)
                      if (_step == _EnrollmentStep.preRecording ||
                          _step == _EnrollmentStep.recording ||
                          _step == _EnrollmentStep.processing) ...[
                        const Spacer(),
                        _ProgressDots(
                          total: 3,
                          current: _currentSample,
                          completed: _collectedSamples.length,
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

                // ── 상태 텍스트 ────────────────────────────────────────────
                Positioned(
                  left: hPad,
                  right: hPad,
                  top: statusTop,
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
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
                      // preRecording: 문장을 강조 박스로 표시
                      if (_step == _EnrollmentStep.preRecording)
                        Container(
                          margin:
                              EdgeInsets.symmetric(vertical: h * 0.008),
                          padding: EdgeInsets.symmetric(
                            horizontal: w * 0.04,
                            vertical: h * 0.016,
                          ),
                          decoration: BoxDecoration(
                            color: ArmiColors.primaryTint
                                .withValues(alpha: 0.70),
                            borderRadius: BorderRadius.circular(16),
                            border: Border.all(
                              color: ArmiColors.primary
                                  .withValues(alpha: 0.30),
                            ),
                          ),
                          child: Text(
                            _sentences[_currentSample],
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontSize: bodySize * 1.1,
                              fontWeight: FontWeight.w700,
                              color: ArmiColors.primaryDeep,
                              height: 1.5,
                            ),
                          ),
                        )
                      else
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
                      // 녹음 진행 바
                      if (_isRecording) ...[
                        SizedBox(height: h * 0.012),
                        SizedBox(
                          width: w * 0.5,
                          child: LinearProgressIndicator(
                            value: (_recordingDuration / 3.0)
                                .clamp(0.0, 1.0),
                            minHeight: 6,
                            borderRadius: BorderRadius.circular(3),
                            color: ArmiColors.primary,
                            backgroundColor: Colors.grey.shade200,
                          ),
                        ),
                      ],
                    ],
                  ),
                ),

                // ── 하단 컨트롤 ────────────────────────────────────────────
                Positioned(
                  left: 0,
                  right: 0,
                  bottom: 0,
                  child: Container(
                    padding: EdgeInsets.fromLTRB(
                        hPad, h * 0.048, hPad, h * 0.004),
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
                        // 마이크 버튼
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

                        // 하단 보조 버튼
                        if (_step == _EnrollmentStep.failed) ...[
                          TextButton(
                            onPressed: _resetAll,
                            child: const Text('처음부터 다시 시도'),
                          ),
                          TextButton(
                            onPressed: () => Navigator.of(context).pop(),
                            child: Text(
                              '건너뛰기',
                              style: TextStyle(
                                  color: ArmiColors.textSecondary),
                            ),
                          ),
                        ] else if (_step == _EnrollmentStep.success &&
                            _verificationPassed) ...[
                          TextButton(
                            onPressed: () => unawaited(_clearAndReset()),
                            child: Text(
                              '등록된 음성 초기화',
                              style: TextStyle(
                                color: ArmiColors.textSecondary,
                                fontSize: bodySize * 0.85,
                              ),
                            ),
                          ),
                        ] else if (_step == _EnrollmentStep.success &&
                            !_verificationPassed) ...[
                          Row(
                            mainAxisAlignment: MainAxisAlignment.center,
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
                        ] else if (_step == _EnrollmentStep.preRecording ||
                            _step == _EnrollmentStep.verifyReady) ...[
                          TextButton(
                            onPressed: () => Navigator.of(context).pop(),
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
        child: Icon(icon, size: size * 0.44, color: ArmiColors.textPrimary),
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
