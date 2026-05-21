import 'dart:async';
import 'dart:math' show min;

import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import '../api/armi_api_exception.dart';
import '../api/armi_tablet_session_store.dart';
import '../api/models/armi_api_models.dart';
import '../api/repositories/spring_armi_api_repository.dart';
import '../voice/armi_voice_engine.dart';
import '../voice/native_android_voice_engine.dart';
import 'armi_loading_screen.dart';
import 'armi_result_screen.dart';
import 'toss_page_route.dart';

enum _RegistrationState {
  idle,
  speakingPrompt,
  listening,
  thinking,
  success,
  failed,
}

class ArmiVoiceScreen extends StatefulWidget {
  const ArmiVoiceScreen({super.key});

  @override
  State<ArmiVoiceScreen> createState() => _ArmiVoiceScreenState();
}

class _ArmiVoiceScreenState extends State<ArmiVoiceScreen>
    with TickerProviderStateMixin {
  final GlobalKey<ArmiAvatarWebViewState> _avatarKey =
      GlobalKey<ArmiAvatarWebViewState>();

  final ArmiVoiceEngine _voiceEngine = NativeAndroidVoiceEngine();

  _RegistrationState _state = _RegistrationState.idle;
  bool _hasMicPermission = false;

  // 최초 자동 listen이 빈 결과로 끝났을 때 바로 failed로 보내지 않기 위한 플래그
  bool _hasAutoListenAttempted = false;

  // 너무 빨리 끝난 자동 listen을 1회만 재시도하기 위한 플래그
  bool _hasRetriedEarlyAutoListen = false;

  // listenOnce 중복 실행 방지
  bool _isListeningInProgress = false;

  String _recognizedName = '';

  late final AnimationController _pulseCtrl;
  late final Animation<double> _pulseAnim;
  late final AnimationController _wave1;
  late final AnimationController _wave2;
  late final AnimationController _wave3;

  @override
  void initState() {
    super.initState();

    _pulseCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 800),
    )..repeat(reverse: true);

    _pulseAnim = Tween<double>(begin: 1.0, end: 1.10).animate(
      CurvedAnimation(parent: _pulseCtrl, curve: Curves.easeInOut),
    );

    _wave1 = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1300),
    );

    _wave2 = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1300),
    );

    _wave3 = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1300),
    );

    unawaited(_initialize());
  }

  @override
  void dispose() {
    _pulseCtrl.dispose();
    _wave1.dispose();
    _wave2.dispose();
    _wave3.dispose();
    unawaited(_voiceEngine.dispose());
    super.dispose();
  }

  void _startWaves() {
    _wave1.repeat();

    Future.delayed(const Duration(milliseconds: 340), () {
      if (mounted) _wave2.repeat();
    });

    Future.delayed(const Duration(milliseconds: 680), () {
      if (mounted) _wave3.repeat();
    });
  }

  void _stopWaves() {
    _wave1.stop();
    _wave2.stop();
    _wave3.stop();
  }

  Future<void> _initialize() async {
    await _requestPermission();

    try {
      await _voiceEngine.initialize();
    } catch (e) {
      debugPrint('Voice engine init error: $e');
    }

    if (!mounted) return;

    await _speakPrompt(manual: false);
  }

  Future<void> _requestPermission() async {
    final status = await Permission.microphone.request();

    if (!mounted) return;
    setState(() => _hasMicPermission = status.isGranted);
  }

  Future<void> _speakPrompt({bool manual = false}) async {
    debugPrint('[VOICE REGISTRATION] speak prompt start manual=$manual');
    await _voiceEngine.stop();
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.speaking);
    _setRegistrationState(_RegistrationState.speakingPrompt);

    try {
      await _voiceEngine.speak('안녕하세요. 성함을 천천히 말씀해 주세요.');
    } catch (e) {
      debugPrint('[VOICE REGISTRATION] TTS error: $e');
    }

    debugPrint('[VOICE REGISTRATION] speak prompt done manual=$manual');

    if (!mounted || _state != _RegistrationState.speakingPrompt) return;

    // TTS 종료 후 짧게 쉬고 STT 시작 (오디오 포커스 해제 대기)
    await Future.delayed(const Duration(milliseconds: 350));

    if (!mounted || _state != _RegistrationState.speakingPrompt) return;

    await _startListening(manual: manual);
  }

  Future<void> _startListening({bool manual = false}) async {
    if (_isListeningInProgress) {
      debugPrint('[VOICE REGISTRATION] listen skipped: already in progress');
      return;
    }

    if (!_hasMicPermission) {
      _showSnackBar('마이크 권한이 필요합니다.');
      return;
    }

    _isListeningInProgress = true;

    final listenStartedAt = DateTime.now();

    debugPrint('[VOICE REGISTRATION] start listening manual=$manual');

    _setRegistrationState(_RegistrationState.listening);
    debugPrint('[VOICE REGISTRATION] avatar currentState=${_avatarKey.currentState}');
    debugPrint('[VOICE REGISTRATION] set avatar listening');
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.listening);
    _startWaves();

    String? recognized;

    try {
      recognized = await _voiceEngine.listenOnce(
        localeId: 'ko-KR',

        // Flutter 쪽 요청 시간은 충분히 준다.
        // 실제 “띠링 후 최소 5초 듣기”는 Android SpeechRecognizer intent timeout도 같이 맞춰야 한다.
        listenFor: const Duration(seconds: 10),
      );
    } catch (e) {
      final eStr = e.toString();
      if (eStr.contains('STT_CLIENT_ERROR') || eStr.contains('RECOGNIZER_BUSY')) {
        debugPrint('[VOICE REGISTRATION] [STT] session error (client/busy): $e');
      } else {
        debugPrint('[VOICE REGISTRATION] listen error: $e');
      }
    } finally {
      _isListeningInProgress = false;
    }

    if (!mounted || _state != _RegistrationState.listening) return;

    final trimmed = recognized?.trim() ?? '';
    final elapsedMs = DateTime.now().difference(listenStartedAt).inMilliseconds;

    debugPrint(
      '[VOICE REGISTRATION] listen finished '
      'elapsed=${elapsedMs}ms manual=$manual recognized="$trimmed"',
    );

    if (trimmed.isNotEmpty) {
      setState(() => _recognizedName = trimmed);
      await _handleRecognitionComplete(trimmed);
      return;
    }

    _stopWaves();

    final isFirstAutoAttempt = !_hasAutoListenAttempted && !manual;
    final endedTooEarly = elapsedMs < 2500;

    // 자동 첫 listen이 2.5초도 안 돼서 빈 결과로 끝나면
    // 사용자가 말할 기회가 없었다고 보고 딱 1회만 다시 듣는다.
    if (isFirstAutoAttempt && endedTooEarly && !_hasRetriedEarlyAutoListen) {
      debugPrint(
        '[VOICE REGISTRATION] auto listen ended too early; retry once',
      );

      _hasRetriedEarlyAutoListen = true;

      await _voiceEngine.stop();
      await Future.delayed(const Duration(milliseconds: 1000));

      if (!mounted) return;

      await _startListening(manual: false);
      return;
    }

    if (!manual) {
      _hasAutoListenAttempted = true;
    }

    // 최초 자동 listen이 충분히 진행됐는데도 빈 결과면
    // 바로 실패 화면을 띄우지 않고 idle로 복귀한다.
    if (isFirstAutoAttempt) {
      debugPrint(
        '[VOICE REGISTRATION] first auto listen empty; returning to idle',
      );

      await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.idle);
      _setRegistrationState(_RegistrationState.idle);
      _showSnackBar('잘 들리지 않았어요. 마이크 버튼을 눌러 다시 말씀해 주세요.');
      return;
    }

    // 사용자가 직접 마이크를 눌러 시도한 경우에는 실패 화면을 보여준다.
    debugPrint('[VOICE REGISTRATION] manual listen empty; showing failed');

    _setRegistrationState(_RegistrationState.failed);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused);
  }

  Future<void> _retry() async {
    _recognizedName = '';
    _stopWaves();

    // 수동 재시도이므로 자동 listen 관련 상태는 건드리지 않는다.
    // listenOnce가 완료된 뒤 상태를 덮어쓰지 못하도록 먼저 idle로 변경
    _setRegistrationState(_RegistrationState.idle);

    await _voiceEngine.stop();

    if (mounted) setState(() {});
    await _speakPrompt(manual: true);
  }

  Future<void> _continueWithName(String name) async {
    _stopWaves();
    _setRegistrationState(_RegistrationState.thinking);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.thinking);

    final tabletId = ArmiTabletSessionStore.tabletId;
    final token = ArmiTabletSessionStore.accessToken;

    if (tabletId == null ||
        tabletId.isEmpty ||
        token == null ||
        token.isEmpty) {
      debugPrint('[VOICE REGISTRATION] MISSING TABLET SESSION');
      _showSnackBar('태블릿 인증 정보가 없습니다. 다시 등록해 주세요.');
      await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused);
      _setRegistrationState(_RegistrationState.failed);
      return;
    }

    try {
      await SpringArmiApiRepository().completeVoiceRegistration(
        tabletId: tabletId,
        request: const VoiceRegistrationCompleteReqDto(voiceRegistered: true),
      );
    } on ArmiApiException catch (e) {
      debugPrint(
        '[VOICE REGISTRATION] API ERROR '
        '${e.statusCode} code=${e.code} ${e.message}',
      );

      // 409 + ALREADY_REGISTERED: 이미 등록 완료 상태이므로 성공으로 간주
      final upperCode = (e.code ?? '').toUpperCase();
      final upperMessage = e.message.toUpperCase();
      final isAlreadyRegistered = e.statusCode == 409 &&
          (upperCode.contains('ALREADY_REGISTERED') ||
              upperMessage.contains('ALREADY_REGISTERED') ||
              upperMessage.contains('ALREADY REGISTERED'));

      if (isAlreadyRegistered) {
        debugPrint(
          '[VOICE REGISTRATION] ALREADY REGISTERED — treating as success',
        );
      } else {
        _showSnackBar('음성 등록 정보를 저장하지 못했습니다. 다시 시도해 주세요.');
        await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused);
        _setRegistrationState(_RegistrationState.failed);
        return;
      }
    } catch (e) {
      debugPrint('[VOICE REGISTRATION] UNKNOWN ERROR $e');
      _showSnackBar('음성 등록 정보를 저장하지 못했습니다. 다시 시도해 주세요.');
      await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused);
      _setRegistrationState(_RegistrationState.failed);
      return;
    }

    if (!mounted) return;

    Navigator.of(context).pushReplacement(
      TossPageRoute(
        page: ArmiLoadingScreen(
          message: '음성 정보를 확인하고 있어요',
          subMessage: '$name 님의 정보를 준비하고 있습니다.',
          nextPageBuilder: (_) => ArmiResultScreen(
            success: true,
            name: name,
          ),
        ),
      ),
    );
  }

  Future<void> _skipToNext() async {
    await _continueWithName(
      _recognizedName.isEmpty ? '테스트 사용자' : _recognizedName,
    );
  }

  void _setRegistrationState(_RegistrationState next) {
    if (!mounted) return;
    setState(() => _state = next);
  }

  Future<void> _handleRecognitionComplete(String recognized) async {
    final trimmed = recognized.trim();

    if (trimmed.isEmpty) return;

    _stopWaves();
    _setRegistrationState(_RegistrationState.success);

    await _voiceEngine.stop();
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confirm);

    if (!mounted) return;
    setState(() => _recognizedName = trimmed);
  }

  void _showSnackBar(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
  }

  void _onMicTap() {
    switch (_state) {
      case _RegistrationState.listening:
        _setRegistrationState(_RegistrationState.idle);
        _stopWaves();
        unawaited(_voiceEngine.stop());
        break;
      case _RegistrationState.success:
        unawaited(_continueWithName(_recognizedName));
        break;
      case _RegistrationState.idle:
      case _RegistrationState.failed:
        unawaited(_speakPrompt(manual: true));
        break;
      default:
        break;
    }
  }

  String get _statusTitle {
    switch (_state) {
      case _RegistrationState.speakingPrompt:
        return '안내를 들려드리고 있어요';
      case _RegistrationState.listening:
        return '말씀해 주세요';
      case _RegistrationState.thinking:
        return '등록 정보를 정리하고 있어요';
      case _RegistrationState.success:
        return '이름을 확인했어요!';
      case _RegistrationState.failed:
        return '이름을 인식하지 못했어요. \n 마이크 버튼을 눌러 다시 시도해 주세요';
      case _RegistrationState.idle:
        return '마이크 버튼을 눌러 시작해 주세요';
    }
  }

  String get _statusSubtitle {
    switch (_state) {
      case _RegistrationState.speakingPrompt:
        return '안내가 끝나면 자동으로 음성 인식을 시작합니다.';
      case _RegistrationState.listening:
        return '이름을 크고 또렷하게 말씀해 주세요';
      case _RegistrationState.thinking:
        return '입력된 이름을 확인하는 중입니다.';
      case _RegistrationState.success:
        return '인식된 성함: $_recognizedName';
      case _RegistrationState.failed:
        return '';
      case _RegistrationState.idle:
        return '이름을 크고 또렷하게 말씀해 주세요';
    }
  }

  bool get _isListening => _state == _RegistrationState.listening;
  bool get _isFailed => _state == _RegistrationState.failed;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (ctx, c) {
            final w = c.maxWidth;
            final h = c.maxHeight;

            // 웰컴 화면과 동일한 기준:
            // 중앙 테서렉트를 메인 페이지 수준의 존재감으로 키움.
            final avatarSize = min(w * 0.62, h * 0.88).clamp(220.0, 820.0);

            // 음성 화면은 하단 마이크 UI가 있으므로 웰컴보다 살짝 위에 배치.
            final avatarCY = h * 0.34;

            final hPad = w * 0.07;
            final headerTop = h * 0.024;
            final headerButtonSize = h * 0.058;

            final titleSize = min(h * 0.050, w * 0.035).clamp(24.0, 52.0);
            final bodySize = min(h * 0.030, w * 0.021).clamp(16.0, 32.0);

            final micAreaSize = h * 0.17;
            final micButtonSize = h * 0.125;
            final skipButtonH = (h * 0.072).clamp(48.0, 76.0);

            // 실패 화면에서는 안내 문구를 제거했기 때문에 제목을 조금 더 아래로 배치
            final statusTop = _isFailed ? h * 0.64 : h * 0.59;

            final statusSubtitle = _statusSubtitle;

            return Stack(
              clipBehavior: Clip.hardEdge,
              children: [
                // ── 0. 배경 이미지 ─────────────────────────────────────
                Positioned.fill(
                  child: Image.asset(
                    'assets/images/armi_onboarding_bg_blue.png',
                    fit: BoxFit.cover,
                    alignment: Alignment.center,
                  ),
                ),

                // ── 0-1. 가독성용 화이트 오버레이 ─────────────────────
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

                // ── 1. 상단 헤더 ─────────────────────────────────────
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
                        '음성 인식',
                        style: TextStyle(
                          fontSize: h * 0.032,
                          fontWeight: FontWeight.w700,
                          color: ArmiColors.textPrimary,
                        ),
                      ),
                    ],
                  ),
                ),

                // ── 2. 테서렉트 — 중앙 유지 + 메인 페이지급 크기 ─────────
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

                // ── 3. 상태 텍스트 ────────────────────────────────────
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
                          color: _isListening
                              ? ArmiColors.primaryDeep
                              : ArmiColors.textPrimary,
                          height: 1.14,
                          letterSpacing: -0.8,
                        ),
                      ),
                      if (statusSubtitle.isNotEmpty) ...[
                        SizedBox(height: h * 0.010),
                        Text(
                          statusSubtitle,
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: bodySize,
                            fontWeight: FontWeight.w500,
                            color: _isListening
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

                // ── 4. 하단 컨트롤 영역 ───────────────────────────────
                Positioned(
                  left: 0,
                  right: 0,
                  bottom: 0,
                  child: Container(
                    padding: EdgeInsets.fromLTRB(
                      hPad,
                      h * 0.048,
                      hPad,
                      h * 0.004,
                    ),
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
                        SizedBox(
                          width: micAreaSize,
                          height: micAreaSize,
                          child: Stack(
                            alignment: Alignment.center,
                            clipBehavior: Clip.none,
                            children: [
                              if (_isListening) ...[
                                _WaveRing(
                                  ctrl: _wave1,
                                  maxSize: h * 0.16,
                                  color: ArmiColors.primaryLight,
                                ),
                                _WaveRing(
                                  ctrl: _wave2,
                                  maxSize: h * 0.13,
                                  color: ArmiColors.primaryLight,
                                ),
                                _WaveRing(
                                  ctrl: _wave3,
                                  maxSize: h * 0.10,
                                  color: ArmiColors.primaryLight,
                                ),
                              ],
                              GestureDetector(
                                onTap: _onMicTap,
                                child: AnimatedBuilder(
                                  animation: _pulseAnim,
                                  builder: (_, child) {
                                    return Transform.scale(
                                      scale: _isListening
                                          ? _pulseAnim.value
                                          : 1.0,
                                      child: child,
                                    );
                                  },
                                  child: AnimatedContainer(
                                    duration: const Duration(milliseconds: 300),
                                    curve: Curves.easeOutCubic,
                                    width: micButtonSize,
                                    height: micButtonSize,
                                    decoration: BoxDecoration(
                                      shape: BoxShape.circle,
                                      color: _isListening
                                          ? ArmiColors.primary
                                          : ArmiColors.primaryTint,
                                      boxShadow: [
                                        BoxShadow(
                                          color: ArmiColors.primary.withValues(
                                            alpha: _isListening ? 0.40 : 0.14,
                                          ),
                                          blurRadius: _isListening ? 32 : 18,
                                          spreadRadius: _isListening ? 8 : 3,
                                        ),
                                      ],
                                    ),
                                    child: Icon(
                                      _isListening
                                          ? Icons.graphic_eq_rounded
                                          : Icons.mic_rounded,
                                      size: h * 0.058,
                                      color: _isListening
                                          ? Colors.white
                                          : ArmiColors.primary,
                                    ),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                        AnimatedSwitcher(
                          duration: const Duration(milliseconds: 200),
                          child: _isListening
                              ? TextButton.icon(
                                  key: const ValueKey('cancel'),
                                  onPressed: _retry,
                                  icon: Icon(
                                    Icons.stop_circle_outlined,
                                    size: h * 0.030,
                                    color: ArmiColors.textMuted,
                                  ),
                                  label: Text(
                                    '다시 시도',
                                    style: TextStyle(
                                      fontSize: h * 0.024,
                                      color: ArmiColors.textMuted,
                                    ),
                                  ),
                                )
                              : SizedBox(
                                  key: const ValueKey('empty'),
                                  height: h * 0.026,
                                ),
                        ),
                        SizedBox(
                          width: double.infinity,
                          height: skipButtonH,
                          child: OutlinedButton.icon(
                            onPressed: _skipToNext,
                            icon: Icon(
                              Icons.skip_next_rounded,
                              size: h * 0.034,
                              color: ArmiColors.primaryDeep,
                            ),
                            label: Text(
                              '다음(테스트용)',
                              style: TextStyle(
                                fontSize: h * 0.026,
                                fontWeight: FontWeight.w700,
                                color: ArmiColors.primaryDeep,
                                letterSpacing: -0.3,
                              ),
                            ),
                            style: OutlinedButton.styleFrom(
                              side: const BorderSide(
                                color: ArmiColors.primaryLight,
                                width: 2.0,
                              ),
                              backgroundColor:
                                  ArmiColors.primaryTint.withValues(alpha: 0.88),
                              shape: RoundedRectangleBorder(
                                borderRadius:
                                    BorderRadius.circular(skipButtonH / 2),
                              ),
                            ),
                          ),
                        ),
                      ],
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
        final scale = 0.75 + t * 0.50;
        final opacity = (1.0 - t).clamp(0.0, 1.0);

        return Transform.scale(
          scale: scale,
          child: Opacity(
            opacity: opacity,
            child: Container(
              width: maxSize,
              height: maxSize,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                border: Border.all(
                  color: color,
                  width: 2.8,
                ),
              ),
            ),
          ),
        );
      },
    );
  }
}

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
          color: Colors.white.withValues(alpha: 0.78),
          borderRadius: BorderRadius.circular(size * 0.35),
          border: Border.all(
            color: Colors.white.withValues(alpha: 0.9),
          ),
          boxShadow: [
            BoxShadow(
              color: ArmiColors.primary.withValues(alpha: 0.08),
              blurRadius: 18,
              offset: const Offset(0, 8),
            ),
          ],
        ),
        child: Icon(
          icon,
          size: size * 0.46,
          color: ArmiColors.textSecondary,
        ),
      ),
    );
  }
}