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
import 'onboarding_reveal_line.dart';
import 'tesseract_onboarding_shell.dart';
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

class _ArmiVoiceScreenState extends State<ArmiVoiceScreen> {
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
  double _soundLevel = 0.0;
  double _minLevel = 50000.0;
  double _maxLevel = -50000.0;

  @override
  void initState() {
    super.initState();
    unawaited(_initialize());
  }

  @override
  void dispose() {
    unawaited(_speechToText.stop());
    unawaited(_flutterTts.stop());
    super.dispose();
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
    _minLevel = 50000.0;
    _maxLevel = -50000.0;
    _soundLevel = 0.0;
    _setRegistrationState(_RegistrationState.listening);
    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.listening);

    await _speechToText.listen(
      onResult: _onSpeechResult,
      localeId: _localeId,
      listenFor: const Duration(seconds: 8),
      pauseFor: const Duration(seconds: 2),
      onSoundLevelChange: _onSoundLevelChange,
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
    if (mounted) {
      setState(() {});
    }
    await _speakPrompt();
  }

  Future<void> _continueWithName(String name) async {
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
    await _continueWithName(_recognizedName.isEmpty ? '테스트 사용자' : _recognizedName);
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
    _setRegistrationState(_RegistrationState.failed);
    unawaited(_avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused));
  }

  void _onSpeechResult(SpeechRecognitionResult result) {
    if (!mounted) return;
    setState(() => _recognizedName = result.recognizedWords.trim());
    if (result.finalResult && result.recognizedWords.trim().isNotEmpty) {
      unawaited(_handleRecognitionComplete(result.recognizedWords.trim()));
    }
  }

  void _onSoundLevelChange(double level) {
    if (!mounted) return;
    _minLevel = _minLevel > level ? level : _minLevel;
    _maxLevel = _maxLevel < level ? level : _maxLevel;
    final range = (_maxLevel - _minLevel).abs();
    final normalized =
        range < 1 ? 0.0 : ((level - _minLevel) / range).clamp(0.0, 1.0);
    setState(() => _soundLevel = normalized);
  }

  Future<void> _handleRecognitionComplete(String recognized) async {
    final trimmed = recognized.trim();
    if (trimmed.isEmpty || _hasProcessed) return;
    _hasProcessed = true;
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

  String get _title {
    switch (_state) {
      case _RegistrationState.speakingPrompt:
        return '안내를 들려드리고 있어요';
      case _RegistrationState.listening:
        return '성함을 듣고 있어요';
      case _RegistrationState.thinking:
        return '등록 정보를 정리하고 있어요';
      case _RegistrationState.success:
        return '이름을 확인했어요';
      case _RegistrationState.failed:
        return '이름을 다시 들려주세요';
      case _RegistrationState.idle:
        return '음성 등록을 준비하고 있어요';
    }
  }

  String get _subtitle {
    switch (_state) {
      case _RegistrationState.speakingPrompt:
        return '안내가 끝나면 자동으로 음성 인식을 시작합니다.';
      case _RegistrationState.listening:
        return '마이크에 가까이 대고 천천히 말씀해 주세요.';
      case _RegistrationState.thinking:
        return '입력된 이름을 확인하는 중입니다.';
      case _RegistrationState.success:
        return '인식된 성함이 맞으면 다음 단계로 이동해 주세요.';
      case _RegistrationState.failed:
        return '인식이 어려웠어요. 다시 한 번 또렷하게 말씀해 주세요.';
      case _RegistrationState.idle:
        return '권한과 음성 설정을 준비하고 있습니다.';
    }
  }

  @override
  Widget build(BuildContext context) {
    return TesseractOnboardingShell(
      avatarKey: _avatarKey,
      avatarState: _avatarState,
      onBack: () => Navigator.of(context).pop(),
      title: _title,
      subtitle: _subtitle,
      content: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          OnboardingRevealLine(
            delay: const Duration(milliseconds: 120),
            child: _StatusCard(
              title: '인식된 이름',
              value: _recognizedName.isEmpty ? '아직 없음' : _recognizedName,
              highlight: _recognizedName.isNotEmpty,
            ),
          ),
          const SizedBox(height: 18),
          OnboardingRevealLine(
            delay: const Duration(milliseconds: 220),
            child: _WaveLevelCard(
              level: _soundLevel,
              active: _state == _RegistrationState.listening,
            ),
          ),
          const SizedBox(height: 18),
          OnboardingRevealLine(
            delay: const Duration(milliseconds: 320),
            child: _ActionHint(
              state: _state,
              hasMicPermission: _hasMicPermission,
              speechAvailable: _speechAvailable,
            ),
          ),
        ],
      ),
      footer: Column(
        children: [
          SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              onPressed: switch (_state) {
                _RegistrationState.success => () => _continueWithName(_recognizedName),
                _RegistrationState.listening => () => _speechToText.stop(),
                _ => _retry,
              },
              icon: Icon(
                switch (_state) {
                  _RegistrationState.success => Icons.arrow_forward_rounded,
                  _RegistrationState.listening => Icons.stop_circle_outlined,
                  _ => Icons.mic_rounded,
                },
              ),
              label: Text(
                switch (_state) {
                  _RegistrationState.success => '다음으로',
                  _RegistrationState.listening => '듣기 멈추기',
                  _ => '다시 등록하기',
                },
              ),
              style: FilledButton.styleFrom(
                backgroundColor: ArmiColors.primary,
                foregroundColor: Colors.white,
                minimumSize: const Size.fromHeight(68),
                textStyle: const TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.w800,
                ),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(999),
                ),
              ),
            ),
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: double.infinity,
            child: OutlinedButton(
              onPressed: _skipToNext,
              style: OutlinedButton.styleFrom(
                foregroundColor: ArmiColors.textPrimary,
                side: BorderSide(
                  color: ArmiColors.border.withValues(alpha: 0.9),
                ),
                minimumSize: const Size.fromHeight(62),
                textStyle: const TextStyle(
                  fontSize: 19,
                  fontWeight: FontWeight.w700,
                ),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(999),
                ),
              ),
              child: const Text('다음'),
            ),
          ),
          if (_state != _RegistrationState.listening) ...[
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton(
                onPressed: _speakPrompt,
                style: OutlinedButton.styleFrom(
                  foregroundColor: ArmiColors.textPrimary,
                  side: BorderSide(
                    color: ArmiColors.border.withValues(alpha: 0.9),
                  ),
                  minimumSize: const Size.fromHeight(62),
                  textStyle: const TextStyle(
                    fontSize: 19,
                    fontWeight: FontWeight.w700,
                  ),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(999),
                  ),
                ),
                child: const Text('안내 다시 듣기'),
              ),
            ),
          ],
        ],
      ),
    );
  }

  String get _avatarState {
    switch (_state) {
      case _RegistrationState.speakingPrompt:
        return ArmiAvatarState.speaking;
      case _RegistrationState.listening:
        return ArmiAvatarState.listening;
      case _RegistrationState.thinking:
        return ArmiAvatarState.thinking;
      case _RegistrationState.success:
        return ArmiAvatarState.confirm;
      case _RegistrationState.failed:
        return ArmiAvatarState.confused;
      case _RegistrationState.idle:
        return ArmiAvatarState.idle;
    }
  }
}

class _StatusCard extends StatelessWidget {
  const _StatusCard({
    required this.title,
    required this.value,
    required this.highlight,
  });

  final String title;
  final String value;
  final bool highlight;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.72),
        borderRadius: BorderRadius.circular(22),
        border: Border.all(color: ArmiColors.border.withValues(alpha: 0.82)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: const TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: ArmiColors.textMuted,
            ),
          ),
          const SizedBox(height: 10),
          Text(
            value,
            style: TextStyle(
              fontSize: 28,
              fontWeight: FontWeight.w800,
              color: highlight ? ArmiColors.primaryDeep : ArmiColors.textPrimary,
            ),
          ),
        ],
      ),
    );
  }
}

class _WaveLevelCard extends StatelessWidget {
  const _WaveLevelCard({
    required this.level,
    required this.active,
  });

  final double level;
  final bool active;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 18),
      decoration: BoxDecoration(
        color: ArmiColors.primaryTint.withValues(alpha: 0.58),
        borderRadius: BorderRadius.circular(22),
        border: Border.all(color: ArmiColors.border.withValues(alpha: 0.75)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            active ? '음성을 감지하고 있어요' : '대기 중',
            style: const TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w700,
              color: ArmiColors.textPrimary,
            ),
          ),
          const SizedBox(height: 16),
          SizedBox(
            height: 42,
            child: Row(
              children: List.generate(18, (index) {
                final threshold = ((index % 6) + 1) / 7;
                final filled = active && level > threshold;
                return Expanded(
                  child: Align(
                    alignment: Alignment.bottomCenter,
                    child: AnimatedContainer(
                      duration: const Duration(milliseconds: 120),
                      width: 8,
                      height: filled ? 14 + (index % 5) * 5.0 : 10,
                      decoration: BoxDecoration(
                        color: filled
                            ? ArmiColors.primary
                            : ArmiColors.primaryLight.withValues(alpha: 0.55),
                        borderRadius: BorderRadius.circular(999),
                      ),
                    ),
                  ),
                );
              }),
            ),
          ),
        ],
      ),
    );
  }
}

class _ActionHint extends StatelessWidget {
  const _ActionHint({
    required this.state,
    required this.hasMicPermission,
    required this.speechAvailable,
  });

  final _RegistrationState state;
  final bool hasMicPermission;
  final bool speechAvailable;

  @override
  Widget build(BuildContext context) {
    final items = <String>[];
    if (!hasMicPermission) {
      items.add('마이크 권한이 필요합니다.');
    }
    if (hasMicPermission && !speechAvailable) {
      items.add('기기 음성 인식 설정을 확인해 주세요.');
    }
    if (state == _RegistrationState.success) {
      items.add('이름이 맞다면 다음으로 진행해 주세요.');
    }
    if (state == _RegistrationState.failed) {
      items.add('버튼을 눌러 다시 등록할 수 있습니다.');
    }
    if (_canPrompt(state)) {
      items.add('성함만 짧게 말씀하셔도 됩니다.');
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: items
          .map(
            (item) => Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Padding(
                    padding: EdgeInsets.only(top: 8),
                    child: Icon(
                      Icons.fiber_manual_record_rounded,
                      size: 10,
                      color: ArmiColors.primary,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      item,
                      style: const TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.w600,
                        color: ArmiColors.textSecondary,
                        height: 1.5,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          )
          .toList(),
    );
  }

  bool _canPrompt(_RegistrationState state) {
    return state == _RegistrationState.listening ||
        state == _RegistrationState.idle ||
        state == _RegistrationState.speakingPrompt;
  }
}
