import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:speech_to_text/speech_recognition_error.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';

import '../../theme/armi_colors.dart';
import '../home/models/assistant_ui_state.dart';
import '../home/widgets/adaptive_ai_core.dart';

enum ArmiVoiceStatus {
  idle,
  listening,
  speaking,
}

/// 추후 Spring Boot API 호출로 교체 예정.
/// 현재는 Flutter 내부 STT/TTS 테스트 단계에서만 사용하는 임시 응답 로직이다.
///
/// 확장 포인트:
/// - 추후 외부 STT/TTS API 연동
/// - 웨이크워드 감지
/// - 화자 검증
/// - WebSocket 상태 수신
String createTemporaryResponse(String text) {
  final normalized = text.trim().replaceAll(' ', '');

  if (normalized.contains('물')) {
    return '네, 물을 가져다드릴게요.';
  }
  if (normalized.contains('핸드폰') || normalized.contains('휴대폰')) {
    return '네, 핸드폰을 가져다드릴게요.';
  }
  if (normalized.contains('티슈') || normalized.contains('휴지')) {
    return '네, 티슈를 가져다드릴게요.';
  }
  if (normalized.contains('간호사') || normalized.contains('도와')) {
    return '간호사를 호출할게요.';
  }
  if (normalized.contains('날씨')) {
    return '현재 날씨 정보는 서버 연결 후 알려드릴 수 있어요.';
  }
  return '네, 말씀하신 내용을 확인했어요.';
}

class ArmiVoicePage extends StatefulWidget {
  const ArmiVoicePage({super.key});

  @override
  State<ArmiVoicePage> createState() => _ArmiVoicePageState();
}

class _ArmiVoicePageState extends State<ArmiVoicePage> {
  final SpeechToText _speechToText = SpeechToText();
  final FlutterTts _flutterTts = FlutterTts();

  ArmiVoiceStatus _status = ArmiVoiceStatus.idle;
  bool _speechAvailable = false;
  bool _hasMicPermission = false;
  bool _hasProcessedResult = false;
  double _soundLevel = 0.0;
  double _minSoundLevel = 50000.0;
  double _maxSoundLevel = -50000.0;
  String _localeId = 'ko_KR';
  String _localeLabel = 'ko_KR';

  String _recognizedText = '';
  String _responseText = '버튼을 누른 뒤 천천히 말씀해 주세요.';
  String _helperText = '마이크 권한과 음성 기능을 확인하고 있어요.';

  @override
  void initState() {
    super.initState();
    unawaited(_initializeVoiceFeatures());
  }

  @override
  void dispose() {
    unawaited(_speechToText.stop());
    unawaited(_flutterTts.stop());
    super.dispose();
  }

  Future<void> _initializeVoiceFeatures() async {
    await _requestMicrophonePermission();
    await _initializeSpeechToText();
    await _initializeTts();
  }

  Future<void> _requestMicrophonePermission() async {
    try {
      final status = await Permission.microphone.request();
      if (!mounted) return;

      setState(() {
        _hasMicPermission = status.isGranted;
        _helperText = status.isGranted
            ? '준비가 끝났어요. 버튼을 누르고 짧게 요청해 주세요.'
            : '마이크 권한이 필요합니다.';
      });
    } catch (error) {
      debugPrint('Microphone permission error: $error');
      if (!mounted) return;
      setState(() {
        _hasMicPermission = false;
        _helperText = '마이크 권한이 필요합니다.';
      });
    }
  }

  Future<void> _initializeSpeechToText() async {
    if (!_hasMicPermission) return;

    try {
      final available = await _speechToText.initialize(
        onStatus: _handleSpeechStatus,
        onError: _handleSpeechError,
        debugLogging: false,
      );
      debugPrint('Speech initialized: $available');

      if (available) {
        await _resolveListeningLocale();
      }

      if (!mounted) return;
      setState(() {
        _speechAvailable = available;
        _helperText = available
            ? '말로 요청하기를 눌러 음성 테스트를 시작해 주세요. ($_localeLabel)'
            : '기기 음성 인식 기능을 사용할 수 없습니다.';
      });
    } catch (error) {
      debugPrint('Speech initialize error: $error');
      if (!mounted) return;
      setState(() {
        _speechAvailable = false;
        _helperText = '음성 인식 초기화 중 문제가 발생했습니다.';
      });
    }
  }

  Future<void> _resolveListeningLocale() async {
    try {
      final locales = await _speechToText.locales();
      debugPrint(
        'Speech locales: ${locales.map((locale) => locale.localeId).join(', ')}',
      );

      LocaleName? selected;
      for (final locale in locales) {
        final id = locale.localeId.toLowerCase();
        if (id == 'ko_kr' || id == 'ko-kr') {
          selected = locale;
          break;
        }
      }

      selected ??= locales.cast<LocaleName?>().firstWhere(
            (locale) => locale != null && locale.localeId.toLowerCase().startsWith('ko'),
            orElse: () => null,
          );

      selected ??= await _speechToText.systemLocale();

      if (selected != null) {
        _localeId = selected.localeId;
        _localeLabel = selected.name;
      }

      debugPrint('Using speech locale: $_localeId ($_localeLabel)');
    } catch (error) {
      debugPrint('Speech locale resolve error: $error');
      _localeId = 'ko_KR';
      _localeLabel = 'ko_KR';
    }
  }

  Future<void> _initializeTts() async {
    try {
      await _flutterTts.setLanguage('ko-KR');
      await _flutterTts.setQueueMode(0);
      await _flutterTts.setSpeechRate(0.45);
      await _flutterTts.setPitch(1.0);
      await _flutterTts.setVolume(1.0);
      await _flutterTts.awaitSpeakCompletion(true);
      await _flutterTts.setAudioAttributesForNavigation();

      _flutterTts.setStartHandler(() {
        if (!mounted) return;
        setState(() {
          _status = ArmiVoiceStatus.speaking;
          _helperText = 'ARMI가 응답을 읽고 있어요.';
        });
      });

      _flutterTts.setCompletionHandler(() {
        if (!mounted) return;
        setState(() {
          _status = ArmiVoiceStatus.idle;
          _helperText = '다음 요청을 말씀해 주세요.';
        });
      });

      _flutterTts.setCancelHandler(() {
        if (!mounted) return;
        setState(() {
          _status = ArmiVoiceStatus.idle;
        });
      });

      _flutterTts.setErrorHandler((message) {
        debugPrint('TTS error: $message');
        if (!mounted) return;
        setState(() {
          _status = ArmiVoiceStatus.idle;
          _helperText = '음성 출력 중 문제가 발생했습니다.';
        });
      });
    } catch (error) {
      debugPrint('TTS initialize error: $error');
      if (!mounted) return;
      setState(() {
        _helperText = '음성 출력 초기화 중 문제가 발생했습니다.';
      });
    }
  }

  Future<void> _startListening() async {
    if (!_hasMicPermission) {
      await _requestMicrophonePermission();
      if (!_hasMicPermission) return;
    }

    if (!_speechAvailable) {
      await _initializeSpeechToText();
      if (!_speechAvailable) return;
    }

    try {
      _hasProcessedResult = false;
      await _flutterTts.stop();

      if (!mounted) return;
      setState(() {
        _status = ArmiVoiceStatus.listening;
        _recognizedText = '';
        _responseText = '듣는 중입니다. 천천히 말씀해 주세요.';
        _helperText = '예: 물 좀 줘, 핸드폰 가져다줘';
        _soundLevel = 0.0;
        _minSoundLevel = 50000.0;
        _maxSoundLevel = -50000.0;
      });

      await _speechToText.listen(
        onResult: _handleSpeechResult,
        localeId: _localeId,
        listenFor: const Duration(seconds: 15),
        pauseFor: const Duration(seconds: 4),
        onSoundLevelChange: _handleSoundLevelChange,
        listenOptions: SpeechListenOptions(
          partialResults: true,
          cancelOnError: false,
          listenMode: ListenMode.confirmation,
        ),
      );
      debugPrint('Speech listen started');
    } catch (error) {
      debugPrint('Speech listen error: $error');
      if (!mounted) return;
      setState(() {
        _status = ArmiVoiceStatus.idle;
        _helperText = '음성 인식을 시작하지 못했습니다.';
      });
    }
  }

  Future<void> _stopListening() async {
    try {
      await _speechToText.stop();
      debugPrint('Speech listen stopped by user');
    } catch (error) {
      debugPrint('Speech stop error: $error');
    }

    if (_recognizedText.trim().isNotEmpty && !_hasProcessedResult) {
      await _processRecognizedText(_recognizedText);
      return;
    }

    if (!mounted) return;
    setState(() {
      _status = ArmiVoiceStatus.idle;
      _helperText = '다시 요청하려면 버튼을 눌러 주세요.';
      _soundLevel = 0.0;
    });
  }

  Future<void> _runVoiceTest() async {
    const sampleInput = '물 좀 줘';
    if (!mounted) return;

    setState(() {
      _recognizedText = sampleInput;
      _responseText = createTemporaryResponse(sampleInput);
      _helperText = '샘플 응답을 재생합니다. 미디어 볼륨도 함께 확인해 주세요.';
    });

    await _speakResponse(_responseText);
  }

  void _handleSpeechStatus(String status) {
    debugPrint('Speech status: $status');

    if (!mounted) return;
    if (status == 'listening') {
      setState(() {
        _status = ArmiVoiceStatus.listening;
      });
      return;
    }

    if (status == 'done' || status == 'notListening') {
      if (_status == ArmiVoiceStatus.listening &&
          _recognizedText.trim().isNotEmpty &&
          !_hasProcessedResult) {
        unawaited(_processRecognizedText(_recognizedText));
      } else if (_status == ArmiVoiceStatus.listening &&
          _recognizedText.trim().isEmpty) {
        setState(() {
          _status = ArmiVoiceStatus.idle;
          _helperText = '음성이 인식되지 않았습니다. 다시 시도해 주세요.';
          _responseText = '조금 더 또렷하게 말씀해 주세요.';
        });
      }
    }
  }

  void _handleSpeechError(SpeechRecognitionError error) {
    debugPrint('Speech error: ${error.errorMsg} / permanent=${error.permanent}');
    if (!mounted) return;

    final message = error.errorMsg;
    if (message.contains('error_speech_timeout') ||
        message.contains('error_no_match')) {
      if (_recognizedText.trim().isNotEmpty && !_hasProcessedResult) {
        unawaited(_processRecognizedText(_recognizedText));
        return;
      }

      setState(() {
        _status = ArmiVoiceStatus.idle;
        _helperText = '잠시 멈춘 것으로 인식했어요. 다시 천천히 말씀해 주세요.';
        _soundLevel = 0.0;
      });
      return;
    }

    setState(() {
      _status = ArmiVoiceStatus.idle;
      _helperText = message.isEmpty
          ? '음성 인식 중 문제가 발생했습니다.'
          : message;
      _soundLevel = 0.0;
    });
  }

  void _handleSoundLevelChange(double level) {
    if (!mounted) return;

    _minSoundLevel = _minSoundLevel > level ? level : _minSoundLevel;
    _maxSoundLevel = _maxSoundLevel < level ? level : _maxSoundLevel;

    final range = (_maxSoundLevel - _minSoundLevel).abs();
    final normalized = range < 1
        ? 0.0
        : ((level - _minSoundLevel) / range).clamp(0.0, 1.0);

    setState(() {
      _soundLevel = normalized;
    });
  }

  void _handleSpeechResult(SpeechRecognitionResult result) {
    debugPrint(
      'Speech result: "${result.recognizedWords}" / final=${result.finalResult}',
    );
    if (!mounted) return;

    setState(() {
      _recognizedText = result.recognizedWords;
    });

    if (result.finalResult && result.recognizedWords.trim().isNotEmpty) {
      unawaited(_processRecognizedText(result.recognizedWords));
    }
  }

  Future<void> _processRecognizedText(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty || _hasProcessedResult) return;

    _hasProcessedResult = true;
    final response = createTemporaryResponse(trimmed);

    if (!mounted) return;
      setState(() {
        _status = ArmiVoiceStatus.idle;
        _recognizedText = trimmed;
        _responseText = response;
        _helperText = '인식된 내용을 바탕으로 응답을 준비했어요.';
        _soundLevel = 0.0;
      });

    await _speakResponse(response);
  }

  Future<void> _speakResponse(String text) async {
    try {
      await _flutterTts.stop();
      await _flutterTts.speak(text);
    } catch (error) {
      debugPrint('Speak error: $error');
      if (!mounted) return;
      setState(() {
        _status = ArmiVoiceStatus.idle;
        _helperText = '음성 출력 중 문제가 발생했습니다.';
        _soundLevel = 0.0;
      });
    }
  }

  AssistantUiState get _coreState {
    switch (_status) {
      case ArmiVoiceStatus.listening:
        return AssistantUiState.listening;
      case ArmiVoiceStatus.speaking:
        return AssistantUiState.speaking;
      case ArmiVoiceStatus.idle:
        return AssistantUiState.idle;
    }
  }

  String get _statusLabel {
    switch (_status) {
      case ArmiVoiceStatus.listening:
        return '듣는 중';
      case ArmiVoiceStatus.speaking:
        return '말하는 중';
      case ArmiVoiceStatus.idle:
        return '대기 중';
    }
  }

  Color get _statusColor {
    switch (_status) {
      case ArmiVoiceStatus.listening:
        return ArmiColors.primary;
      case ArmiVoiceStatus.speaking:
        return ArmiColors.clinicalTeal;
      case ArmiVoiceStatus.idle:
        return ArmiColors.textSecondary;
    }
  }

  @override
  Widget build(BuildContext context) {
    final media = MediaQuery.sizeOf(context);
    final screenHeight = media.height;
    final screenWidth = media.width;
    final outerPadding = screenWidth * 0.03;
    final headerSize = screenHeight * 0.034;
    final statusTextSize = screenHeight * 0.021;
    final titleSize = screenHeight * 0.052;
    final bodySize = screenHeight * 0.024;
    final panelTitleSize = screenHeight * 0.018;
    final buttonTextSize = screenHeight * 0.026;
    final buttonHeight = screenHeight * 0.105;
    final cardRadius = screenHeight * 0.04;

    return Scaffold(
      backgroundColor: ArmiColors.pageBackground,
      body: SafeArea(
        child: Padding(
          padding: EdgeInsets.fromLTRB(
            outerPadding,
            screenHeight * 0.028,
            outerPadding,
            screenHeight * 0.028,
          ),
          child: Column(
            children: [
              Row(
                children: [
                  Text(
                    'ARMI',
                    style: TextStyle(
                      fontSize: headerSize,
                      fontWeight: FontWeight.w800,
                      color: ArmiColors.primaryDeep,
                      letterSpacing: -0.6,
                    ),
                  ),
                  const Spacer(),
                  Container(
                    padding: EdgeInsets.symmetric(
                      horizontal: screenWidth * 0.018,
                      vertical: screenHeight * 0.010,
                    ),
                    decoration: BoxDecoration(
                      color: _statusColor.withValues(alpha: 0.10),
                      borderRadius: BorderRadius.circular(999),
                      border: Border.all(
                        color: _statusColor.withValues(alpha: 0.32),
                      ),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: 12,
                          height: 12,
                          decoration: BoxDecoration(
                            color: _statusColor,
                            shape: BoxShape.circle,
                          ),
                        ),
                        const SizedBox(width: 10),
                        Text(
                          _statusLabel,
                          style: TextStyle(
                            fontSize: statusTextSize,
                            fontWeight: FontWeight.w700,
                            color: _statusColor,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              SizedBox(height: screenHeight * 0.028),
              Expanded(
                child: Container(
                  width: double.infinity,
                  padding: EdgeInsets.all(screenWidth * 0.032),
                  decoration: BoxDecoration(
                    color: ArmiColors.surface,
                    borderRadius: BorderRadius.circular(cardRadius),
                    boxShadow: [
                      BoxShadow(
                        color: ArmiColors.shadow.withValues(alpha: 0.08),
                        blurRadius: 28,
                        offset: const Offset(0, 12),
                      ),
                    ],
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        flex: 11,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Text(
                              '무엇이 필요하세요?',
                              style: TextStyle(
                                fontSize: titleSize,
                                fontWeight: FontWeight.w800,
                                color: ArmiColors.primaryDeep,
                                letterSpacing: -1.0,
                                height: 1.06,
                              ),
                            ),
                            SizedBox(height: screenHeight * 0.018),
                            Text(
                              _helperText,
                              style: TextStyle(
                                fontSize: bodySize,
                                fontWeight: FontWeight.w500,
                                color: ArmiColors.textSecondary,
                                height: 1.45,
                              ),
                            ),
                            SizedBox(height: screenHeight * 0.026),
                            Expanded(
                              child: Column(
                                children: [
                                  Expanded(
                                    child: _ResponsePanel(
                                      title: 'ARMI 응답',
                                      text: _responseText,
                                      titleColor: ArmiColors.clinicalTeal,
                                      backgroundColor:
                                          ArmiColors.clinicalTealSoft,
                                      textColor: ArmiColors.textPrimary,
                                      titleSize: panelTitleSize,
                                      textSize: bodySize,
                                    ),
                                  ),
                                  SizedBox(height: screenHeight * 0.016),
                                  Expanded(
                                    child: _ResponsePanel(
                                      title: '인식된 사용자 음성',
                                      text: _recognizedText.isEmpty
                                          ? '아직 인식된 문장이 없습니다.'
                                          : _recognizedText,
                                      titleColor: ArmiColors.primary,
                                      backgroundColor: ArmiColors.primaryTint,
                                      textColor: ArmiColors.textPrimary,
                                      titleSize: panelTitleSize,
                                      textSize: bodySize,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                      SizedBox(width: screenWidth * 0.028),
                      Expanded(
                        flex: 8,
                        child: _CharacterStage(
                          state: _coreState,
                          screenHeight: screenHeight,
                          soundLevel: _soundLevel,
                          isListening: _status == ArmiVoiceStatus.listening,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              SizedBox(height: screenHeight * 0.022),
              Row(
                children: [
                  Expanded(
                    flex: 3,
                    child: SizedBox(
                      height: buttonHeight,
                      child: ElevatedButton.icon(
                        onPressed: _status == ArmiVoiceStatus.listening
                            ? _stopListening
                            : _startListening,
                        icon: Icon(
                          _status == ArmiVoiceStatus.listening
                              ? Icons.stop_circle_outlined
                              : Icons.mic_rounded,
                          size: buttonTextSize * 1.05,
                        ),
                        label: Text(
                          _status == ArmiVoiceStatus.listening
                              ? '그만 듣기'
                              : '말로 요청하기',
                          style: TextStyle(
                            fontSize: buttonTextSize,
                            fontWeight: FontWeight.w800,
                            letterSpacing: -0.4,
                          ),
                        ),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: ArmiColors.primary,
                          foregroundColor: Colors.white,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(buttonHeight / 2),
                          ),
                          elevation: 0,
                        ),
                      ),
                    ),
                  ),
                  SizedBox(width: screenWidth * 0.018),
                  Expanded(
                    flex: 2,
                    child: SizedBox(
                      height: buttonHeight,
                      child: OutlinedButton.icon(
                        onPressed: _runVoiceTest,
                        icon: Icon(
                          Icons.volume_up_rounded,
                          size: buttonTextSize,
                          color: ArmiColors.primaryDeep,
                        ),
                        label: Text(
                          '음성 테스트',
                          style: TextStyle(
                            fontSize: buttonTextSize * 0.9,
                            fontWeight: FontWeight.w700,
                            color: ArmiColors.primaryDeep,
                          ),
                        ),
                        style: OutlinedButton.styleFrom(
                          backgroundColor: ArmiColors.background,
                          side: BorderSide(color: ArmiColors.border, width: 2),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(buttonHeight / 2),
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _CharacterStage extends StatelessWidget {
  const _CharacterStage({
    required this.state,
    required this.screenHeight,
    required this.soundLevel,
    required this.isListening,
  });

  final AssistantUiState state;
  final double screenHeight;
  final double soundLevel;
  final bool isListening;

  @override
  Widget build(BuildContext context) {
    final stageSize = screenHeight * 0.34;
    final robotSize = screenHeight * 0.22;
    final normalizedLevel = soundLevel.clamp(0.0, 1.0);
    final pulseScale = 1.0 + (normalizedLevel * 0.12);
    final glowOpacity = isListening ? (0.18 + normalizedLevel * 0.28) : 0.10;
    final ringSize = stageSize * (0.74 + normalizedLevel * 0.18);

    return Center(
      child: SizedBox(
        width: stageSize,
        height: stageSize,
        child: Stack(
          alignment: Alignment.center,
          children: [
            AnimatedContainer(
              duration: const Duration(milliseconds: 120),
              curve: Curves.easeOutCubic,
              width: ringSize,
              height: ringSize,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: ArmiColors.primaryTint,
                boxShadow: [
                  BoxShadow(
                    color: ArmiColors.primary.withValues(alpha: glowOpacity),
                    blurRadius: 28 + normalizedLevel * 36,
                    spreadRadius: 2 + normalizedLevel * 8,
                  ),
                ],
              ),
            ),
            Transform.scale(
              scale: pulseScale,
              child: SizedBox(
                width: robotSize,
                height: robotSize,
                child: AdaptiveAiCore(
                  state: state,
                  size: robotSize,
                ),
              ),
            ),
            Positioned(
              bottom: stageSize * 0.04,
              child: _SoundLevelBars(
                width: stageSize * 0.36,
                height: stageSize * 0.12,
                level: normalizedLevel,
                active: isListening,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SoundLevelBars extends StatelessWidget {
  const _SoundLevelBars({
    required this.width,
    required this.height,
    required this.level,
    required this.active,
  });

  final double width;
  final double height;
  final double level;
  final bool active;

  @override
  Widget build(BuildContext context) {
    final barCount = 7;
    final barWidth = width / (barCount * 1.9);

    return SizedBox(
      width: width,
      height: height,
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        crossAxisAlignment: CrossAxisAlignment.end,
        children: List.generate(barCount, (index) {
          final distance = (index - (barCount - 1) / 2).abs();
          final weight = (1 - (distance / 4)).clamp(0.35, 1.0);
          final barFactor = active ? (0.28 + level * weight) : 0.18;
          final barHeight = height * barFactor;

          return Padding(
            padding: EdgeInsets.symmetric(horizontal: barWidth * 0.20),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 110),
              curve: Curves.easeOutCubic,
              width: barWidth,
              height: barHeight,
              decoration: BoxDecoration(
                color: active
                    ? ArmiColors.primary.withValues(alpha: 0.78)
                    : ArmiColors.primary.withValues(alpha: 0.28),
                borderRadius: BorderRadius.circular(barWidth),
              ),
            ),
          );
        }),
      ),
    );
  }
}

class _ResponsePanel extends StatelessWidget {
  const _ResponsePanel({
    required this.title,
    required this.text,
    required this.titleColor,
    required this.backgroundColor,
    required this.textColor,
    required this.titleSize,
    required this.textSize,
  });

  final String title;
  final String text;
  final Color titleColor;
  final Color backgroundColor;
  final Color textColor;
  final double titleSize;
  final double textSize;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 22),
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: BorderRadius.circular(26),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Text(
            title,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: titleSize,
              fontWeight: FontWeight.w700,
              color: titleColor,
            ),
          ),
          const SizedBox(height: 10),
          Expanded(
            child: SingleChildScrollView(
              physics: const BouncingScrollPhysics(),
              child: Text(
                text,
                style: TextStyle(
                  fontSize: textSize,
                  fontWeight: FontWeight.w700,
                  color: textColor,
                  height: 1.42,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
