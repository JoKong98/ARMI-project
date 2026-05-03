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

class ArmiVoicePage extends StatefulWidget {
  const ArmiVoicePage({
    super.key,
    this.startWithTextInput = false,
  });

  final bool startWithTextInput;

  @override
  State<ArmiVoicePage> createState() => _ArmiVoicePageState();
}

class _ArmiVoicePageState extends State<ArmiVoicePage> {
  final SpeechToText _speechToText = SpeechToText();
  final FlutterTts _flutterTts = FlutterTts();
  final ArmiLocalAiService _localAiService = ArmiLocalAiService();
  final ScrollController _scrollController = ScrollController();
  final TextEditingController _textController = TextEditingController();
  final FocusNode _textFocusNode = FocusNode();
  final List<_ChatMessage> _messages = <_ChatMessage>[];

  bool _speechAvailable = false;
  bool _hasMicPermission = false;
  bool _hasProcessedResult = false;
  bool _isListening = false;
  bool _isProcessing = false;
  bool _isSpeaking = false;
  bool _showTextComposer = false;

  double _soundLevel = 0.0;
  double _minSoundLevel = 50000.0;
  double _maxSoundLevel = -50000.0;
  String _localeId = 'ko_KR';
  String _recognizedText = '';
  int _messageIdCounter = 0;
  AssistantUiState _assistantState = AssistantUiState.idle;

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
    _textController.dispose();
    _textFocusNode.dispose();
    super.dispose();
  }

  Future<void> _initializeVoiceFeatures() async {
    await _requestMicrophonePermission();
    await _initializeSpeechToText();
    await _initializeTts();

    if (!mounted) return;

    if (widget.startWithTextInput) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        unawaited(_openInitialTextComposer());
      });
      return;
    }

    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      unawaited(_startListening());
    });
  }

  Future<void> _openInitialTextComposer() async {
    await Future<void>.delayed(const Duration(milliseconds: 140));
    if (!mounted) return;
    setState(() => _showTextComposer = true);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _textFocusNode.requestFocus();
    });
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
        setState(() {
          _isSpeaking = true;
          _assistantState = AssistantUiState.speaking;
        });
      });

      void endSpeaking() {
        if (!mounted) return;
        setState(() {
          _isSpeaking = false;
          if (!_isListening && !_isProcessing) {
            _assistantState = AssistantUiState.idle;
          }
        });
      }

      _flutterTts.setCompletionHandler(endSpeaking);
      _flutterTts.setCancelHandler(endSpeaking);
      _flutterTts.setErrorHandler((message) {
        debugPrint('TTS error: $message');
        endSpeaking();
      });
    } catch (error) {
      debugPrint('TTS initialize error: $error');
    }
  }

  Future<void> _toggleListening() async {
    if (_isListening) {
      await _stopListening();
      return;
    }
    await _startListening();
  }

  Future<void> _startListening() async {
    if (_isProcessing || _isSpeaking) return;

    if (!_hasMicPermission) {
      await _requestMicrophonePermission();
      if (!_hasMicPermission) {
        _showToast('마이크 권한이 필요합니다.');
        return;
      }
    }

    if (!_speechAvailable) {
      await _initializeSpeechToText();
      if (!_speechAvailable) {
        _showToast('음성 인식을 사용할 수 없습니다.');
        return;
      }
    }

    _textFocusNode.unfocus();

    try {
      _hasProcessedResult = false;
      await _flutterTts.stop();

      if (!mounted) return;
      setState(() {
        _isListening = true;
        _isSpeaking = false;
        _showTextComposer = false;
        _assistantState = AssistantUiState.listening;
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
      setState(() {
        _isListening = false;
        _assistantState = AssistantUiState.idle;
      });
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
      _isListening = false;
      _soundLevel = 0.0;
      if (!_isProcessing && !_isSpeaking) {
        _assistantState = AssistantUiState.idle;
      }
    });
  }

  void _handleSpeechStatus(String status) {
    debugPrint('Speech status: $status');
    if (!mounted) return;

    if (status == 'listening') {
      setState(() {
        _isListening = true;
        _assistantState = AssistantUiState.listening;
      });
      return;
    }

    if (status == 'done' || status == 'notListening') {
      if (_isListening &&
          _recognizedText.trim().isNotEmpty &&
          !_hasProcessedResult) {
        unawaited(_processRecognizedText(_recognizedText));
      } else if (_isListening && _recognizedText.trim().isEmpty) {
        setState(() {
          _isListening = false;
          _soundLevel = 0.0;
          if (!_isProcessing && !_isSpeaking) {
            _assistantState = AssistantUiState.idle;
          }
        });
      }
    }
  }

  void _handleSpeechError(SpeechRecognitionError error) {
    debugPrint('Speech error: ${error.errorMsg} / permanent=${error.permanent}');
    if (!mounted) return;

    final message = error.errorMsg;
    if ((message.contains('error_speech_timeout') ||
            message.contains('error_no_match')) &&
        _recognizedText.trim().isNotEmpty &&
        !_hasProcessedResult) {
      unawaited(_processRecognizedText(_recognizedText));
      return;
    }

    setState(() {
      _isListening = false;
      _soundLevel = 0.0;
      if (!_isProcessing && !_isSpeaking) {
        _assistantState = AssistantUiState.idle;
      }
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

  Future<void> _submitDirectInput() async {
    final text = _textController.text.trim();
    if (text.isEmpty || _isProcessing || _isSpeaking) return;

    _textController.clear();
    _textFocusNode.unfocus();
    _hasProcessedResult = true;

    setState(() {
      _showTextComposer = false;
      _isListening = false;
      _isProcessing = true;
      _soundLevel = 0.0;
      _assistantState = AssistantUiState.thinking;
    });

    _addMessage(text, isUser: true);
    final response = await _buildReply(text);
    if (!mounted) return;

    _addMessage(response, isUser: false);
    setState(() {
      _isProcessing = false;
      _assistantState = AssistantUiState.jump;
    });

    await Future<void>.delayed(const Duration(milliseconds: 750));
    if (!mounted) return;
    await _speakResponse(response);
  }

  Future<void> _processRecognizedText(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty || _hasProcessedResult) return;

    _hasProcessedResult = true;

    if (mounted) {
      setState(() {
        _isListening = false;
        _isProcessing = true;
        _soundLevel = 0.0;
        _assistantState = AssistantUiState.thinking;
      });
    }

    _addMessage(trimmed, isUser: true);

    final response = await _buildReply(trimmed);
    if (!mounted) return;

    _addMessage(response, isUser: false);
    setState(() {
      _isProcessing = false;
      _assistantState = AssistantUiState.jump;
    });

    await Future<void>.delayed(const Duration(milliseconds: 750));
    if (!mounted) return;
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
      setState(() {
        _isSpeaking = false;
        if (!_isListening && !_isProcessing) {
          _assistantState = AssistantUiState.idle;
        }
      });
    }
  }

  void _addMessage(String text, {required bool isUser}) {
    if (!mounted) return;
    setState(() {
      _messages.add(
        _ChatMessage(
          id: _messageIdCounter++,
          text: text,
          isUser: isUser,
          createdAt: DateTime.now(),
        ),
      );
    });

    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 280),
          curve: Curves.easeOut,
        );
      }
    });
  }

  void _openTextComposer() {
    if (_isProcessing || _isSpeaking) return;
    if (_showTextComposer) {
      _textFocusNode.requestFocus();
      return;
    }
    setState(() {
      _showTextComposer = true;
      _isListening = false;
      _soundLevel = 0.0;
      if (!_isProcessing && !_isSpeaking) {
        _assistantState = AssistantUiState.idle;
      }
    });
    unawaited(_speechToText.stop());
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _textFocusNode.requestFocus();
    });
  }

  Future<void> _goHome() async {
    _textFocusNode.unfocus();
    try {
      await _speechToText.stop();
    } catch (_) {}
    try {
      await _flutterTts.stop();
    } catch (_) {}
    if (!mounted) return;
    Navigator.of(context).pop();
  }

  void _showToast(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        behavior: SnackBarBehavior.floating,
      ),
    );
  }

  Future<void> _showNurseCallToast() async {
    _showToast('');
  }

  @override
  Widget build(BuildContext context) {
    final size = MediaQuery.sizeOf(context);
    final width = size.width;
    final compact = width < 900;
    final primaryActionLabelSize = compact ? 20.0 : 25.0;
    final topPadding = compact ? 18.0 : 24.0;
    final characterSize = compact
        ? (size.height * 0.52).clamp(260.0, 400.0)
        : (size.height * 0.62).clamp(380.0, 560.0);
    final stageSize = characterSize * 1.05;

    return Scaffold(
      backgroundColor: ArmiColors.pageBackground,
      body: SafeArea(
        child: Padding(
          padding: EdgeInsets.fromLTRB(20, topPadding, 20, 20),
          child: Container(
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(compact ? 26 : 34),
            ),
            padding: EdgeInsets.all(compact ? 18 : 28),
            child: Column(
              children: [
                _Header(
                  compact: compact,
                  onHomeTap: () => Navigator.of(context).pop(),
                  onNurseCallTap: _showNurseCallToast,
                ),
                SizedBox(height: compact ? 14 : 20),
                Expanded(
                  child: Stack(
                    children: [
                      Positioned.fill(
                        child: _ConversationList(
                          messages: _messages,
                          scrollController: _scrollController,
                          compact: compact,
                        ),
                      ),
                      Align(
                        alignment: Alignment.center,
                        child: GestureDetector(
                          onTap: _toggleListening,
                          child: _CharacterStage(
                            compact: compact,
                            assistantState: _assistantState,
                            characterSize: characterSize,
                            stageSize: stageSize,
                            soundLevel: _soundLevel,
                            isListening: _isListening,
                            isProcessing: _isProcessing,
                            isSpeaking: _isSpeaking,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                SizedBox(height: compact ? 12 : 20),
                const SizedBox.shrink(),
                AnimatedSize(
                  duration: const Duration(milliseconds: 220),
                  curve: Curves.easeOutCubic,
                  child: _showTextComposer
                        ? Padding(
                            padding: EdgeInsets.only(top: compact ? 14 : 18),
                            child: AnimatedSlide(
                              duration: const Duration(milliseconds: 320),
                              curve: Curves.easeOutCubic,
                              offset: _showTextComposer
                                  ? Offset.zero
                                  : const Offset(0, 0.16),
                              child: AnimatedOpacity(
                                duration: const Duration(milliseconds: 220),
                                opacity: _showTextComposer ? 1 : 0,
                                child: _InlineComposer(
                                  compact: compact,
                                  controller: _textController,
                                  focusNode: _textFocusNode,
                                  onCancel: _goHome,
                                  onSubmit: _submitDirectInput,
                                ),
                              ),
                            ),
                          )
                      : const SizedBox.shrink(),
                ),
                SizedBox(height: compact ? 14 : 18),
                AnimatedSlide(
                  duration: const Duration(milliseconds: 320),
                  curve: Curves.easeOutCubic,
                  offset: _showTextComposer ? const Offset(0, 0.42) : Offset.zero,
                  child: AnimatedOpacity(
                    duration: const Duration(milliseconds: 220),
                    opacity: _showTextComposer ? 0 : 1,
                    child: IgnorePointer(
                      ignoring: _showTextComposer,
                      child: Row(
                        children: [
                          Expanded(
                            child: SizedBox(
                              height: compact ? 86 : 96,
                              child: ElevatedButton.icon(
                                onPressed: _openTextComposer,
                                icon: Icon(
                                  Icons.keyboard_alt_outlined,
                                  size: compact ? 28 : 34,
                                ),
                                label: Text(
                                  '직접 입력',
                                  style: TextStyle(
                                    fontSize: primaryActionLabelSize,
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                                style: ElevatedButton.styleFrom(
                                  backgroundColor: ArmiColors.primary,
                                  foregroundColor: Colors.white,
                                  shape: RoundedRectangleBorder(
                                    borderRadius: BorderRadius.circular(999),
                                  ),
                                ),
                              ),
                            ),
                          ),
                          SizedBox(width: compact ? 12 : 16),
                          Expanded(
                            child: SizedBox(
                              height: compact ? 86 : 96,
                              child: OutlinedButton.icon(
                                onPressed: _goHome,
                                icon: Icon(
                                  Icons.home_outlined,
                                  size: compact ? 28 : 34,
                                ),
                                label: Text(
                                  '홈',
                                  style: TextStyle(
                                    fontSize: primaryActionLabelSize,
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                                style: OutlinedButton.styleFrom(
                                  foregroundColor: ArmiColors.primaryDeep,
                                  side: const BorderSide(
                                    color: ArmiColors.border,
                                    width: 1.6,
                                  ),
                                  shape: RoundedRectangleBorder(
                                    borderRadius: BorderRadius.circular(999),
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

}

class _Header extends StatelessWidget {
  const _Header({
    required this.compact,
    required this.onHomeTap,
    required this.onNurseCallTap,
  });

  final bool compact;
  final VoidCallback onHomeTap;
  final VoidCallback onNurseCallTap;

  @override
  Widget build(BuildContext context) {
    final title = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          '',
          style: TextStyle(
            fontSize: compact ? 17 : 24,
            fontWeight: FontWeight.w800,
            color: ArmiColors.textPrimary,
          ),
        ),
        const SizedBox(height: 4),
        Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 8,
              height: 8,
              decoration: const BoxDecoration(
                color: ArmiColors.primary,
                shape: BoxShape.circle,
              ),
            ),
            const SizedBox(width: 6),
            Text(
              '',
              style: TextStyle(
                fontSize: compact ? 12 : 14,
                fontWeight: FontWeight.w600,
                color: ArmiColors.textSecondary,
              ),
            ),
          ],
        ),
      ],
    );

    final nurseButton = GestureDetector(
      onTap: onNurseCallTap,
      child: Container(
        padding: EdgeInsets.symmetric(
          horizontal: compact ? 16 : 22,
          vertical: compact ? 12 : 16,
        ),
        decoration: BoxDecoration(
          color: ArmiColors.nurseCall,
          borderRadius: BorderRadius.circular(999),
          boxShadow: [
            BoxShadow(
              color: ArmiColors.nurseCall.withValues(alpha: 0.24),
              blurRadius: 18,
              offset: const Offset(0, 6),
            ),
          ],
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(
              Icons.notifications_active_rounded,
              color: Colors.white,
            ),
          ],
        ),
      ),
    );

    if (compact) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          title,
          const SizedBox(height: 12),
          Align(
            alignment: Alignment.centerRight,
            child: nurseButton,
          ),
        ],
      );
    }

    return Row(
      children: [
        title,
        const Spacer(),
        nurseButton,
      ],
    );
  }
}

class _ConversationList extends StatelessWidget {
  const _ConversationList({
    required this.messages,
    required this.scrollController,
    required this.compact,
  });

  final List<_ChatMessage> messages;
  final ScrollController scrollController;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    if (messages.isEmpty) {
      return Center(
        child: Padding(
          padding: EdgeInsets.symmetric(horizontal: compact ? 24 : 40),
          child: const SizedBox.shrink(),
        ),
      );
    }

    return ListView.builder(
      controller: scrollController,
      padding: EdgeInsets.fromLTRB(
        compact ? 4 : 20,
        compact ? 8 : 20,
        compact ? 4 : 20,
        compact ? 8 : 20,
      ),
      itemCount: messages.length,
      itemBuilder: (context, index) {
        final message = messages[index];
        return Padding(
          padding: EdgeInsets.only(bottom: compact ? 12 : 16),
          child: _ChatBubble(message: message, compact: compact),
        );
      },
    );
  }
}

class _CharacterStage extends StatelessWidget {
  const _CharacterStage({
    required this.compact,
    required this.assistantState,
    required this.characterSize,
    required this.stageSize,
    required this.soundLevel,
    required this.isListening,
    required this.isProcessing,
    required this.isSpeaking,
  });

  final bool compact;
  final AssistantUiState assistantState;
  final double characterSize;
  final double stageSize;
  final double soundLevel;
  final bool isListening;
  final bool isProcessing;
  final bool isSpeaking;

  @override
  Widget build(BuildContext context) {
    final scale = isListening
        ? 1.0 + soundLevel * 0.05
        : isProcessing
            ? 1.02
            : 1.0;

    return SizedBox(
      width: stageSize,
      height: stageSize,
      child: Stack(
        alignment: Alignment.center,
        children: [
          AnimatedScale(
            duration: const Duration(milliseconds: 180),
            scale: scale,
            child: SizedBox(
              width: characterSize,
              height: characterSize,
              child: AdaptiveAiCore(
                state: assistantState,
                size: characterSize,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _InlineComposer extends StatelessWidget {
  const _InlineComposer({
    required this.compact,
    required this.controller,
    required this.focusNode,
    required this.onCancel,
    required this.onSubmit,
  });

  final bool compact;
  final TextEditingController controller;
  final FocusNode focusNode;
  final VoidCallback onCancel;
  final VoidCallback onSubmit;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.all(compact ? 14 : 18),
      decoration: BoxDecoration(
        color: ArmiColors.surfaceSoft,
        borderRadius: BorderRadius.circular(compact ? 22 : 28),
        border: Border.all(
          color: ArmiColors.border.withValues(alpha: 0.8),
        ),
      ),
      child: Column(
        children: [
          TextField(
            controller: controller,
            focusNode: focusNode,
            keyboardType: TextInputType.multiline,
            textInputAction: TextInputAction.done,
            minLines: 3,
            maxLines: 5,
            autocorrect: false,
            enableSuggestions: true,
            style: TextStyle(
              fontSize: compact ? 19 : 22,
              fontWeight: FontWeight.w600,
              color: ArmiColors.textPrimary,
              height: 1.45,
            ),
            onSubmitted: (_) => onSubmit(),
            decoration: InputDecoration(
              hintText: '',
              hintStyle: TextStyle(
                fontSize: compact ? 18 : 20,
                fontWeight: FontWeight.w500,
                color: ArmiColors.textMuted,
              ),
              filled: true,
              fillColor: Colors.white,
              contentPadding: const EdgeInsets.all(18),
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(22),
                borderSide: BorderSide.none,
              ),
            ),
          ),
          SizedBox(height: compact ? 12 : 16),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: onCancel,
                  style: OutlinedButton.styleFrom(
                    minimumSize: const Size.fromHeight(56),
                    foregroundColor: ArmiColors.primaryDeep,
                    side: const BorderSide(color: ArmiColors.border),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(999),
                    ),
                  ),
                  child: Text(
                    '홈',
                    style: TextStyle(
                      fontSize: compact ? 20 : 25,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: ElevatedButton.icon(
                  onPressed: onSubmit,
                  icon: const Icon(Icons.send_rounded),
                  label: Text(
                    '전달하기',
                    style: TextStyle(
                      fontSize: compact ? 20 : 25,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  style: ElevatedButton.styleFrom(
                    minimumSize: const Size.fromHeight(56),
                    backgroundColor: ArmiColors.primary,
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(999),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _ChatBubble extends StatelessWidget {
  const _ChatBubble({
    required this.message,
    required this.compact,
  });

  final _ChatMessage message;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final alignRight = message.isUser;
    final maxWidth = MediaQuery.sizeOf(context).width * (compact ? 0.58 : 0.34);
    final textSize = compact ? 18.0 : 22.0;
    final metaSize = compact ? 12.0 : 14.0;

    return Align(
      alignment: alignRight ? Alignment.centerRight : Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: maxWidth),
        child: Column(
          crossAxisAlignment:
              alignRight ? CrossAxisAlignment.end : CrossAxisAlignment.start,
          children: [
            Text(
              _formatMeta(message),
              style: TextStyle(
                fontSize: metaSize,
                fontWeight: FontWeight.w600,
                color: ArmiColors.textMuted,
              ),
            ),
            const SizedBox(height: 6),
            Container(
              padding: EdgeInsets.symmetric(
                horizontal: compact ? 18 : 24,
                vertical: compact ? 16 : 20,
              ),
              decoration: BoxDecoration(
                color: alignRight ? ArmiColors.primaryTint : Colors.white,
                borderRadius: BorderRadius.circular(compact ? 22 : 28),
                border: Border.all(
                  color: alignRight
                      ? ArmiColors.primary.withValues(alpha: 0.12)
                      : ArmiColors.border.withValues(alpha: 0.8),
                ),
                boxShadow: [
                  BoxShadow(
                    color: ArmiColors.shadow.withValues(alpha: 0.05),
                    blurRadius: 16,
                    offset: const Offset(0, 6),
                  ),
                ],
              ),
              child: Text(
                message.text,
                style: TextStyle(
                  fontSize: textSize,
                  fontWeight: FontWeight.w700,
                  color: ArmiColors.textPrimary,
                  height: 1.4,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  String _formatMeta(_ChatMessage message) {
    final hour = message.createdAt.hour >= 12
        ? (message.createdAt.hour == 12 ? 12 : message.createdAt.hour - 12)
        : (message.createdAt.hour == 0 ? 12 : message.createdAt.hour);
    final minute = message.createdAt.minute.toString().padLeft(2, '0');
    return '$hour:$minute';
  }
}

class _ChatMessage {
  const _ChatMessage({
    required this.id,
    required this.text,
    required this.isUser,
    required this.createdAt,
  });

  final int id;
  final String text;
  final bool isUser;
  final DateTime createdAt;
}
