import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:speech_to_text/speech_recognition_error.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';

import '../../theme/armi_colors.dart';
import '../ai/services/armi_local_ai_service.dart';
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

// ── 대화 메시지 모델 ─────────────────────────────────────────────────────────

class _ChatMessage {
  const _ChatMessage({
    required this.text,
    required this.isUser,
    required this.id,
  });

  /// true = 사용자(좌측), false = ARMI(우측)
  final bool isUser;
  final String text;
  final int id;
}

// ── 메인 페이지 ──────────────────────────────────────────────────────────────

class ArmiVoicePage extends StatefulWidget {
  const ArmiVoicePage({super.key});

  @override
  State<ArmiVoicePage> createState() => _ArmiVoicePageState();
}

class _ArmiVoicePageState extends State<ArmiVoicePage> {
  final SpeechToText _speechToText = SpeechToText();
  final FlutterTts _flutterTts = FlutterTts();
  final ArmiLocalAiService _localAiService = ArmiLocalAiService();
  final ScrollController _scrollController = ScrollController();
  final List<_ChatMessage> _messages = [];

  ArmiVoiceStatus _status = ArmiVoiceStatus.idle;
  bool _speechAvailable = false;
  bool _hasMicPermission = false;
  bool _hasProcessedResult = false;
  double _soundLevel = 0.0;
  double _minSoundLevel = 50000.0;
  double _maxSoundLevel = -50000.0;
  String _localeId = 'ko_KR';
  String _recognizedText = '';
  int _messageIdCounter = 0;

  @override
  void initState() {
    super.initState();
    unawaited(_initializeVoiceFeatures());
  }

  @override
  void dispose() {
    unawaited(_speechToText.stop());
    unawaited(_flutterTts.stop());
    _localAiService.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  // ── 초기화 ────────────────────────────────────────────────────────────────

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
      });
    } catch (error) {
      debugPrint('Microphone permission error: $error');
      if (!mounted) return;
      setState(() => _hasMicPermission = false);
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

      if (available) {
        await _resolveListeningLocale();
      }

      if (!mounted) return;
      setState(() => _speechAvailable = available);
    } catch (error) {
      debugPrint('Speech initialize error: $error');
      if (!mounted) return;
      setState(() => _speechAvailable = false);
    }
  }

  Future<void> _resolveListeningLocale() async {
    try {
      final locales = await _speechToText.locales();

      LocaleName? selected;
      for (final locale in locales) {
        final id = locale.localeId.toLowerCase();
        if (id == 'ko_kr' || id == 'ko-kr') {
          selected = locale;
          break;
        }
      }

      selected ??= locales.cast<LocaleName?>().firstWhere(
            (locale) =>
                locale != null && locale.localeId.toLowerCase().startsWith('ko'),
            orElse: () => null,
          );

      selected ??= await _speechToText.systemLocale();

      if (selected != null) {
        _localeId = selected.localeId;
      }
    } catch (error) {
      debugPrint('Speech locale resolve error: $error');
      _localeId = 'ko_KR';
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
        setState(() => _status = ArmiVoiceStatus.speaking);
      });

      _flutterTts.setCompletionHandler(() {
        if (!mounted) return;
        setState(() => _status = ArmiVoiceStatus.idle);
      });

      _flutterTts.setCancelHandler(() {
        if (!mounted) return;
        setState(() => _status = ArmiVoiceStatus.idle);
      });

      _flutterTts.setErrorHandler((message) {
        debugPrint('TTS error: $message');
        if (!mounted) return;
        setState(() => _status = ArmiVoiceStatus.idle);
      });
    } catch (error) {
      debugPrint('TTS initialize error: $error');
    }
  }

  // ── 음성 제어 ─────────────────────────────────────────────────────────────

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
    } catch (error) {
      debugPrint('Speech listen error: $error');
      if (!mounted) return;
      setState(() => _status = ArmiVoiceStatus.idle);
    }
  }

  Future<void> _stopListening() async {
    try {
      await _speechToText.stop();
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
      _soundLevel = 0.0;
    });
  }

  // ── 이벤트 핸들러 ─────────────────────────────────────────────────────────

  void _handleSpeechStatus(String status) {
    debugPrint('Speech status: $status');
    if (!mounted) return;

    if (status == 'listening') {
      setState(() => _status = ArmiVoiceStatus.listening);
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
          _soundLevel = 0.0;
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
        _soundLevel = 0.0;
      });
      return;
    }

    setState(() {
      _status = ArmiVoiceStatus.idle;
      _soundLevel = 0.0;
    });
  }

  void _handleSoundLevelChange(double level) {
    if (!mounted) return;

    _minSoundLevel = _minSoundLevel > level ? level : _minSoundLevel;
    _maxSoundLevel = _maxSoundLevel < level ? level : _maxSoundLevel;

    final range = (_maxSoundLevel - _minSoundLevel).abs();
    final normalized =
        range < 1 ? 0.0 : ((level - _minSoundLevel) / range).clamp(0.0, 1.0);

    setState(() => _soundLevel = normalized);
  }

  void _handleSpeechResult(SpeechRecognitionResult result) {
    debugPrint(
      'Speech result: "${result.recognizedWords}" / final=${result.finalResult}',
    );
    if (!mounted) return;

    setState(() => _recognizedText = result.recognizedWords);

    if (result.finalResult && result.recognizedWords.trim().isNotEmpty) {
      unawaited(_processRecognizedText(result.recognizedWords));
    }
  }

  Future<void> _processRecognizedText(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty || _hasProcessedResult) return;

    _hasProcessedResult = true;
    final response = await _buildReply(trimmed);

    if (!mounted) return;
    setState(() {
      _status = ArmiVoiceStatus.idle;
      _soundLevel = 0.0;
    });

    _addMessage(trimmed, isUser: true);
    await Future.delayed(const Duration(milliseconds: 320));
    _addMessage(response, isUser: false);

    await _speakResponse(response);
  }

  Future<String> _buildReply(String text) async {
    final analysis = await _localAiService.analyzePatientRequest(text);
    return analysis.replyText;
  }

  Future<void> _speakResponse(String text) async {
    try {
      await _flutterTts.stop();
      await _flutterTts.speak(text);
    } catch (error) {
      debugPrint('Speak error: $error');
      if (!mounted) return;
      setState(() => _status = ArmiVoiceStatus.idle);
    }
  }

  // ── 대화 메시지 추가 ──────────────────────────────────────────────────────

  void _addMessage(String text, {required bool isUser}) {
    if (!mounted) return;
    setState(() {
      _messages.add(_ChatMessage(
        text: text,
        isUser: isUser,
        id: _messageIdCounter++,
      ));
    });
    // 새 메시지 등장 후 맨 아래로 스크롤
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 320),
          curve: Curves.easeOut,
        );
      }
    });
  }

  // ── getter ────────────────────────────────────────────────────────────────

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

  // ── build ─────────────────────────────────────────────────────────────────

  @override
  Widget build(BuildContext context) {
    final media = MediaQuery.sizeOf(context);
    final h = media.height;
    final hasMessages = _messages.isNotEmpty;

    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: AnimatedSwitcher(
          duration: const Duration(milliseconds: 480),
          switchInCurve: Curves.easeOutCubic,
          switchOutCurve: Curves.easeInCubic,
          transitionBuilder: (child, anim) => FadeTransition(
            opacity: anim,
            child: child,
          ),
          child: hasMessages
              ? _ConversationLayout(
                  key: const ValueKey('conversation'),
                  messages: _messages,
                  scrollController: _scrollController,
                  coreState: _coreState,
                  status: _status,
                  soundLevel: _soundLevel,
                  screenHeight: h,
                  onMicTap: _status == ArmiVoiceStatus.listening
                      ? _stopListening
                      : _startListening,
                )
              : _IdleLayout(
                  key: const ValueKey('idle'),
                  coreState: _coreState,
                  screenHeight: h,
                ),
        ),
      ),
    );
  }
}

// ── 대기 레이아웃 (메시지 없음) ──────────────────────────────────────────────

class _IdleLayout extends StatelessWidget {
  const _IdleLayout({
    super.key,
    required this.coreState,
    required this.screenHeight,
  });

  final AssistantUiState coreState;
  final double screenHeight;

  @override
  Widget build(BuildContext context) {
    final robotSize = screenHeight * 0.72;

    return Center(
      child: SizedBox(
        width: robotSize,
        height: robotSize,
        child: AdaptiveAiCore(state: coreState, size: robotSize),
      ),
    );
  }
}

// ── 대화 레이아웃 (메시지 있음) ───────────────────────────────────────────────

class _ConversationLayout extends StatelessWidget {
  const _ConversationLayout({
    super.key,
    required this.messages,
    required this.scrollController,
    required this.coreState,
    required this.status,
    required this.soundLevel,
    required this.screenHeight,
    required this.onMicTap,
  });

  final List<_ChatMessage> messages;
  final ScrollController scrollController;
  final AssistantUiState coreState;
  final ArmiVoiceStatus status;
  final double soundLevel;
  final double screenHeight;
  final VoidCallback onMicTap;

  @override
  Widget build(BuildContext context) {
    final h = screenHeight;
    final robotSize = h * 0.46;
    final micSize = h * 0.095;
    final isListening = status == ArmiVoiceStatus.listening;
    final isCompact = MediaQuery.sizeOf(context).width < 900;

    if (isCompact) {
      return Column(
        children: [
          SizedBox(
            height: h * 0.32,
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Stack(
                  alignment: Alignment.center,
                  children: [
                    AnimatedContainer(
                      duration: const Duration(milliseconds: 120),
                      curve: Curves.easeOutCubic,
                      width: robotSize * (0.76 + soundLevel * 0.18),
                      height: robotSize * (0.76 + soundLevel * 0.18),
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: isListening
                            ? ArmiColors.primaryTint
                            : Colors.transparent,
                        boxShadow: isListening
                            ? [
                                BoxShadow(
                                  color: ArmiColors.primary.withValues(
                                    alpha: 0.14 + soundLevel * 0.24,
                                  ),
                                  blurRadius: 32 + soundLevel * 40,
                                  spreadRadius: 4 + soundLevel * 8,
                                ),
                              ]
                            : null,
                      ),
                    ),
                    Transform.scale(
                      scale: isListening ? (1.0 + soundLevel * 0.05) : 1.0,
                      child: SizedBox(
                        width: robotSize,
                        height: robotSize,
                        child: AdaptiveAiCore(
                          state: coreState,
                          size: robotSize,
                        ),
                      ),
                    ),
                  ],
                ),
                SizedBox(height: h * 0.016),
                GestureDetector(
                  onTap: onMicTap,
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 250),
                    curve: Curves.easeOutCubic,
                    width: micSize,
                    height: micSize,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: isListening
                          ? ArmiColors.primary
                          : ArmiColors.primaryTint,
                      boxShadow: [
                        BoxShadow(
                          color: ArmiColors.primary.withValues(
                            alpha: isListening ? 0.38 : 0.12,
                          ),
                          blurRadius: isListening ? 28 : 14,
                          spreadRadius: isListening ? 6 : 2,
                        ),
                      ],
                    ),
                    child: Icon(
                      isListening ? Icons.stop_rounded : Icons.mic_rounded,
                      size: micSize * 0.44,
                      color:
                          isListening ? Colors.white : ArmiColors.primary,
                    ),
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: ListView.builder(
              controller: scrollController,
              padding: EdgeInsets.fromLTRB(
                h * 0.024,
                h * 0.018,
                h * 0.024,
                h * 0.024,
              ),
              itemCount: messages.length,
              itemBuilder: (context, index) => Padding(
                padding: EdgeInsets.only(bottom: h * 0.018),
                child: _ChatBubble(
                  key: ValueKey(messages[index].id),
                  message: messages[index],
                  screenHeight: h,
                ),
              ),
            ),
          ),
        ],
      );
    }

    return Row(
      children: [
        // ── 좌측: 대화 버블 리스트 ──────────────────────────────────────
        Expanded(
          flex: 56,
          child: ListView.builder(
            controller: scrollController,
            padding: EdgeInsets.fromLTRB(
              h * 0.038,
              h * 0.042,
              h * 0.020,
              h * 0.042,
            ),
            itemCount: messages.length,
            itemBuilder: (context, index) => Padding(
              padding: EdgeInsets.only(bottom: h * 0.022),
              child: _ChatBubble(
                key: ValueKey(messages[index].id),
                message: messages[index],
                screenHeight: h,
              ),
            ),
          ),
        ),

        // ── 우측: 캐릭터 + 마이크 버튼 ──────────────────────────────────
        Expanded(
          flex: 44,
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              // 사운드 레벨 pulse ring
              Stack(
                alignment: Alignment.center,
                children: [
                  // 외곽 glow ring (듣는 중에만)
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 120),
                    curve: Curves.easeOutCubic,
                    width: robotSize * (0.76 + soundLevel * 0.18),
                    height: robotSize * (0.76 + soundLevel * 0.18),
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: isListening
                          ? ArmiColors.primaryTint
                          : Colors.transparent,
                      boxShadow: isListening
                          ? [
                              BoxShadow(
                                color: ArmiColors.primary.withValues(
                                  alpha: 0.14 + soundLevel * 0.24,
                                ),
                                blurRadius: 32 + soundLevel * 40,
                                spreadRadius: 4 + soundLevel * 8,
                              ),
                            ]
                          : null,
                    ),
                  ),
                  // 캐릭터
                  Transform.scale(
                    scale: isListening ? (1.0 + soundLevel * 0.05) : 1.0,
                    child: SizedBox(
                      width: robotSize,
                      height: robotSize,
                      child: AdaptiveAiCore(
                        state: coreState,
                        size: robotSize,
                      ),
                    ),
                  ),
                ],
              ),
              SizedBox(height: h * 0.028),

              // 마이크 버튼
              GestureDetector(
                onTap: onMicTap,
                child: AnimatedContainer(
                  duration: const Duration(milliseconds: 250),
                  curve: Curves.easeOutCubic,
                  width: micSize,
                  height: micSize,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: isListening
                        ? ArmiColors.primary
                        : ArmiColors.primaryTint,
                    boxShadow: [
                      BoxShadow(
                        color: ArmiColors.primary.withValues(
                          alpha: isListening ? 0.38 : 0.12,
                        ),
                        blurRadius: isListening ? 28 : 14,
                        spreadRadius: isListening ? 6 : 2,
                      ),
                    ],
                  ),
                  child: Icon(
                    isListening ? Icons.stop_rounded : Icons.mic_rounded,
                    size: micSize * 0.44,
                    color: isListening ? Colors.white : ArmiColors.primary,
                  ),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

// ── 대화 버블 위젯 ───────────────────────────────────────────────────────────

class _ChatBubble extends StatefulWidget {
  const _ChatBubble({
    super.key,
    required this.message,
    required this.screenHeight,
  });

  final _ChatMessage message;
  final double screenHeight;

  @override
  State<_ChatBubble> createState() => _ChatBubbleState();
}

class _ChatBubbleState extends State<_ChatBubble>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;
  late final Animation<Offset> _slideAnim;
  late final Animation<double> _fadeAnim;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 380),
    );

    final isUser = widget.message.isUser;
    _slideAnim = Tween<Offset>(
      begin: Offset(isUser ? -0.25 : 0.25, 0.08),
      end: Offset.zero,
    ).animate(CurvedAnimation(parent: _ctrl, curve: Curves.easeOutCubic));

    _fadeAnim = CurvedAnimation(
      parent: _ctrl,
      curve: const Interval(0.0, 0.65, curve: Curves.easeOut),
    );

    _ctrl.forward();
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final h = widget.screenHeight;
    final isUser = widget.message.isUser;
    final textSize = (h * 0.026).clamp(14.0, 22.0);
    final labelSize = (h * 0.018).clamp(10.0, 15.0);
    final hPad = (h * 0.030).clamp(14.0, 28.0);
    final vPad = (h * 0.022).clamp(10.0, 20.0);
    final radius = (h * 0.030).clamp(14.0, 26.0);

    return FadeTransition(
      opacity: _fadeAnim,
      child: SlideTransition(
        position: _slideAnim,
        child: Align(
          alignment:
              isUser ? Alignment.centerLeft : Alignment.centerRight,
          child: Column(
            crossAxisAlignment: isUser
                ? CrossAxisAlignment.start
                : CrossAxisAlignment.end,
            mainAxisSize: MainAxisSize.min,
            children: [
              // 발신자 라벨
              Padding(
                padding: EdgeInsets.only(
                  left: isUser ? hPad * 0.3 : 0,
                  right: isUser ? 0 : hPad * 0.3,
                  bottom: 5,
                ),
                child: Text(
                  isUser ? '사용자' : 'ARMI',
                  style: TextStyle(
                    fontSize: labelSize,
                    fontWeight: FontWeight.w700,
                    color: isUser
                        ? ArmiColors.textMuted
                        : ArmiColors.primaryDeep,
                    letterSpacing: -0.2,
                  ),
                ),
              ),
              // 버블 본체
              Container(
                constraints: BoxConstraints(
                  maxWidth: MediaQuery.sizeOf(context).width * 0.30,
                ),
                padding: EdgeInsets.symmetric(
                  horizontal: hPad,
                  vertical: vPad,
                ),
                decoration: BoxDecoration(
                  color: isUser ? ArmiColors.surfaceSoft : ArmiColors.primaryTint,
                  borderRadius: BorderRadius.only(
                    topLeft: Radius.circular(radius),
                    topRight: Radius.circular(radius),
                    bottomLeft: Radius.circular(isUser ? radius * 0.3 : radius),
                    bottomRight: Radius.circular(isUser ? radius : radius * 0.3),
                  ),
                  border: Border.all(
                    color: isUser
                        ? ArmiColors.border.withValues(alpha: 0.45)
                        : ArmiColors.primary.withValues(alpha: 0.18),
                    width: 1.2,
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: ArmiColors.shadow.withValues(alpha: 0.05),
                      blurRadius: 12,
                      offset: const Offset(0, 4),
                    ),
                  ],
                ),
                child: Text(
                  widget.message.text,
                  style: TextStyle(
                    fontSize: textSize,
                    fontWeight: FontWeight.w600,
                    color: ArmiColors.textPrimary,
                    height: 1.45,
                    letterSpacing: -0.3,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
