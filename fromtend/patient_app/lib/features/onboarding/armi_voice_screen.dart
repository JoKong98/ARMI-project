import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:speech_to_text/speech_recognition_error.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import 'armi_loading_screen.dart';
import 'armi_result_screen.dart';
import 'onboarding_metrics.dart';
import 'onboarding_reveal_line.dart';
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
  final SpeechToText _speechToText = SpeechToText();
  final FlutterTts _flutterTts = FlutterTts();

  _RegistrationState _state = _RegistrationState.idle;
  bool _speechAvailable = false;
  bool _hasMicPermission = false;
  bool _hasProcessed = false;
  String _recognizedName = '';
  String _localeId = 'ko_KR';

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
    unawaited(_speechToText.stop());
    unawaited(_flutterTts.stop());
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
    await _initializeSpeech();
    await _initializeTts();
    if (!mounted) return;
    await _speakPrompt();
  }

  Future<void> _requestPermission() async {
    final status = await Permission.microphone.request();
    if (!mounted) return;
    setState(() => _hasMicPermission = status.isGranted);
  }

  Future<void> _initializeSpeech() async {
    if (!_hasMicPermission) return;
    try {
      final available = await _speechToText.initialize(
        onStatus: _onSpeechStatus,
        onError: _onSpeechError,
        debugLogging: false,
      );
      if (available) {
        await _resolveLocale();
      }
      if (!mounted) return;
      setState(() => _speechAvailable = available);
    } catch (error) {
      debugPrint('Voice registration speech init error: $error');
    }
  }

  Future<void> _resolveLocale() async {
    final locales = await _speechToText.locales();
    for (final locale in locales) {
      final id = locale.localeId.toLowerCase();
      if (id == 'ko_kr' || id == 'ko-kr') {
        _localeId = locale.localeId;
        return;
      }
    }
    final systemLocale = await _speechToText.systemLocale();
    if (systemLocale != null) {
      _localeId = systemLocale.localeId;
    }
  }

  Future<void> _initializeTts() async {
    await _flutterTts.setLanguage('ko-KR');
    await _flutterTts.setSpeechRate(0.43);
    await _flutterTts.setPitch(1.0);
    await _flutterTts.setVolume(1.0);
    await _flutterTts.awaitSpeakCompletion(true);

    _flutterTts.setStartHandler(() {
      if (!mounted) return;
      _setRegistrationState(_RegistrationState.speakingPrompt);
    });

    _flutterTts.setCompletionHandler(() {
      if (!mounted) return;
      if (_state == _RegistrationState.speakingPrompt) {
        unawaited(_startListening());
      }
    });

    _flutterTts.setErrorHandler((message) {
      debugPrint('Voice registration TTS error: $message');
      if (!mounted) return;
      if (_state == _RegistrationState.speakingPrompt) {
        unawaited(_startListening());
      }
    });
  }

  Future<void> _speakPrompt() async {
    await _flutterTts.stop();
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.speaking);
    _setRegistrationState(_RegistrationState.speakingPrompt);
    await _flutterTts.speak('안녕하세요. 성함을 천천히 말씀해 주세요.');
  }

  Future<void> _startListening() async {
    if (!_hasMicPermission) {
      _showSnackBar('마이크 권한이 필요합니다.');
      return;
    }
    if (!_speechAvailable) {
      _showSnackBar('음성 인식을 사용할 수 없습니다.');
      return;
    }
    _hasProcessed = false;
    _setRegistrationState(_RegistrationState.listening);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.listening);
    _startWaves();

    await _speechToText.listen(
      onResult: _onSpeechResult,
      localeId: _localeId,
      listenFor: const Duration(seconds: 8),
      pauseFor: const Duration(seconds: 2),
      listenOptions: SpeechListenOptions(
        partialResults: true,
        cancelOnError: false,
        listenMode: ListenMode.confirmation,
      ),
    );
  }

  Future<void> _retry() async {
    _recognizedName = '';
    _hasProcessed = false;
    _stopWaves();
    await _speechToText.stop();
    if (mounted) setState(() {});
    await _speakPrompt();
  }

  Future<void> _continueWithName(String name) async {
    _stopWaves();
    _setRegistrationState(_RegistrationState.thinking);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.thinking);
    if (!mounted) return;
    Navigator.of(context).pushReplacement(
      TossPageRoute(
        page: ArmiLoadingScreen(
          message: '음성 정보를 확인하고 있어요',
          subMessage: '$name 님의 정보를 준비하고 있습니다.',
          nextPageBuilder: (_) => ArmiResultScreen(success: true, name: name),
        ),
      ),
    );
  }

  Future<void> _skipToNext() async {
    await _continueWithName(
        _recognizedName.isEmpty ? '테스트 사용자' : _recognizedName);
  }

  void _setRegistrationState(_RegistrationState next) {
    if (!mounted) return;
    setState(() => _state = next);
  }

  void _onSpeechStatus(String status) {
    debugPrint('Voice registration speech status: $status');
    if (!mounted) return;
    if ((status == 'done' || status == 'notListening') &&
        _recognizedName.trim().isNotEmpty &&
        !_hasProcessed) {
      unawaited(_handleRecognitionComplete(_recognizedName));
    }
  }

  void _onSpeechError(SpeechRecognitionError error) {
    debugPrint(
      'Voice registration speech error: ${error.errorMsg} / permanent=${error.permanent}',
    );
    if (!mounted) return;
    if (_recognizedName.trim().isNotEmpty && !_hasProcessed) {
      unawaited(_handleRecognitionComplete(_recognizedName));
      return;
    }
    _stopWaves();
    _setRegistrationState(_RegistrationState.failed);
    unawaited(
        _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused));
  }

  void _onSpeechResult(SpeechRecognitionResult result) {
    if (!mounted) return;
    setState(() => _recognizedName = result.recognizedWords.trim());
    if (result.finalResult && result.recognizedWords.trim().isNotEmpty) {
      unawaited(_handleRecognitionComplete(result.recognizedWords.trim()));
    }
  }

  Future<void> _handleRecognitionComplete(String recognized) async {
    final trimmed = recognized.trim();
    if (trimmed.isEmpty || _hasProcessed) return;
    _hasProcessed = true;
    _stopWaves();
    _setRegistrationState(_RegistrationState.success);
    await _speechToText.stop();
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
        unawaited(_speechToText.stop());
        break;
      case _RegistrationState.success:
        unawaited(_continueWithName(_recognizedName));
        break;
      case _RegistrationState.idle:
      case _RegistrationState.failed:
        unawaited(_speakPrompt());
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
        return '이름을 다시 들려주세요';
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
        return '인식이 어려웠어요. 다시 한 번 또렷하게 말씀해 주세요.';
      case _RegistrationState.idle:
        return '이름을 크고 또렷하게 말씀해 주세요';
    }
  }

  bool get _isListening => _state == _RegistrationState.listening;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (ctx, c) {
            final w = c.maxWidth;
            final h = c.maxHeight;
            final metrics = OnboardingMetrics.fromHeight(h);

            return Column(
              children: [
                Padding(
                  padding: EdgeInsets.symmetric(
                    horizontal: w * 0.05,
                    vertical: h * 0.016,
                  ),
                  child: Row(
                    children: [
                      _CircleButton(
                        onTap: () => Navigator.of(context).pop(),
                        size: h * 0.062,
                        icon: Icons.arrow_back_ios_new_rounded,
                      ),
                      SizedBox(width: w * 0.03),
                      Text(
                        '음성 인식',
                        style: TextStyle(
                          fontSize: h * 0.034,
                          fontWeight: FontWeight.w700,
                          color: ArmiColors.textPrimary,
                        ),
                      ),
                    ],
                  ),
                ),
                SizedBox(
                  width: metrics.characterSize * metrics.characterScale,
                  height: metrics.characterSize * metrics.characterScale,
                  child: ArmiAvatarWebView(
                    key: _avatarKey,
                    initialState: ArmiAvatarState.idle,
                  ),
                ),
                SizedBox(height: h * 0.012),
                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 220),
                  child: Text(
                    _statusTitle,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: metrics.titleSize,
                      fontWeight: FontWeight.w800,
                      color: _isListening
                          ? ArmiColors.primaryDeep
                          : ArmiColors.textPrimary,
                    ),
                  ),
                ),
                SizedBox(height: h * 0.010),
                OnboardingRevealLine(
                  delay: const Duration(milliseconds: 420),
                  child: Text(
                    _statusSubtitle,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: metrics.bodySize,
                      fontWeight: FontWeight.w500,
                      color: _isListening
                          ? ArmiColors.primary
                          : ArmiColors.textSecondary,
                    ),
                  ),
                ),
                const Spacer(),
                SizedBox(
                  width: h * 0.19,
                  height: h * 0.19,
                  child: Stack(
                    alignment: Alignment.center,
                    clipBehavior: Clip.none,
                    children: [
                      if (_isListening) ...[
                        _WaveRing(
                          ctrl: _wave1,
                          maxSize: h * 0.17,
                          color: ArmiColors.primaryLight,
                        ),
                        _WaveRing(
                          ctrl: _wave2,
                          maxSize: h * 0.14,
                          color: ArmiColors.primaryLight,
                        ),
                        _WaveRing(
                          ctrl: _wave3,
                          maxSize: h * 0.11,
                          color: ArmiColors.primaryLight,
                        ),
                      ],
                      GestureDetector(
                        onTap: _onMicTap,
                        child: AnimatedBuilder(
                          animation: _pulseAnim,
                          builder: (_, child) => Transform.scale(
                            scale: _isListening ? _pulseAnim.value : 1.0,
                            child: child,
                          ),
                          child: AnimatedContainer(
                            duration: const Duration(milliseconds: 300),
                            curve: Curves.easeOutCubic,
                            width: h * 0.14,
                            height: h * 0.14,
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
                              size: h * 0.065,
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
                SizedBox(height: h * 0.008),
                AnimatedSwitcher(
                  duration: const Duration(milliseconds: 200),
                  child: _isListening
                      ? TextButton.icon(
                          key: const ValueKey('cancel'),
                          onPressed: _retry,
                          icon: Icon(
                            Icons.stop_circle_outlined,
                            size: h * 0.034,
                            color: ArmiColors.textMuted,
                          ),
                          label: Text(
                            '다시 시도',
                            style: TextStyle(
                              fontSize: h * 0.028,
                              color: ArmiColors.textMuted,
                            ),
                          ),
                        )
                      : SizedBox(
                          key: const ValueKey('empty'),
                          height: h * 0.030,
                        ),
                ),
                Padding(
                  padding: EdgeInsets.fromLTRB(
                    w * 0.08,
                    0,
                    w * 0.08,
                    h * 0.010,
                  ),
                  child: OnboardingRevealLine(
                    delay: const Duration(milliseconds: 740),
                    beginOffset: const Offset(0, 0.35),
                    child: SizedBox(
                      width: double.infinity,
                      height: h * 0.085,
                      child: OutlinedButton.icon(
                        onPressed: _skipToNext,
                        icon: Icon(
                          Icons.skip_next_rounded,
                          size: h * 0.038,
                          color: ArmiColors.primaryDeep,
                        ),
                        label: Text(
                          '다음(테스트용)',
                          style: TextStyle(
                            fontSize: h * 0.030,
                            fontWeight: FontWeight.w700,
                            color: ArmiColors.primaryDeep,
                            letterSpacing: -0.3,
                          ),
                        ),
                        style: OutlinedButton.styleFrom(
                          side: BorderSide(
                            color: ArmiColors.primaryLight,
                            width: 2.0,
                          ),
                          backgroundColor: ArmiColors.primaryTint,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(h * 0.042),
                          ),
                        ),
                      ),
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
                border: Border.all(color: color, width: 2.8),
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
          color: ArmiColors.surfaceSoft,
          borderRadius: BorderRadius.circular(size * 0.35),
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
