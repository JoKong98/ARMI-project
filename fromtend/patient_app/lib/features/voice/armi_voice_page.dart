import 'dart:async';

import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';

import '../../theme/armi_colors.dart';
import '../api/armi_api_exception.dart';
import '../api/armi_tablet_session_store.dart';
import '../api/models/create_patient_request_dto.dart';
import '../api/models/mission_state_dto.dart';
import '../api/models/session_messages_dto.dart';
import '../api/repositories/spring_armi_api_repository.dart';
import '../home/models/assistant_ui_state.dart';
import '../home/widgets/adaptive_ai_core.dart';
import 'armi_voice_engine.dart';
import 'native_android_voice_engine.dart';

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
  final ArmiVoiceEngine _voiceEngine = NativeAndroidVoiceEngine();
  final SpringArmiApiRepository _springRepo = SpringArmiApiRepository();
  final ScrollController _scrollController = ScrollController();
  final TextEditingController _textController = TextEditingController();
  final FocusNode _textFocusNode = FocusNode();
  final List<_ChatMessage> _messages = <_ChatMessage>[];

  bool _hasMicPermission = false;
  bool _isListening = false;
  bool _isProcessing = false;
  bool _isSpeaking = false;
  bool _showTextComposer = false;

  double _soundLevel = 0.0;
  int _messageIdCounter = 0;
  AssistantUiState _assistantState = AssistantUiState.idle;
  String _statusTitle = '무엇이 필요하세요?';
  String _statusSubtitle = 'ARMI가 기다리고 있어요.';

  @override
  void initState() {
    super.initState();
    unawaited(_initializeVoiceFeatures());
  }

  @override
  void dispose() {
    unawaited(_voiceEngine.dispose());
    _scrollController.dispose();
    _textController.dispose();
    _textFocusNode.dispose();
    super.dispose();
  }

  Future<void> _initializeVoiceFeatures() async {
    await _requestMicrophonePermission();
    await _voiceEngine.initialize();
    if (!mounted) return;

    _updateVoiceStatus(
      avatarState: AssistantUiState.idle,
      title: '무엇이 필요하세요?',
      subtitle: 'ARMI가 기다리고 있어요.',
    );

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

  void _updateVoiceStatus({
    required AssistantUiState avatarState,
    required String title,
    String? subtitle,
  }) {
    if (!mounted) return;
    setState(() {
      _assistantState = avatarState;
      _statusTitle = title;
      _statusSubtitle = subtitle ?? '';
    });
  }

  bool _isCompletedStatus(String value) {
    final upper = value.toUpperCase();
    return upper.contains('COMPLETED') ||
        upper.contains('DONE') ||
        upper.contains('SUCCESS') ||
        upper.contains('FINISHED');
  }

  bool _isFailedStatus(String value) {
    final upper = value.toUpperCase();
    return upper.contains('FAILED') ||
        upper.contains('ERROR') ||
        upper.contains('CANCELED');
  }

  bool _isAgentUnavailable(Object error) {
    return error is ArmiApiException &&
        (error.statusCode == 503 ||
            error.code == 'AGENT_CLIENT_503_UNAVAILABLE');
  }

  String _missionDisplayMessage(MissionStateResDto missionState) {
    if (missionState.message.trim().isNotEmpty) {
      return missionState.message;
    }
    if (missionState.taskType.toUpperCase().contains('ITEM') ||
        missionState.intent.toUpperCase().contains('ITEM') ||
        (missionState.requestedTarget?.trim().isNotEmpty ?? false)) {
      return '필요한 물건을 준비하고 있어요.';
    }
    return '요청을 처리하고 있어요.';
  }

  String? _latestAssistantMessage(SessionMessagesResDto sessionMessages) {
    for (final message in sessionMessages.chatMessages.reversed) {
      final speaker = message.speaker.toUpperCase();
      if ((speaker.contains('ARMI') ||
              speaker.contains('ASSISTANT') ||
              speaker.contains('SYSTEM') ||
              speaker.contains('AI')) &&
          message.text.trim().isNotEmpty) {
        return message.text.trim();
      }
    }
    return null;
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

    _textFocusNode.unfocus();

    if (!mounted) return;
    setState(() {
      _isListening = true;
      _isSpeaking = false;
      _showTextComposer = false;
      _soundLevel = 0.0;
    });
    _updateVoiceStatus(
      avatarState: AssistantUiState.listening,
      title: '듣고 있어요.',
      subtitle: '천천히 말씀해 주세요.',
    );

    final text = await _voiceEngine.listenOnce(
      localeId: 'ko-KR',
      listenFor: const Duration(seconds: 15),
    );

    if (!mounted) return;
    setState(() {
      _isListening = false;
      _soundLevel = 0.0;
    });

    if (text != null && text.trim().isNotEmpty) {
      await _processRecognizedText(text.trim());
    } else if (mounted && !_isProcessing && !_isSpeaking) {
      _updateVoiceStatus(
        avatarState: AssistantUiState.idle,
        title: '무엇이 필요하세요?',
        subtitle: 'ARMI가 기다리고 있어요.',
      );
    }
  }

  Future<void> _stopListening() async {
    await _voiceEngine.stop();
    if (!mounted) return;
    setState(() {
      _isListening = false;
      _soundLevel = 0.0;
    });
    _updateVoiceStatus(
      avatarState: AssistantUiState.idle,
      title: '무엇이 필요하세요?',
      subtitle: 'ARMI가 기다리고 있어요.',
    );
  }

  Future<void> _submitDirectInput() async {
    final text = _textController.text.trim();
    if (text.isEmpty || _isProcessing || _isSpeaking) return;

    _textController.clear();
    _textFocusNode.unfocus();

    setState(() {
      _showTextComposer = false;
      _isListening = false;
      _isProcessing = true;
      _soundLevel = 0.0;
    });
    _updateVoiceStatus(
      avatarState: AssistantUiState.thinking,
      title: '입력한 요청을 확인하고 있어요.',
      subtitle: '잠시만 기다려 주세요.',
    );

    _addMessage(text, isUser: true);

    try {
      final created = await _springRepo.createPatientRequest(
        tabletId: ArmiTabletSessionStore.tabletId ?? '',
        request: CreatePatientRequestReqDto(
          inputType: 'TEXT',
          utterance: text,
        ),
      );
      debugPrint('[PATIENT REQUEST] created requestId=${created.requestId}');
      debugPrint('[PATIENT REQUEST] created sessionId=${created.sessionId}');
      _updateVoiceStatus(
        avatarState: AssistantUiState.yes,
        title: '요청을 전달했어요.',
        subtitle: '이제 처리 상태를 확인할게요.',
      );

      await _loadRequestFollowUps(
        createdRequestId: created.requestId,
        createdSessionId: created.sessionId,
        isVoiceRequest: false,
      );
    } catch (error) {
      debugPrint('createPatientRequest failed: $error');
      if (!mounted) return;
      if (_isAgentUnavailable(error)) {
        _updateVoiceStatus(
          avatarState: AssistantUiState.no,
          title: '요청 처리 서버가 아직 준비되지 않았어요.',
          subtitle: '잠시 후 다시 시도해 주세요.',
        );
      } else {
        _updateVoiceStatus(
          avatarState: AssistantUiState.no,
          title: '요청을 전달하지 못했어요.',
          subtitle: '잠시 후 다시 시도해 주세요.',
        );
      }
      setState(() {
        _isProcessing = false;
      });
      _showToast('요청을 전달하지 못했어요.');
      return;
    }

    if (!mounted) return;
    const response = '요청을 전달했어요.';
    _addMessage(response, isUser: false);
    setState(() {
      _isProcessing = false;
    });
    _updateVoiceStatus(
      avatarState: AssistantUiState.yes,
      title: '요청을 전달했어요.',
      subtitle: '답변드릴게요.',
    );

    await Future<void>.delayed(const Duration(milliseconds: 750));
    if (!mounted) return;
    await _speakResponse(response);
    if (!mounted) return;
    Navigator.of(context).pop();
  }

  Future<void> _processRecognizedText(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty) return;

    if (mounted) {
      setState(() {
        _isListening = false;
        _isProcessing = true;
        _soundLevel = 0.0;
      });
    }
    _updateVoiceStatus(
      avatarState: AssistantUiState.thinking,
      title: '요청을 이해했어요.',
      subtitle: '요청을 전달하고 있어요.',
    );

    _addMessage(trimmed, isUser: true);

    try {
      final created = await _springRepo.createPatientRequest(
        tabletId: ArmiTabletSessionStore.tabletId ?? '',
        request: CreatePatientRequestReqDto(
          inputType: 'VOICE',
          utterance: trimmed,
        ),
      );
      debugPrint('[PATIENT REQUEST] created requestId=${created.requestId}');
      debugPrint('[PATIENT REQUEST] created sessionId=${created.sessionId}');
      _updateVoiceStatus(
        avatarState: AssistantUiState.yes,
        title: '요청을 전달했어요.',
        subtitle: '이제 처리 상태를 확인할게요.',
      );

      await _loadRequestFollowUps(
        createdRequestId: created.requestId,
        createdSessionId: created.sessionId,
        isVoiceRequest: true,
      );
    } catch (error) {
      debugPrint('createPatientRequest failed: $error');
      if (!mounted) return;
      if (_isAgentUnavailable(error)) {
        _updateVoiceStatus(
          avatarState: AssistantUiState.no,
          title: '요청 처리 서버가 아직 준비되지 않았어요.',
          subtitle: '잠시 후 다시 시도해 주세요.',
        );
      } else {
        _updateVoiceStatus(
          avatarState: AssistantUiState.no,
          title: '요청을 전달하지 못했어요.',
          subtitle: '잠시 후 다시 시도해 주세요.',
        );
      }
      setState(() {
        _isProcessing = false;
      });
      _showToast('요청을 전달하지 못했어요.');
      return;
    }

    if (!mounted) return;
    const response = '요청을 전달했어요.';
    _addMessage(response, isUser: false);
    setState(() {
      _isProcessing = false;
    });
    _updateVoiceStatus(
      avatarState: AssistantUiState.yes,
      title: '요청을 전달했어요.',
      subtitle: '답변드릴게요.',
    );

    await Future<void>.delayed(const Duration(milliseconds: 750));
    if (!mounted) return;
    await _speakResponse(response);
    if (!mounted) return;
    Navigator.of(context).pop();
  }

  Future<void> _loadRequestFollowUps({
    required int createdRequestId,
    required int createdSessionId,
    required bool isVoiceRequest,
  }) async {
    if (createdRequestId > 0) {
      try {
        _updateVoiceStatus(
          avatarState: AssistantUiState.thinking,
          title: isVoiceRequest ? '요청을 전달하고 있어요.' : '요청을 전달했어요.',
          subtitle: '처리 상태를 확인하고 있어요.',
        );
        final status = await _springRepo.fetchRequestStatus(createdRequestId);
        debugPrint('[REQUEST STATUS] requestId=${status.requestId}');
        debugPrint('[REQUEST STATUS] status=${status.requestStatus}');
        debugPrint(
          '[REQUEST STATUS] derivedMissions=${status.derivedMissions.length}',
        );

        if (_isCompletedStatus(status.requestStatus)) {
          _updateVoiceStatus(
            avatarState: AssistantUiState.yes,
            title: '요청이 완료됐어요.',
            subtitle: '도움이 되었길 바라요.',
          );
        } else if (_isFailedStatus(status.requestStatus)) {
          _updateVoiceStatus(
            avatarState: AssistantUiState.no,
            title: '요청을 전달하지 못했어요.',
            subtitle: '잠시 후 다시 시도해 주세요.',
          );
        } else if (status.derivedMissions.isNotEmpty) {
          final missionId = status.derivedMissions.first.missionId;
          try {
            final missionState = await _springRepo.fetchMissionState(missionId);
            debugPrint('[MISSION STATE] missionId=${missionState.missionId}');
            debugPrint('[MISSION STATE] status=${missionState.missionStatus}');
            debugPrint('[MISSION STATE] progress=${missionState.taskStatus}');
            debugPrint('[MISSION STATE] message=${missionState.message}');

            if (_isCompletedStatus(missionState.missionStatus) ||
                _isCompletedStatus(missionState.taskStatus)) {
              _updateVoiceStatus(
                avatarState: AssistantUiState.yes,
                title: '요청이 완료됐어요.',
                subtitle: '도움이 되었길 바라요.',
              );
            } else if (_isFailedStatus(missionState.missionStatus) ||
                _isFailedStatus(missionState.taskStatus)) {
              _updateVoiceStatus(
                avatarState: AssistantUiState.no,
                title: '요청을 전달하지 못했어요.',
                subtitle: '잠시 후 다시 시도해 주세요.',
              );
            } else {
              _updateVoiceStatus(
                avatarState: AssistantUiState.thinking,
                title: _missionDisplayMessage(missionState),
                subtitle: '필요한 도움을 준비하고 있어요.',
              );
            }
          } catch (error) {
            debugPrint('[MISSION STATE] fetch failed: $error');
          }
        }
      } catch (error) {
        debugPrint('[REQUEST STATUS] fetch failed: $error');
      }
    }

    if (createdSessionId > 0) {
      try {
        final sessionMessages =
            await _springRepo.fetchSessionMessages(createdSessionId);
        debugPrint('[SESSION MESSAGES] sessionId=${sessionMessages.sessionId}');
        debugPrint(
          '[SESSION MESSAGES] count=${sessionMessages.chatMessages.length}',
        );
        for (final message in sessionMessages.chatMessages) {
          debugPrint(
            '[SESSION MESSAGES] speaker=${message.speaker} text=${message.text}',
          );
        }
        final latestAssistant = _latestAssistantMessage(sessionMessages);
        if (latestAssistant != null && latestAssistant.isNotEmpty) {
          _updateVoiceStatus(
            avatarState: _assistantState,
            title: _statusTitle,
            subtitle: latestAssistant,
          );
        }
      } catch (error) {
        debugPrint('[SESSION MESSAGES] fetch failed: $error');
      }
    }
  }

  Future<void> _speakResponse(String text) async {
    if (!mounted) return;
    _updateVoiceStatus(
      avatarState: AssistantUiState.speaking,
      title: '답변드릴게요.',
      subtitle: text,
    );
    setState(() {
      _isSpeaking = true;
    });
    try {
      await _voiceEngine.speak(text);
    } catch (error) {
      debugPrint('Speak error: $error');
    }
    if (!mounted) return;
    setState(() {
      _isSpeaking = false;
    });
    if (!_isListening && !_isProcessing) {
      _updateVoiceStatus(
        avatarState: AssistantUiState.idle,
        title: '무엇이 필요하세요?',
        subtitle: 'ARMI가 기다리고 있어요.',
      );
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
    });
    if (!_isProcessing && !_isSpeaking) {
      _updateVoiceStatus(
        avatarState: AssistantUiState.idle,
        title: '무엇이 필요하세요?',
        subtitle: 'ARMI가 기다리고 있어요.',
      );
    }
    unawaited(_voiceEngine.stop());
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _textFocusNode.requestFocus();
    });
  }

  Future<void> _goHome() async {
    _textFocusNode.unfocus();
    await _voiceEngine.stop();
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
    _showToast('간호사 호출을 준비 중입니다.');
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
                  title: _statusTitle,
                  subtitle: _statusSubtitle,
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
    required this.title,
    required this.subtitle,
    required this.onHomeTap,
    required this.onNurseCallTap,
  });

  final bool compact;
  final String title;
  final String subtitle;
  final VoidCallback onHomeTap;
  final VoidCallback onNurseCallTap;

  @override
  Widget build(BuildContext context) {
    final titleWidget = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          title,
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
            Flexible(
              child: Text(
                subtitle,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: compact ? 12 : 14,
                  fontWeight: FontWeight.w600,
                  color: ArmiColors.textSecondary,
                ),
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
        child: const Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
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
          titleWidget,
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
        Expanded(child: titleWidget),
        const SizedBox(width: 16),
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
      return const Center(child: SizedBox.shrink());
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
    return '${message.isUser ? '사용자' : 'ARMI'} · $hour:$minute';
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
