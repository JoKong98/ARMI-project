import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../constants/armi_avatar_state.dart';
import '../features/api/armi_api_exception.dart';
import '../features/api/armi_tablet_session_store.dart';
import '../features/api/models/armi_api_models.dart';
import '../features/api/repositories/spring_armi_api_repository.dart';
import '../features/realtime/armi_realtime_event.dart';
import '../features/realtime/armi_realtime_service.dart';
import '../features/onboarding/armi_speaker_enrollment_screen.dart';
import '../features/onboarding/toss_page_route.dart';
import '../features/voice/armi_wake_word_engine.dart';
import '../features/voice/armi_voice_engine.dart';
import '../features/voice/google_stt_client.dart';
import '../features/voice/native_android_wake_word_engine.dart';
import '../features/voice/native_android_voice_engine.dart';
import '../features/voice/native_speaker_verification_client.dart';
import '../screens/widgets/armi_conversation_sheet.dart';
import '../theme/armi_colors.dart';
import '../widgets/armi_avatar_webview.dart';
import '../widgets/armi_hud_background.dart';

// ────────────────────────────────────────────────────────────────────────────
// Enums & data models
// ────────────────────────────────────────────────────────────────────────────

enum _PanelMode { actions, voice, quickConfirm, directInput, emergency, putBack }

enum _ConversationPanelState { collapsed, expanded }

enum _RequestUxFlowType { conversation, robotMission, nurseCall }

class _QuickAction {
  const _QuickAction({
    required this.label,
    required this.icon,
    required this.apiCode,
    required this.utterance,
    required this.confirmText,
    required this.hintText,
  });

  final String label;
  final IconData icon;
  final String apiCode;
  final String utterance;
  final String confirmText;
  final String hintText;
}

// ────────────────────────────────────────────────────────────────────────────
// Rail shape clipper — chamfered vertical panel
// 오른쪽 상단·하단 모서리가 사선으로 잘린 세로 패널 외형
// ────────────────────────────────────────────────────────────────────────────

class _RailClipper extends CustomClipper<Path> {
  const _RailClipper({this.chamfer = 22.0, this.cornerRadius = 10.0});

  /// 오른쪽 상단·하단 사선 컷팅 크기 (px)
  final double chamfer;

  /// 왼쪽 상단·하단 둥근 모서리 반지름 (px)
  final double cornerRadius;

  @override
  Path getClip(Size size) {
    final w = size.width;
    final h = size.height;
    final c = chamfer;
    final r = cornerRadius;
    return Path()
      ..moveTo(r, 0)
      ..lineTo(w - c, 0)                            // 상단 → 우상 chamfer 시작
      ..lineTo(w, c)                                // 우상 사선 컷팅
      ..lineTo(w, h - c)                            // 우측 → 우하 chamfer 시작
      ..lineTo(w - c, h)                            // 우하 사선 컷팅
      ..lineTo(r, h)                                // 하단
      ..quadraticBezierTo(0, h, 0, h - r)           // 좌하 곡선
      ..lineTo(0, r)                                // 좌측
      ..quadraticBezierTo(0, 0, r, 0)               // 좌상 곡선
      ..close();
  }

  @override
  bool shouldReclip(_RailClipper old) =>
      old.chamfer != chamfer || old.cornerRadius != cornerRadius;
}

// ────────────────────────────────────────────────────────────────────────────
// Press button helper
// ────────────────────────────────────────────────────────────────────────────

/// 눌렸을 때 scale + opacity 피드백을 주는 범용 버튼 래퍼.
class _ArmiPressButton extends StatefulWidget {
  const _ArmiPressButton({
    required this.onTap,
    required this.child,
    this.disabled = false,
  });
  final VoidCallback? onTap;
  final Widget child;
  final bool disabled;

  @override
  State<_ArmiPressButton> createState() => _ArmiPressButtonState();
}

class _ArmiPressButtonState extends State<_ArmiPressButton> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: widget.disabled ? null : widget.onTap,
      onTapDown: widget.disabled ? null : (_) => setState(() => _pressed = true),
      onTapUp: (_) => setState(() => _pressed = false),
      onTapCancel: () => setState(() => _pressed = false),
      child: AnimatedScale(
        scale: (widget.disabled || !_pressed) ? 1.0 : 0.96,
        duration: const Duration(milliseconds: 80),
        curve: Curves.easeOutCubic,
        child: AnimatedOpacity(
          opacity: widget.disabled ? 0.60 : 1.0,
          duration: const Duration(milliseconds: 150),
          child: widget.child,
        ),
      ),
    );
  }
}

// ────────────────────────────────────────────────────────────────────────────
// Widget
// ────────────────────────────────────────────────────────────────────────────

class PatientTesseractHomeScreen extends StatefulWidget {
  const PatientTesseractHomeScreen({super.key});

  @override
  State<PatientTesseractHomeScreen> createState() =>
      _PatientTesseractHomeScreenState();
}

class _PatientTesseractHomeScreenState
    extends State<PatientTesseractHomeScreen>
    with SingleTickerProviderStateMixin, WidgetsBindingObserver {
  final SpringArmiApiRepository _repository = SpringArmiApiRepository();
  final ArmiVoiceEngine _voiceEngine = NativeAndroidVoiceEngine();
  final ArmiWakeWordEngine _wakeWordEngine = NativeAndroidWakeWordEngine();
  final NativeSpeakerVerificationClient _nativeSpeakerVerClient =
      NativeSpeakerVerificationClient();
  final GoogleSttClient _googleSttClient = GoogleSttClient();

  final GlobalKey<ArmiAvatarWebViewState> _avatarKey =
      GlobalKey<ArmiAvatarWebViewState>();
  final TextEditingController _textController = TextEditingController();
  final FocusNode _textFocusNode = FocusNode();
  final DraggableScrollableController _conversationSheetController =
      DraggableScrollableController();

  late final AnimationController _hudController;

  // ── Quick action definitions ───────────────────────────────────────────────
  final List<_QuickAction> _actions = const [
    _QuickAction(
      label: '물',
      icon: Icons.water_drop_rounded,
      apiCode: 'WATER',
      utterance: '물 좀 가져다줘',
      confirmText: '물을 가져다드릴까요?',
      hintText: '물 요청을 전달하고 있어요.',
    ),
    _QuickAction(
      label: '핸드폰',
      icon: Icons.smartphone_rounded,
      apiCode: 'PHONE',
      utterance: '핸드폰 좀 가져다줘',
      confirmText: '핸드폰을 가져다드릴까요?',
      hintText: '핸드폰 요청을 전달하고 있어요.',
    ),
    _QuickAction(
      label: '휴지',
      icon: Icons.inventory_2_rounded,
      apiCode: 'TISSUE',
      utterance: '휴지 좀 가져다줘',
      confirmText: '휴지를 가져다드릴까요?',
      hintText: '휴지 요청을 전달하고 있어요.',
    ),
    _QuickAction(
      label: '화장실',
      icon: Icons.wc_rounded,
      apiCode: 'TOILET',
      utterance: '화장실 가고 싶어요. 도와주세요',
      confirmText: '화장실 이동 도움을 요청할까요?',
      hintText: '간호사에게 화장실 이동 도움을 요청하고 있어요.',
    ),
    _QuickAction(
      label: '직접입력',
      icon: Icons.edit_outlined,
      apiCode: 'TEXT',
      utterance: '',
      confirmText: '필요한 내용을 입력해 주세요.',
      hintText: '상세한 요청을 직접 입력할 수 있어요.',
    ),
  ];

  // ── State ──────────────────────────────────────────────────────────────────
  _PanelMode _panelMode = _PanelMode.actions;
  _QuickAction? _selectedAction;
  String _avatarState = ArmiAvatarState.idle;
  String _statusTitle = '무엇을 도와드릴까요?';
  String _statusSubtitle = '필요한 항목을 선택하거나 말씀해 주세요.';
  bool _isBusy = false;
  bool _isWakeWordHandling = false;
  bool _isConversationMode = false;
  bool _isEnteringConversationMode = false;
  bool _isCancelingMission = false;
  bool _isLoadingConversationMessages = false;
  int? _activeMissionId;
  String? _activeMissionStatus;
  int? _activeSessionId;
  int? _loadedConversationSessionId;
  _ConversationPanelState _conversationPanelState =
      _ConversationPanelState.collapsed;
  int _conversationCollapseRequestId = 0;
  int _conversationExpandRequestId = 0;
  int _conversationMessageCount = 0;
  /// 직접입력 모드 활성 여부. _panelMode와 독립적으로 composer 표시를 제어한다.
  bool _isDirectInputModeActive = false;
  Timer? _conversationVoiceRestartTimer;
  Timer? _executingMoveTimer;
  bool _isConversationVoiceLoopActive = false;
  bool _shouldKeepListeningInConversation = false;
  /// 연속 STT 실패 횟수. 2회 이상이면 대화 루프를 자동 종료한다.
  int _consecutiveSttFailures = 0;
  final List<ArmiConversationMessage> _conversationMessages = [];
  String? _lastSpokenAssistantMessageId;
  bool _isRobotMissionFlowActive = false;
  bool _isNurseCallFlowActive = false;
  bool _isNightMode = false;
  /// 사용자가 X를 눌러 대화창을 닫은 뒤, 새 상호작용(웨이크워드·퀵버튼·직접입력)이
  /// 발생하기 전까지 테서렉트 TTS·아바타 반응을 억제한다.
  bool _userClosedConversation = false;
  bool _isSendingEmergencyStop = false;
  bool _isRobotStopped = false;
  int? _activeNurseCallId;
  bool _isReturnHomeFlowActive = false;
  bool _isSendingReturnHome = false;
  bool _isQuickPutBackFlowActive = false;
  bool _isSendingQuickPutBack = false;
  String? _selectedPutBackItemLabel;

  // ── Realtime (WebSocket/STOMP) ─────────────────────────────────────────────
  final ArmiRealtimeService _realtimeService = ArmiRealtimeService();
  StreamSubscription<ArmiRealtimeEvent>? _realtimeSubscription;
  int? _subscribedSessionId;
  int? _subscribedMissionId;

  // ── Lifecycle ──────────────────────────────────────────────────────────────
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _activeSessionId = ArmiTabletSessionStore.sessionId;
    _statusTitle = _homePromptTitle;
    _hudController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 18),
    )..repeat();
    unawaited(_initializeWakeWord());
    unawaited(_voiceEngine.initialize());
    unawaited(_loadNightMode());
    _initializeRealtimeIfPossible();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _conversationVoiceRestartTimer?.cancel();
    _executingMoveTimer?.cancel();
    _realtimeSubscription?.cancel();
    unawaited(_realtimeService.dispose());
    _hudController.dispose();
    _textController.dispose();
    _textFocusNode.dispose();
    unawaited(_wakeWordEngine.dispose());
    unawaited(_voiceEngine.dispose());
    super.dispose();
  }

  // ── AppLifecycleState 대응 ─────────────────────────────────────────────────

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    super.didChangeAppLifecycleState(state);
    debugPrint('[WS CONNECT] AppLifecycle → $state wsState=${_realtimeService.connectionState}');

    switch (state) {
      case AppLifecycleState.resumed:
        // 포그라운드 복귀: WebSocket 이 죽어 있으면 재연결.
        final wsState = _realtimeService.connectionState;
        if (wsState == WsConnectionState.disconnected ||
            wsState == WsConnectionState.failed) {
          debugPrint('[WS RECONNECT] app resumed — WebSocket dead, reconnecting');
          _initializeRealtimeIfPossible();
        }
      case AppLifecycleState.paused:
      case AppLifecycleState.inactive:
      case AppLifecycleState.detached:
      case AppLifecycleState.hidden:
        // 백그라운드 전환: 별도 처리 없음 (stomp_dart_client 가 OS 수준 종료를
        // onWebSocketError 로 감지하면 자체 reconnect loop 가 작동한다).
        break;
    }
  }

  // ── Night mode persistence ─────────────────────────────────────────────────

  Future<void> _loadNightMode() async {
    final prefs = await SharedPreferences.getInstance();
    final saved = prefs.getBool('armi_night_mode_enabled') ?? false;
    if (mounted && saved != _isNightMode) {
      setState(() => _isNightMode = saved);
    }
  }

  Future<void> _toggleNightMode() async {
    final next = !_isNightMode;
    setState(() => _isNightMode = next);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool('armi_night_mode_enabled', next);
  }

  // ── Accent color ───────────────────────────────────────────────────────────
  Color _accentForState(String state) {
    switch (state) {
      case ArmiAvatarState.listening:
        return const Color(0xFFC09166);
      case ArmiAvatarState.thinking:
        return const Color(0xFF7B71E8);
      case ArmiAvatarState.speaking:
        return const Color(0xFF3F82FF);
      case ArmiAvatarState.searching:
        return const Color(0xFF215FE0);
      case ArmiAvatarState.moving:
        return const Color(0xFFD38E51);
      case ArmiAvatarState.grabbing:
        return const Color(0xFF37AE89);
      case ArmiAvatarState.alert:
        return const Color(0xFFD65C5C);
      case ArmiAvatarState.confirm:
        return const Color(0xFF44B08F);
      case ArmiAvatarState.confused:
        return const Color(0xFFB68D57);
      case ArmiAvatarState.idle:
      default:
        return const Color(0xFF78B6FF);
    }
  }

  // ── Night mode colors ──────────────────────────────────────────────────────
  Color get _pageBackgroundColor =>
      _isNightMode ? const Color(0xFF07111F) : Colors.white;
  Color get _surfaceColor =>
      _isNightMode ? const Color(0xFF101B2D) : Colors.white;
  Color get _surfaceGlassColor => _isNightMode
      ? const Color(0xCC111827)
      : Colors.white.withValues(alpha: 0.96);
  Color get _primaryTextColor =>
      _isNightMode ? const Color(0xFFF8FAFC) : ArmiColors.textPrimary;
  Color get _secondaryTextColor =>
      _isNightMode ? const Color(0xFFCBD5E1) : ArmiColors.textSecondary;
  Color get _borderColor =>
      _isNightMode ? const Color(0x334B5563) : const Color(0xFFDDEAF8);

  // ── State management ───────────────────────────────────────────────────────
  Future<void> _setAvatarState(String state) async {
    _avatarState = state;
    await _avatarKey.currentState?.setAvatarState(state);
  }

  Future<void> _switchState({
    required String avatarState,
    required String title,
    required String subtitle,
    _PanelMode? panelMode,
  }) async {
    if (!mounted) return;
    // 사용자가 X를 눌러 대화창을 닫은 이후에는 테서렉트 상태 변화를 억제한다.
    if (_userClosedConversation) return;
    final nextPanelMode = panelMode ?? _panelMode;
    final shouldRebuild = _statusTitle != title ||
        _statusSubtitle != subtitle ||
        _panelMode != nextPanelMode;
    if (shouldRebuild) {
      setState(() {
        _statusTitle = title;
        _statusSubtitle = subtitle;
        _panelMode = nextPanelMode;
      });
    } else if (panelMode != null) {
      _panelMode = nextPanelMode;
    }
    await _setAvatarState(avatarState);
  }

  bool _hasTabletSession() {
    return ArmiTabletSessionStore.hasSession &&
        (ArmiTabletSessionStore.tabletId?.isNotEmpty ?? false);
  }

  bool _isCompletedStatus(String value) {
    return value.toUpperCase() == 'COMPLETED';
  }

  bool _isFailedStatus(String value) {
    final upper = value.toUpperCase();
    return upper == 'FAILED' ||
        upper == 'CANCELED' ||
        upper == 'HW_ERROR' ||
        upper == 'SAFETY_STOP';
  }

  bool _isAgentUnavailable(Object error) {
    return error is ArmiApiException &&
        (error.statusCode == 503 ||
            error.code == 'AGENT_CLIENT_503_UNAVAILABLE');
  }

  bool _isCancelableMissionStatus(String? status) {
    final upper = status?.toUpperCase();
    return upper == 'RECEIVED' ||
        upper == 'AI_PROCESSING' ||
        upper == 'READY' ||
        upper == 'IN_PROGRESS';
  }

  bool get _canCancelActiveMission =>
      _activeMissionId != null &&
      _isCancelableMissionStatus(_activeMissionStatus) &&
      !_isCancelingMission;

  String? get _patientName {
    final name = ArmiTabletSessionStore.patientName?.trim();
    if (name == null || name.isEmpty) {
      return null;
    }
    return name;
  }

  String get _patientDisplayName {
    final name = _patientName;
    if (name != null) {
      return '$name 환자님';
    }
    return '환자님';
  }

  String get _homePromptTitle {
    final name = _patientName;
    if (name != null) {
      return '$_patientDisplayName,\n무엇을 도와드릴까요?';
    }
    return '무엇을 도와드릴까요?';
  }

  // ── Realtime helpers ───────────────────────────────────────────────────────

  /// tabletId와 accessToken이 준비돼 있으면 WebSocket 연결을 시작한다.
  ///
  /// 장애 시 앱을 크래시시키지 않는다.
  void _initializeRealtimeIfPossible() {
    final tabletId = ArmiTabletSessionStore.tabletId;
    if (tabletId == null || tabletId.isEmpty) {
      debugPrint('[WS CONNECT] skip init: no tabletId');
      return;
    }

    // onReconnected: 재연결 성공 후 REST fallback 재동기화.
    _realtimeService.onReconnected = _onWebSocketReconnected;

    try {
      // 이미 구독 중인 스트림이 있으면 재사용한다 (앱 resumed 재호출 시).
      _realtimeSubscription ??= _realtimeService.events.listen(
        _handleRealtimeEvent,
        onError: (error) => debugPrint('[WS ERROR] stream error: $error'),
      );
      _realtimeService.connect(
        tabletId: tabletId,
        token: ArmiTabletSessionStore.accessToken,
      );
    } catch (error) {
      debugPrint('[WS ERROR] init failed (non-fatal): $error');
    }
  }

  /// WebSocket 재연결 성공 후 REST fallback 재동기화.
  ///
  /// 끊김 중 놓쳤을 수 있는 mission/request 이벤트를 복구한다.
  void _onWebSocketReconnected() {
    debugPrint('[WS FALLBACK] reconnected — starting REST resync');
    if (!mounted) return;

    final missionId = _activeMissionId;
    if (missionId != null) {
      unawaited(_fallbackSyncMission(missionId));
    }
  }

  /// 재연결 후 미션 상태를 REST 로 재조회해 UI 를 보정한다.
  Future<void> _fallbackSyncMission(int missionId) async {
    debugPrint('[WS FALLBACK] fetchMissionState missionId=$missionId');
    try {
      final mission = await _repository.fetchMissionState(missionId);
      debugPrint('[WS FALLBACK] missionStatus=${mission.missionStatus} taskStatus=${mission.taskStatus}');

      if (!mounted) return;

      final missionStatus = mission.missionStatus.toUpperCase();
      final taskStatus = mission.taskStatus.toUpperCase();

      // terminal 상태 확인
      const terminalStatuses = {
        'COMPLETED', 'FAILED', 'HW_ERROR', 'CANCELED', 'SAFETY_STOP',
      };
      final isTerminal = terminalStatuses.any(
        (t) => missionStatus.contains(t) || taskStatus.contains(t),
      );

      if (isTerminal) {
        debugPrint('[WS FALLBACK] terminal state detected — clearing mission');
        if (_isCompletedStatus(missionStatus) || _isCompletedStatus(taskStatus)) {
          setState(() {
            _selectedAction = null;
            _clearActiveMission();
            _isRobotMissionFlowActive = false;
          });
          _realtimeService.unsubscribeMission();
          _subscribedMissionId = null;
          unawaited(_switchState(
            avatarState: ArmiAvatarState.confirm,
            title: '요청이 완료됐어요.',
            subtitle: '필요한 게 있으면 이어서 말씀해 주세요.',
            panelMode: _PanelMode.voice,
          ));
        } else {
          // failed / canceled / hw_error / safety_stop
          setState(() {
            _isRobotMissionFlowActive = false;
          });
          _realtimeService.unsubscribeMission();
          _subscribedMissionId = null;
          const failedMessage = '요청을 처리하지 못했어요. 다시 한 번 말씀해 주세요.';
          unawaited(() async {
            await _autoCancelCurrentRequestAfterFailure(userMessage: failedMessage);
            await _speakSystemOrMissionMessage(failedMessage);
          }());
        }
        return;
      }

      // 진행 중: UI 상태 보정
      _applyMissionUiState(
        missionId: missionId,
        missionStatus: mission.missionStatus,
        taskStatus: mission.taskStatus,
      );
    } catch (error) {
      debugPrint('[WS FALLBACK] fetchMissionState failed (non-fatal): $error');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('연결이 불안정합니다. 현재 상태가 최신이 아닐 수 있어요.'),
            duration: Duration(seconds: 3),
            behavior: SnackBarBehavior.floating,
          ),
        );
      }
    }
  }

  /// sessionId가 새로 생겼거나 바뀌었을 때 호출한다.
  void _subscribeSessionIfNeeded(int sessionId) {
    if (_subscribedSessionId == sessionId) return;
    final tabletId = ArmiTabletSessionStore.tabletId;
    if (tabletId == null || tabletId.isEmpty) return;
    _subscribedSessionId = sessionId;
    try {
      _realtimeService.subscribeSession(
        tabletId: tabletId,
        sessionId: sessionId,
      );
    } catch (error) {
      debugPrint('[Realtime] subscribeSession failed (non-fatal): $error');
    }
  }

  /// missionId가 새로 생겼거나 바뀌었을 때 호출한다.
  void _subscribeMissionIfNeeded(int missionId) {
    if (_subscribedMissionId == missionId) return;
    _subscribedMissionId = missionId;
    try {
      _realtimeService.subscribeMission(missionId);
    } catch (error) {
      debugPrint('[Realtime] subscribeMission failed (non-fatal): $error');
    }
  }

  // ── 실시간 이벤트 핸들러 ───────────────────────────────────────────────────

  void _handleRealtimeEvent(ArmiRealtimeEvent event) {
    if (!mounted) return;
    debugPrint('[Realtime] handleEvent: $event');

    // INQUIRY_SAVED — 문의 저장 완료 이벤트 (hasMissionSignal/hasNurseCallSignal 없음)
    if (event.eventType == 'INQUIRY_SAVED') {
      final title = (event.message?.trim().isNotEmpty ?? false)
          ? event.message!.trim()
          : '의료진에게 문의가 전달되었습니다.';
      debugPrint('[ConfirmState] source=INQUIRY_SAVED title=$title');
      unawaited(_switchState(
        avatarState: ArmiAvatarState.confirm,
        title: title,
        subtitle: '확인 후 필요한 조치가 진행됩니다.',
      ));
      return;
    }

    // nurse call 흐름 중에는 nurse call 신호 우선.
    // 서버가 같은 이벤트에 missionId를 함께 실어도 잘못 라우팅되지 않도록 한다.
    if (_isNurseCallFlowActive && event.hasNurseCallSignal) {
      _handleRealtimeNurseCallEvent(event);
      return;
    }

    if (event.hasMissionSignal) {
      _handleRealtimeMissionEvent(event);
    } else if (event.hasNurseCallSignal) {
      _handleRealtimeNurseCallEvent(event);
    } else if (event.hasSessionSignal) {
      _handleRealtimeSessionEvent(event);
    }
  }

  void _handleRealtimeSessionEvent(ArmiRealtimeEvent event) {
    final sessionId = event.sessionId;
    if (sessionId != null && sessionId > 0) {
      if (mounted) {
        setState(() {
          _activeSessionId = sessionId;
        });
      } else {
        _activeSessionId = sessionId;
      }
      ArmiTabletSessionStore.sessionId = sessionId;
      _subscribeSessionIfNeeded(sessionId);
    }
    // 최신 메시지 갱신
    unawaited(_loadSessionMessagesIfNeeded(force: true));
  }

  void _handleRealtimeMissionEvent(ArmiRealtimeEvent event) {
    final missionId = event.missionId ?? _activeMissionId;
    if (missionId == null) return;

    // MISSION_CREATED 등으로 missionId가 새로 확인되면 즉시 구독
    _subscribeMissionIfNeeded(missionId);

    final missionStatus = event.missionStatus ?? _activeMissionStatus ?? '';
    final taskStatus = event.taskStatus ?? '';

    // Return Home 플로우는 별도 처리 (일반 로봇 미션과 독립)
    if (_isReturnHomeFlowActive) {
      if (_isCompletedStatus(missionStatus) || _isCompletedStatus(taskStatus)) {
        if (mounted) {
          setState(() {
            _isReturnHomeFlowActive = false;
            _isSendingReturnHome = false;
            _isRobotStopped = false;
          });
        } else {
          _isReturnHomeFlowActive = false;
          _isSendingReturnHome = false;
          _isRobotStopped = false;
        }
        unawaited(_switchState(
          avatarState: ArmiAvatarState.confirm,
          title: '로봇팔이 기본 위치로 복귀했습니다.',
          subtitle: '필요한 게 있으면 이어서 말씀해 주세요.',
        ));
        return;
      }
      if (_isFailedStatus(missionStatus) || _isFailedStatus(taskStatus)) {
        if (mounted) {
          setState(() {
            _isReturnHomeFlowActive = false;
            _isSendingReturnHome = false;
          });
        } else {
          _isReturnHomeFlowActive = false;
          _isSendingReturnHome = false;
        }
        unawaited(_switchState(
          avatarState: ArmiAvatarState.confused,
          title: '로봇팔 복귀에 실패했습니다.',
          subtitle: '다시 시도하거나 관리자에게 문의하세요.',
        ));
        return;
      }
      // 진행 중: moving 상태 유지 (별도 UI 처리 없음)
      return;
    }

    // Quick Put-Back 플로우는 별도 처리
    if (_isQuickPutBackFlowActive) {
      if (_isCompletedStatus(missionStatus) || _isCompletedStatus(taskStatus)) {
        final label = _selectedPutBackItemLabel ?? '물건';
        if (mounted) {
          setState(() {
            _isQuickPutBackFlowActive = false;
            _isSendingQuickPutBack = false;
            _selectedPutBackItemLabel = null;
            _clearActiveMission();
          });
        } else {
          _isQuickPutBackFlowActive = false;
          _isSendingQuickPutBack = false;
          _selectedPutBackItemLabel = null;
          _clearActiveMission();
        }
        _realtimeService.unsubscribeMission();
        _subscribedMissionId = null;
        unawaited(_switchState(
          avatarState: ArmiAvatarState.confirm,
          title: '$label 반납이 완료됐어요.',
          subtitle: '필요한 게 있으면 이어서 말씀해 주세요.',
          panelMode: _PanelMode.actions,
        ));
        return;
      }
      if (_isFailedStatus(missionStatus) || _isFailedStatus(taskStatus)) {
        if (mounted) {
          setState(() {
            _isQuickPutBackFlowActive = false;
            _isSendingQuickPutBack = false;
            _selectedPutBackItemLabel = null;
          });
        } else {
          _isQuickPutBackFlowActive = false;
          _isSendingQuickPutBack = false;
          _selectedPutBackItemLabel = null;
        }
        _realtimeService.unsubscribeMission();
        _subscribedMissionId = null;
        unawaited(_switchState(
          avatarState: ArmiAvatarState.confused,
          title: '반납 요청을 처리하지 못했어요.',
          subtitle: '다시 시도하거나 관리자에게 문의하세요.',
          panelMode: _PanelMode.actions,
        ));
        return;
      }
      // 진행 중: moving 상태 유지
      return;
    }

    if (_isCompletedStatus(missionStatus) || _isCompletedStatus(taskStatus) ||
        event.eventType == 'MISSION_COMPLETED') {
      if (mounted) {
        setState(() {
          _selectedAction = null;
          _clearActiveMission();
          _isRobotMissionFlowActive = false;
        });
      } else {
        _selectedAction = null;
        _clearActiveMission();
        _isRobotMissionFlowActive = false;
      }
      // registry에서 mission 구독 제거 — 재연결 시 불필요한 재구독 방지.
      _realtimeService.unsubscribeMission();
      _subscribedMissionId = null;
      debugPrint('[ConfirmState] source=MISSION_COMPLETED title=요청이 완료됐어요.');
      unawaited(() async {
        await _switchState(
          avatarState: ArmiAvatarState.confirm,
          title: '요청이 완료됐어요.',
          subtitle: '필요한 게 있으면 이어서 말씀해 주세요.',
          panelMode: _PanelMode.voice,
        );
        // conversation mode와 무관하게 TTS 재생 (대화창은 열지 않음)
        await _speakLatestAssistantMessageNoConversation();
      }());
      return;
    }

    if (_isFailedStatus(missionStatus) || _isFailedStatus(taskStatus) ||
        event.eventType == 'MISSION_FAILED' ||
        event.eventType == 'MISSION_CANCELED' ||
        event.eventType == 'SAFETY_STOP') {
      if (mounted) {
        setState(() {
          _isRobotMissionFlowActive = false;
          if (event.eventType == 'SAFETY_STOP') _isRobotStopped = true;
        });
      } else {
        _isRobotMissionFlowActive = false;
        if (event.eventType == 'SAFETY_STOP') _isRobotStopped = true;
      }
      // registry에서 mission 구독 제거 — 재연결 시 불필요한 재구독 방지.
      _realtimeService.unsubscribeMission();
      _subscribedMissionId = null;
      const failedMessage = '요청을 처리하지 못했어요. 다시 한 번 말씀해 주세요.';
      unawaited(() async {
        await _autoCancelCurrentRequestAfterFailure(userMessage: failedMessage);
        // conversation mode와 무관하게 TTS 재생 (STT 재시작 없음)
        await _speakSystemOrMissionMessage(failedMessage);
      }());
      return;
    }

    // in-progress: 미션 상태 업데이트
    _applyMissionUiState(
      missionId: missionId,
      missionStatus: missionStatus,
      taskStatus: taskStatus,
    );
  }

  void _handleRealtimeNurseCallEvent(ArmiRealtimeEvent event) {
    final status = event.nurseCallStatus;
    final upper = status?.toUpperCase() ?? '';
    final isTerminal = _isCompletedStatus(upper) || _isFailedStatus(upper);
    // flow가 비활성일 때: terminal 상태(완료/실패)는 통과시켜 confirm/confused 표시
    // 그 외(진행 중) 이벤트는 무시 — 스테일 상태 오염 방지
    if (!_isNurseCallFlowActive && !isTerminal) return;
    // 완료/실패 등 terminal 상태이면 flow 플래그 해제
    if (isTerminal) {
      if (mounted) {
        setState(() {
          _isNurseCallFlowActive = false;
          _activeNurseCallId = null;
        });
      } else {
        _isNurseCallFlowActive = false;
        _activeNurseCallId = null;
      }
    }
    final ncAvatarState = _nurseCallAvatarState(status);
    final ncTitle = _nurseCallTitleForStatus(status);
    if (ncAvatarState == ArmiAvatarState.confirm) {
      debugPrint('[ConfirmState] source=NURSE_CALL_${event.eventType} nurseCallStatus=$status title=$ncTitle');
    }
    unawaited(_switchState(
      avatarState: ncAvatarState,
      title: ncTitle,
      subtitle: _nurseCallSubtitleForStatus(status),
      panelMode: _PanelMode.emergency,
    ));
  }

  /// REST 응답과 WebSocket 이벤트 양쪽에서 공유하는 미션 진행 상태 UI 적용 메서드.
  void _applyMissionUiState({
    required int missionId,
    required String missionStatus,
    required String taskStatus,
  }) {
    if (mounted) {
      setState(() {
        _activeMissionId = missionId;
        _activeMissionStatus = missionStatus;
        if (_activeSessionId != null) {
          ArmiTabletSessionStore.sessionId = _activeSessionId;
        }
      });
    } else {
      _activeMissionId = missionId;
      _activeMissionStatus = missionStatus;
    }

    final missionAvatarState = switch (taskStatus.toUpperCase()) {
      // 탐색 단계
      'DETECTING' => ArmiAvatarState.searching,
      // 집기 / 실행 단계
      'PICKING' || 'EXECUTING' => ArmiAvatarState.grabbing,
      // 이동 / 전달 단계 (PICKED은 집은 직후 DELIVERING 전 전환 상태)
      'DELIVERING' || 'PICKED' || 'MOVING_TO_VIEW' => ArmiAvatarState.moving,
      // 말하기 단계
      'SPEAKING' => ArmiAvatarState.speaking,
      // 그 외 진행 중 (PENDING, READY, RECEIVED, VALIDATED, PLANNING,
      //   TARGET_SELECTED, WAITING_CONFIRMATION 등) → 생각 중
      _ => ArmiAvatarState.thinking,
    };

    final subtitle = switch (taskStatus.toUpperCase()) {
      'DETECTING'            => '물체를 탐색하고 있어요.',
      'PICKING'              => '물건을 집고 있어요.',
      'EXECUTING'            => '동작을 실행하고 있어요.',
      'DELIVERING'           => '물건을 전달하고 있어요.',
      'PICKED'               => '물건을 집었어요.',
      'MOVING_TO_VIEW'       => '이동 중이에요.',
      'SPEAKING'             => '안내 중이에요.',
      'PLANNING'             => '경로를 계획하고 있어요.',
      'TARGET_SELECTED'      => '목표를 선택했어요.',
      'WAITING_CONFIRMATION' => '확인을 기다리고 있어요.',
      'PENDING' || 'READY' || 'RECEIVED' || 'VALIDATED' => '요청을 준비하고 있어요.',
      _                      => '요청을 처리하고 있어요.',
    };

    // EXECUTING 진입 시 7초간 moving 애니메이션 → 이후 grabbing 전환
    if (taskStatus.toUpperCase() == 'EXECUTING') {
      _executingMoveTimer?.cancel();
      unawaited(_switchState(
        avatarState: ArmiAvatarState.moving,
        title: '요청을 처리하고 있어요.',
        subtitle: subtitle,
      ));
      _executingMoveTimer = Timer(const Duration(seconds: 12), () {
        if (!mounted) return;
        unawaited(_switchState(
          avatarState: ArmiAvatarState.grabbing,
          title: '요청을 처리하고 있어요.',
          subtitle: subtitle,
        ));
      });
      return;
    }

    // EXECUTING 이 아닌 다른 taskStatus가 오면 진행 중인 타이머 취소
    _executingMoveTimer?.cancel();
    _executingMoveTimer = null;

    unawaited(_switchState(
      avatarState: missionAvatarState,
      title: '요청을 처리하고 있어요.',
      subtitle: subtitle,
    ));
  }

  void _clearActiveMission() {
    _activeMissionId = null;
    _activeMissionStatus = null;
  }

  DateTime _parseConversationCreatedAt(String? value) {
    final parsed = value == null ? null : DateTime.tryParse(value);
    return parsed ?? DateTime.now();
  }

  void _mergeConversationMessages(
    List<ArmiConversationMessage> incoming,
  ) {
    if (incoming.isEmpty) {
      return;
    }

    final merged = List<ArmiConversationMessage>.from(_conversationMessages);

    for (final message in incoming) {
      // 서버에서 온 메시지인지 확인 (id가 'server-'로 시작)
      final isServerMessage = message.id.startsWith('server-');

      int? duplicateIndex;
      for (var i = 0; i < merged.length; i++) {
        final existing = merged[i];
        if (existing.id == message.id && existing.isUser == message.isUser) {
          duplicateIndex = i;
          break;
        }
        if (existing.isUser == message.isUser &&
            existing.text == message.text &&
            existing.createdAt.difference(message.createdAt).inSeconds.abs() <
                30) {
          duplicateIndex = i;
          break;
        }
      }

      if (duplicateIndex == null) {
        merged.add(message);
      } else if (isServerMessage) {
        // 서버 타임스탬프가 더 신뢰할 수 있으므로 기존 로컬 메시지의 createdAt을 교체한다.
        // (로컬 메시지는 DateTime.now()로 추가되어 실제 발화 시각보다 늦을 수 있다.)
        final existing = merged[duplicateIndex];
        if (existing.createdAt != message.createdAt) {
          merged[duplicateIndex] = ArmiConversationMessage(
            id: message.id,
            text: existing.text,
            isUser: existing.isUser,
            createdAt: message.createdAt,
          );
        }
      }
    }

    merged.sort((a, b) {
      final timeCompare = a.createdAt.compareTo(b.createdAt);
      if (timeCompare == 0) {
        // 동일 시각이면 USER → AI 순서
        if (a.isUser != b.isUser) return a.isUser ? -1 : 1;
        return a.id.compareTo(b.id);
      }
      final diffMs = a.createdAt.difference(b.createdAt).inMilliseconds.abs();
      if (diffMs <= 1000) {
        // 1초 이내 차이라면 USER → AI 순서로 강제 정렬
        if (a.isUser != b.isUser) return a.isUser ? -1 : 1;
      }
      return timeCompare;
    });
    _conversationMessages
      ..clear()
      ..addAll(merged);
    _conversationMessageCount = _conversationMessages.length;

    final userCount = _conversationMessages.where((m) => m.isUser).length;
    final aiCount = _conversationMessages.where((m) => !m.isUser).length;
    debugPrint(
      '[CONVERSATION MERGE] userCount=$userCount aiCount=$aiCount total=${_conversationMessages.length}',
    );
  }

  Future<void> _loadSessionMessagesIfNeeded({bool force = false}) async {
    final sessionId = _activeSessionId ?? ArmiTabletSessionStore.sessionId;

    if (sessionId == null || sessionId <= 0) {
      return;
    }

    if (_isLoadingConversationMessages) {
      return;
    }

    if (!force && _loadedConversationSessionId == sessionId) {
      return;
    }

    _isLoadingConversationMessages = true;

    try {
      final sessionMessages = await _repository.fetchSessionMessages(sessionId);
      debugPrint('[SESSION MESSAGES] raw=${sessionMessages.chatMessages.length} messages for session=$sessionId');

      final mapped = sessionMessages.chatMessages
          .map(
            (message) => ArmiConversationMessage(
              // speaker를 포함해 USER/AI가 같은 chatMessageId를 가져도 충돌하지 않는다.
              id: 'server-${message.chatMessageId}_${message.speaker.toLowerCase()}',
              text: message.text,
              isUser: message.speaker.toUpperCase() == 'USER',
              createdAt: _parseConversationCreatedAt(message.createdAt),
            ),
          )
          .where(
            (message) => _shouldShowConversationMessage(
              isUser: message.isUser,
              text: message.text,
            ),
          )
          .toList();

      debugPrint('[SESSION MESSAGES] mapped=${mapped.length} after filter, total before merge=${_conversationMessages.length}');

      if (!mounted) {
        _mergeConversationMessages(mapped);
        _loadedConversationSessionId = sessionId;
        debugPrint('[SESSION MESSAGES] merged (unmounted), total=${_conversationMessages.length}');
        return;
      }

      setState(() {
        _mergeConversationMessages(mapped);
        _loadedConversationSessionId = sessionId;
      });
      debugPrint('[SESSION MESSAGES] merged (setState), total=${_conversationMessages.length}');
    } catch (error) {
      debugPrint('[SESSION MESSAGES] load failed: $error');
    } finally {
      _isLoadingConversationMessages = false;
    }
  }

  Future<void> _autoCancelCurrentRequestAfterFailure({
    required String userMessage,
    bool tryCancelMission = true,
  }) async {
    final missionId = _activeMissionId;
    final missionStatus = _activeMissionStatus;

    if (tryCancelMission &&
        missionId != null &&
        _isCancelableMissionStatus(missionStatus)) {
      try {
        await _repository.cancelMission(
          missionId: missionId,
          cancelReason: '요청 처리 실패로 자동 취소됨',
        );
        debugPrint('[UI FLOW] active mission auto canceled after failure');
      } catch (error, stackTrace) {
        debugPrint('[UI FLOW] active mission auto cancel failed: $error');
        debugPrintStack(stackTrace: stackTrace);
      }
    }

    _appendConversationMessage(
      isUser: false,
      text: userMessage,
    );

    if (!mounted) {
      _selectedAction = null;
      _clearActiveMission();
      _isCancelingMission = false;
      _panelMode = _PanelMode.actions;
      return;
    }

    setState(() {
      _selectedAction = null;
      _clearActiveMission();
      _isCancelingMission = false;
      _panelMode = _PanelMode.actions;
    });
  }

  _RequestUxFlowType _resolveUxFlowType({
    String? intent,
    String? taskType,
    String? quickActionCode,
  }) {
    final normalizedIntent = intent?.toUpperCase().trim() ?? '';
    final normalizedTask = taskType?.toUpperCase().trim() ?? '';
    final normalizedQuick = quickActionCode?.toUpperCase().trim() ?? '';

    const nurseHints = {'CALL_NURSE', 'NURSE_CALL', 'TOILET', 'ASSISTANCE'};
    const robotHints = {'DELIVER_OBJECT', 'ROBOT_ACTION', 'WATER', 'PHONE', 'TISSUE'};

    if (nurseHints.contains(normalizedIntent) ||
        nurseHints.contains(normalizedTask) ||
        nurseHints.contains(normalizedQuick)) {
      return _RequestUxFlowType.nurseCall;
    }
    if (robotHints.contains(normalizedIntent) ||
        robotHints.contains(normalizedTask) ||
        robotHints.contains(normalizedQuick)) {
      return _RequestUxFlowType.robotMission;
    }
    return _RequestUxFlowType.conversation;
  }

  String _nurseCallTitleForStatus(String? status) {
    final upper = status?.toUpperCase() ?? '';
    if (upper.contains('DISPATCHED') || upper.contains('IN_PROGRESS')) {
      return '간호사가 이동 중이에요.';
    }
    if (_isCompletedStatus(upper)) return '간호사 호출이 처리 완료되었습니다.';
    if (_isFailedStatus(upper)) return '호출을 처리하지 못했어요.';
    return '간호사 호출을 보냈어요.';
  }

  String _nurseCallSubtitleForStatus(String? status) {
    final upper = status?.toUpperCase() ?? '';
    if (upper.contains('DISPATCHED') || upper.contains('IN_PROGRESS')) {
      return '잠시만 기다려 주세요.';
    }
    if (_isCompletedStatus(upper)) return '필요하면 다시 호출할 수 있어요.';
    if (_isFailedStatus(upper)) return '호출을 처리하지 못했어요. 가까운 의료진에게 직접 알려 주세요.';
    return '곧 도움을 받을 수 있도록 전달했어요.';
  }

  String _nurseCallAvatarState(String? status) {
    final upper = status?.toUpperCase() ?? '';
    if (upper.contains('DISPATCHED') || upper.contains('IN_PROGRESS')) {
      return ArmiAvatarState.moving;
    }
    if (_isCompletedStatus(upper)) return ArmiAvatarState.confirm;
    if (_isFailedStatus(upper)) return ArmiAvatarState.confused;
    return ArmiAvatarState.alert; // CREATED/PENDING/초기 접수 → alert (대기 중)
  }

  Future<void> _forceResetHome() async {
    _isRobotMissionFlowActive = false;
    _isNurseCallFlowActive = false;
    _isReturnHomeFlowActive = false;
    _isSendingReturnHome = false;
    _isQuickPutBackFlowActive = false;
    _isSendingQuickPutBack = false;
    _selectedPutBackItemLabel = null;
    _isDirectInputModeActive = false;
    _selectedAction = null;
    _activeNurseCallId = null;
    _isRobotStopped = false;
    _executingMoveTimer?.cancel();
    _executingMoveTimer = null;
    _clearActiveMission();
    _textController.clear();
    _textFocusNode.unfocus();
    await _switchState(
      avatarState: ArmiAvatarState.idle,
      title: _homePromptTitle,
      subtitle: '필요한 항목을 선택하거나 말씀해 주세요.',
      panelMode: _PanelMode.actions,
    );
  }

  Future<void> _cancelActiveMission() async {
    final missionId = _activeMissionId;

    if (missionId == null || _isCancelingMission) {
      return;
    }

    if (!_isCancelableMissionStatus(_activeMissionStatus)) {
      const notCancelableMessage = '이미 종료된 요청이거나 취소할 수 없는 상태예요.';
      _appendConversationMessage(isUser: false, text: notCancelableMessage);
      await _speakThenRestartConversationListening(notCancelableMessage);
      return;
    }

    if (mounted) {
      setState(() {
        _isCancelingMission = true;
      });
    }

    try {
      await _repository.cancelMission(
        missionId: missionId,
        cancelReason: '환자가 요청을 취소함',
      );

      if (mounted) {
        setState(() {
          _clearActiveMission();
        });
      } else {
        _clearActiveMission();
      }

      const canceledMessage = '요청을 취소했어요. 또 필요한 게 있으면 말씀해 주세요.';
      _appendConversationMessage(isUser: false, text: canceledMessage);
      await _speakThenRestartConversationListening(canceledMessage);
    } catch (error, stackTrace) {
      debugPrint('[UI FLOW] mission cancel failed: $error');
      debugPrintStack(stackTrace: stackTrace);

      final subtitle = error is ArmiApiException &&
              (error.code == 'INVALID_STATUS_TRANSITION' ||
                  error.code == 'MISSION_ALREADY_CLOSED' ||
                  error.statusCode == 409)
          ? '이미 종료된 요청이거나 취소할 수 없는 상태예요.'
          : '잠시 후 다시 시도해 주세요.';

      _appendConversationMessage(isUser: false, text: subtitle);
      await _speakThenRestartConversationListening(subtitle);
    } finally {
      if (mounted) {
        setState(() {
          _isCancelingMission = false;
        });
      } else {
        _isCancelingMission = false;
      }
    }
  }

  Future<void> _sendRobotEmergencyStop() async {
    final missionId = _activeMissionId;
    final robotId = ArmiTabletSessionStore.robotId;

    debugPrint('[EmergencyStop] button pressed');
    debugPrint('[EmergencyStop] robotId=${robotId ?? ''}');

    if (robotId == null || robotId.isEmpty) {
      _appendConversationMessage(
        isUser: false,
        text: '로봇 정보를 확인할 수 없어요.',
      );
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: '로봇 정보를 확인할 수 없어요.',
        subtitle: '잠시 후 다시 시도해 주세요.',
      );
      return;
    }

    debugPrint('[EmergencyStop] button pressed missionId=$missionId');

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) {
        return AlertDialog(
          title: const Text('로봇을 즉시 정지할까요?'),
          content: const Text('현재 수행 중인 로봇 동작을 중지합니다.'),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(false),
              child: const Text('취소'),
            ),
            FilledButton(
              onPressed: () => Navigator.of(dialogContext).pop(true),
              style: FilledButton.styleFrom(
                backgroundColor: const Color(0xFFD92D20),
              ),
              child: const Text('정지'),
            ),
          ],
        );
      },
    );

    if (confirmed != true || !mounted) {
      return;
    }

    debugPrint('[EmergencyStop] confirm accepted');

    setState(() {
      _isSendingEmergencyStop = true;
    });

    try {
      await _repository.emergencyStopRobot(robotId: robotId);
      debugPrint('[EmergencyStop] rest fallback success');
      if (mounted) {
        setState(() {
          _isRobotStopped = true;
        });
      } else {
        _isRobotStopped = true;
      }
      _appendConversationMessage(
        isUser: false,
        text: '로봇 정지 명령을 보냈어요.',
      );
      await _switchState(
        avatarState: ArmiAvatarState.alert,
        title: '로봇 정지 명령을 보냈어요.',
        subtitle: '안전을 위해 로봇 동작을 멈추고 있어요.',
      );
    } on ArmiApiException catch (e) {
      debugPrint('[EmergencyStop] rest fallback failed error=$e');
      final title = '로봇 정지에 실패했어요.';
      final subtitle = switch (e.code) {
        'ROBOT_NOT_FOUND' => '로봇 정보를 찾을 수 없어요.',
        'ACTIVE_MISSION_NOT_FOUND' => '현재 진행 중인 미션이 없어요.',
        'CONTROL_PC_UNAVAILABLE' => '로봇 제어 PC에 연결할 수 없어요.',
        'CONTROL_PC_TIMEOUT' => '로봇 제어 PC 응답이 지연되고 있어요.',
        _ => '잠시 후 다시 시도해 주세요.',
      };
      _appendConversationMessage(isUser: false, text: '$title $subtitle');
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: title,
        subtitle: subtitle,
      );
    } catch (error, stackTrace) {
      debugPrint('[EmergencyStop] rest fallback failed error=$error');
      debugPrintStack(stackTrace: stackTrace);
      _appendConversationMessage(
        isUser: false,
        text: '정지 명령 전송에 실패했어요. 다시 시도해 주세요.',
      );
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: '정지 명령 전송에 실패했어요.',
        subtitle: '잠시 후 다시 시도해 주세요.',
      );
    } finally {
      if (mounted) {
        setState(() {
          _isSendingEmergencyStop = false;
        });
      } else {
        _isSendingEmergencyStop = false;
      }
    }
  }

  Future<void> _enterConversationMode({bool animated = true}) async {
    if (_isConversationMode || _isEnteringConversationMode) {
      unawaited(_loadSessionMessagesIfNeeded());
      return;
    }

    _isEnteringConversationMode = true;
    if (mounted) {
      setState(() {
        _isConversationMode = true;
      });
    }

    unawaited(_loadSessionMessagesIfNeeded());

    if (animated) {
      await Future<void>.delayed(const Duration(milliseconds: 440));
    }

    _isEnteringConversationMode = false;
  }

  Future<void> _exitConversationMode({bool animated = true}) async {
    _textFocusNode.unfocus();
    _conversationVoiceRestartTimer?.cancel();
    _shouldKeepListeningInConversation = false;
    _consecutiveSttFailures = 0;
    await _voiceEngine.stop();

    if (mounted) {
      setState(() {
        _isConversationMode = false;
        _isDirectInputModeActive = false;
        _conversationPanelState = _ConversationPanelState.collapsed;
      });
    }

    if (animated) {
      await Future<void>.delayed(const Duration(milliseconds: 440));
    }

    await _forceResetHome();
    await _startWakeWordListening();
  }

  Future<void> _handleConversationClose() async {
    _isBusy = false;
    _isConversationVoiceLoopActive = false;
    _isWakeWordHandling = false;
    _conversationVoiceRestartTimer?.cancel();
    await _exitConversationMode();
    // _exitConversationMode의 _forceResetHome/_switchState가 완료된 뒤에
    // 플래그를 세워야 초기 리셋이 막히지 않는다.
    _userClosedConversation = true;
  }

  Future<void> _collapseConversationSheet() async {
    _textFocusNode.unfocus();
    _requestCollapseConversationSheet();
    if (mounted) {
      setState(() {
        _conversationPanelState = _ConversationPanelState.collapsed;
      });
    }
  }

  void _requestCollapseConversationSheet() {
    if (!mounted) return;
    setState(() {
      _conversationCollapseRequestId++;
    });
  }

  Future<void> _handleVoiceRequestPressed() async {
    _userClosedConversation = false;
    _shouldKeepListeningInConversation = true;
    await _enterConversationMode();

    await _switchState(
      avatarState: ArmiAvatarState.idle,
      title: '대화할 준비가 됐어요.',
      subtitle: '필요한 것을 말씀해 주세요.',
      panelMode: _PanelMode.voice,
    );

    await _startVoiceFlow();
  }

  Future<void> _handleWakeWordTriggered({
    String? wakeWordPromptTitle,
    String? wakeWordPromptSubtitle,
  }) async {
    _shouldKeepListeningInConversation = true;
    await _enterConversationMode();
    await _startVoiceFlow(
      wakeWordPromptTitle: wakeWordPromptTitle ?? '네, 듣고 있어요.',
      wakeWordPromptSubtitle:
          wakeWordPromptSubtitle ?? '필요한 것을 말씀해 주세요.',
    );
  }

  Future<void> _handleDirectInputPressed() async {
    _shouldKeepListeningInConversation = false;
    _conversationVoiceRestartTimer?.cancel();
    await _enterConversationMode();
    await _openDirectInput();
  }

  Future<void> _handleRailAction(_QuickAction action) async {
    // 백그라운드 처리 중이어도 즉시 중단하고 퀵 화면으로 이동한다.
    _isBusy = false;
    _userClosedConversation = false;
    _isConversationVoiceLoopActive = false;
    if (_isConversationMode) {
      await _exitConversationMode(animated: false);
    }
    await _openAction(action);
  }

  void _onConversationSheetDragChanged(double extent) {
    final nextState = extent >= 0.5
        ? _ConversationPanelState.expanded
        : _ConversationPanelState.collapsed;
    if (_conversationPanelState == nextState || !mounted) return;
    setState(() {
      _conversationPanelState = nextState;
    });
  }

  void _appendConversationMessage({
    required bool isUser,
    required String text,
    String? id,
    DateTime? createdAt,
  }) {
    final trimmed = text.trim();
    if (trimmed.isEmpty) {
      return;
    }

    final last = _conversationMessages.isEmpty
        ? null
        : _conversationMessages.last;
    if (last != null && last.text == trimmed && last.isUser == isUser) {
      return;
    }

    final now = createdAt ?? DateTime.now();
    _mergeConversationMessages([
      ArmiConversationMessage(
        id: id ?? now.microsecondsSinceEpoch.toString(),
        text: trimmed,
        isUser: isUser,
        createdAt: now,
      ),
    ]);

    // 대화 시트는 환자가 직접 스크롤할 때만 펼쳐진다. 자동 펼침 제거.

    if (mounted) {
      setState(() {});
    }
  }

  /// requestStatus COMPLETED 후 session messages가 아직 비어 있을 경우를 위한 fallback.
  /// AI 응답(latestResponseText)만 대화창에 추가한다.
  /// 사용자 발화는 _handleRequestFlow 진입 전에 이미 추가되었으므로 여기서는 생략한다.
  void _appendLatestMessageFallbackFromStatus(dynamic status) {
    try {
      final aiText = (status.latestResponseText as String?)?.trim();
      final requestId = status.requestId as int?;

      debugPrint('[SESSION MESSAGES] fallback aiText="$aiText" requestId=$requestId');

      if (aiText != null && aiText.isNotEmpty && !_isSystemStatusText(aiText)) {
        _appendConversationMessage(
          isUser: false,
          text: aiText,
          id: requestId != null ? 'request_${requestId}_ai' : null,
          createdAt: DateTime.now(),
        );
      }
    } catch (error) {
      debugPrint('[SESSION MESSAGES] fallback error: $error');
    }
  }

  Future<void> _initializeWakeWord() async {
    try {
      await _wakeWordEngine.initialize();
      await _startWakeWordListening();
    } catch (error, stackTrace) {
      debugPrint('[ARMI WakeWord] initialize failed: $error');
      debugPrintStack(stackTrace: stackTrace);
    }
  }

  Future<void> _startWakeWordListening() async {
    if (!mounted || _isBusy || _isWakeWordHandling || _wakeWordEngine.isListening) {
      return;
    }

    try {
      await _wakeWordEngine.startListening(
        onWakeWordDetected: _handleWakeWordDetected,
      );
      debugPrint('[ARMI WakeWord] listening started');
    } catch (error, stackTrace) {
      debugPrint('[ARMI WakeWord] start failed: $error');
      debugPrintStack(stackTrace: stackTrace);
    }
  }

  Future<void> _navigateToVoiceTraining() async {
    // 학습 화면 진입 전 웨이크워드 중지
    if (_wakeWordEngine.isListening) await _wakeWordEngine.stopListening();

    if (!mounted) return;
    await Navigator.push<void>(
      context,
      TossPageRoute(page: const ArmiSpeakerEnrollmentScreen(fromHome: true)),
    );

    if (!mounted) return;
    // 등록 화면은 record 패키지(네이티브 AudioRecord)로 마이크를 점유한다.
    // 화면 dispose 시 _recorder.dispose()가 비동기(fire-and-forget)로 마이크를
    // 해제하므로, 즉시 SpeechRecognizer(웨이크워드)를 재시작하면 마이크를
    // 잡지 못해 무음으로 실패한다(= 추가 학습 후 웨이크워드 먹통의 원인).
    // 네이티브 오디오 자원이 완전히 해제되도록 대기한 뒤 재시작한다.
    await Future<void>.delayed(const Duration(milliseconds: 1000));
    if (!mounted) return;
    unawaited(_startWakeWordListening());
  }

  String? _consumeWakeWordCommandText() {
    final engine = _wakeWordEngine;
    if (engine is NativeAndroidWakeWordEngine) {
      return engine.consumeLastDetectedCommandText();
    }
    return null;
  }

  Uint8List? _consumeWakeWordAudioBytes() {
    final engine = _wakeWordEngine;
    if (engine is NativeAndroidWakeWordEngine) {
      return engine.consumeLastDetectedAudioBytes();
    }
    return null;
  }

  Future<void> _handleWakeWordDetected() async {
    if (!mounted || _isWakeWordHandling) {
      return;
    }

    _userClosedConversation = false;
    _isWakeWordHandling = true;
    // "아미야" 는 순수 웨이크워드로만 사용한다.
    // 함께 인식된 commandText / 웨이크워드 오디오는 버퍼만 비우고 사용하지 않는다.
    _consumeWakeWordCommandText();
    _consumeWakeWordAudioBytes();
    debugPrint('[ARMI WakeWord] detected (wake-word only)');

    if (_wakeWordEngine.isListening) await _wakeWordEngine.stopListening();

    try {
      // 웨이크워드 감지 즉시 "네" 응답
      await _speakSystemOrMissionMessage('네');

      // 항상 깨끗한 후속 청취로 진입한다. 이후 발화에 대해서만 발화자 검증.
      debugPrint('[ARMI WakeWord] wake-word only → start command STT');
      await _handleWakeWordTriggered(
        wakeWordPromptTitle: '네, 듣고 있어요.',
        wakeWordPromptSubtitle: '필요한 것을 말씀해 주세요.',
      );
    } catch (error, stackTrace) {
      debugPrint('[ARMI WakeWord] handling failed: $error');
      debugPrintStack(stackTrace: stackTrace);
    } finally {
      _isWakeWordHandling = false;
      // 엔진을 사전에 중지했으므로 서브 함수(shouldResumeWakeWord=false)가
      // 재시작을 생략한다. 바쁘지 않을 때 여기서 확실히 재시작한다.
      if (mounted && !_isBusy && !_wakeWordEngine.isListening) {
        await _startWakeWordListening();
      }
    }
  }

  /// 명령 발화 구간: AudioRecord(VAD) 캡처 → 화자 검증 + Google STT 병렬 → 요청 처리.
  /// SpeechRecognizer는 사용하지 않는다.
  Future<void> _startVoiceFlow({
    String? wakeWordPromptTitle,
    String? wakeWordPromptSubtitle,
    bool isFollowUp = false,
  }) async {
    if (_isBusy) return;
    if (isFollowUp && _isConversationVoiceLoopActive) return;
    _isBusy = true;
    _isConversationVoiceLoopActive = true;
    final shouldResumeWakeWord = _wakeWordEngine.isListening;
    var sttFailed = false;
    try {
      if (_wakeWordEngine.isListening) {
        await _wakeWordEngine.stopListening();
        debugPrint('[VOICE FLOW] wake word stopped for command capture');
      }

      await _switchState(
        avatarState: ArmiAvatarState.listening,
        title: wakeWordPromptTitle ?? '듣고 있어요',
        subtitle: wakeWordPromptSubtitle ?? '천천히 말씀해 주세요.',
        panelMode: _PanelMode.voice,
      );

      // ── 1. VAD 캡처 (AudioRecord 단독) ────────────────────────────────
      debugPrint('[VOICE FLOW] captureWithVad start t=${DateTime.now().millisecondsSinceEpoch}');
      final captureResult = await _nativeSpeakerVerClient.captureWithVad(
        maxMs: 6000,
        minMs: 800,
        silenceMs: 1000,
        rmsThreshold: 0.01,
      );
      debugPrint(
        '[VOICE FLOW] captureWithVad done '
        'durationMs=${captureResult.durationMs} '
        'sampleCount=${captureResult.sampleCount} '
        'rms=${captureResult.rms.toStringAsFixed(4)} '
        'error=${captureResult.error}',
      );

      if (!captureResult.success || captureResult.sampleCount < 800) {
        sttFailed = true;
        _consecutiveSttFailures++;
        if (_consecutiveSttFailures == 1) {
          debugPrint('[VOICE FLOW] 1st capture miss → silent re-listen');
          return;
        }
        if (_consecutiveSttFailures >= 3) {
          _consecutiveSttFailures = 0;
          _shouldKeepListeningInConversation = false;
          await _exitConversationMode();
          return;
        }
        const retryMessage = '잘 듣지 못했어요. 다시 한 번 말씀해 주세요.';
        _appendConversationMessage(isUser: false, text: retryMessage);
        await _speakAssistantMessage(retryMessage);
        await _switchState(
          avatarState: ArmiAvatarState.confused,
          title: '음성을\n이해하지 못했어요.',
          subtitle: '다시 한 번 말씀해 주세요.',
          panelMode: _PanelMode.voice,
        );
        return;
      }

      // ── 2. 화자 검증 + Google STT 병렬 실행 ──────────────────────────
      debugPrint('[VOICE FLOW] parallel: speaker verify + Google STT t=${DateTime.now().millisecondsSinceEpoch}');
      final patientId =
          ArmiTabletSessionStore.patientId?.toString() ??
          ArmiTabletSessionStore.tabletId;

      // 화자 검증 시작 (Kotlin ONNX — 비동기 백그라운드)
      final verifyFuture = _runSpeakerVerificationOnCaptured(patientId);

      // LINEAR16 변환 후 Google STT 시작 (HTTP — 비동기)
      final linear16 = await _nativeSpeakerVerClient.getLastCapturedLinear16();
      final sttFuture = _googleSttClient.transcribe(
        linear16,
        sampleRate: captureResult.sampleRate > 0 ? captureResult.sampleRate : 16000,
      );

      // 둘 다 완료 대기
      final speakerVerified = await verifyFuture;
      final transcript = await sttFuture;

      debugPrint(
        '[REQUEST GATE] speakerVerified=$speakerVerified '
        'transcript="${transcript ?? ''}" '
        't=${DateTime.now().millisecondsSinceEpoch}',
      );

      // ── 3. 화자 검증 게이트 ─────────────────────────────────────────
      if (!speakerVerified) {
        sttFailed = true;
        _consecutiveSttFailures++;
        debugPrint('[SPEAKER VERIFY] REJECTED → abort');
        const rejMsg = '목소리를 확인하지 못했어요. 다시 말씀해 주세요.';
        _appendConversationMessage(isUser: false, text: rejMsg);
        // "목소리 인식 실패"는 말하는 중(speaking)이 아닌 이해안됨(confused)으로 읽는다.
        if (mounted && _isConversationMode) {
          try {
            await _setAvatarState(ArmiAvatarState.confused);
            await _voiceEngine.speak(rejMsg);
          } catch (_) {}
        }
        await _switchState(
          avatarState: ArmiAvatarState.confused,
          title: '목소리를\n확인하지 못했어요.',
          subtitle: '다시 한 번 말씀해 주세요.',
          panelMode: _PanelMode.voice,
        );
        return;
      }

      // ── 4. STT 결과 게이트 ──────────────────────────────────────────
      if (transcript == null || transcript.trim().isEmpty) {
        sttFailed = true;
        _consecutiveSttFailures++;
        if (_consecutiveSttFailures == 1) {
          debugPrint('[VOICE FLOW] 1st STT miss → silent re-listen');
          return;
        }
        if (_consecutiveSttFailures >= 3) {
          _consecutiveSttFailures = 0;
          _shouldKeepListeningInConversation = false;
          await _exitConversationMode();
          return;
        }
        const retryMessage = '잘 듣지 못했어요. 다시 한 번 말씀해 주세요.';
        _appendConversationMessage(isUser: false, text: retryMessage);
        await _speakAssistantMessage(retryMessage);
        await _switchState(
          avatarState: ArmiAvatarState.confused,
          title: '음성을\n이해하지 못했어요.',
          subtitle: '다시 한 번 말씀해 주세요.',
          panelMode: _PanelMode.voice,
        );
        return;
      }

      // ── 5. 성공 → 요청 처리 ─────────────────────────────────────────
      _consecutiveSttFailures = 0;
      debugPrint('[VOICE FLOW] OK transcript="$transcript"');
      _appendConversationMessage(isUser: true, text: transcript.trim());
      await _handleRequestFlow(
        inputType: 'VOICE',
        utterance: transcript.trim(),
        quickActionCode: null,
        thinkingTitle: '요청을 이해했어요.',
        thinkingSubtitle: '요청을 전달하고 있어요.',
      );
    } finally {
      _isConversationVoiceLoopActive = false;
      _isBusy = false;
      if (mounted && shouldResumeWakeWord) {
        await _startWakeWordListening();
      }
      if (sttFailed &&
          mounted &&
          _isConversationMode &&
          _shouldKeepListeningInConversation &&
          !_isDirectInputModeActive) {
        _scheduleConversationVoiceRestart(
          delay: _consecutiveSttFailures == 1
              ? const Duration(milliseconds: 150)
              : const Duration(milliseconds: 500),
        );
      }
    }
  }

  /// 마지막 캡처된 오디오로 화자 검증을 수행한다.
  /// 프로파일 없음·오류 시 true(허용) 반환 — 서비스 중단 방지.
  Future<bool> _runSpeakerVerificationOnCaptured(String? patientId) async {
    if (patientId == null) {
      debugPrint('[SPEAKER VERIFY] patientId null → pass');
      return true;
    }
    try {
      final hasProfile =
          await _nativeSpeakerVerClient.hasEmbeddingVoiceProfile(patientId);
      if (!hasProfile) {
        debugPrint('[SPEAKER VERIFY] no profile → pass');
        return true;
      }
      final result =
          await _nativeSpeakerVerClient.verifyCapturedVoiceProfile(patientId);
      debugPrint(
        '[SPEAKER VERIFY] ${result.accepted ? "ACCEPTED" : "REJECTED"} '
        'score=${result.score.toStringAsFixed(4)} '
        'threshold=${result.threshold.toStringAsFixed(2)} '
        'reason=${result.reason}',
      );
      return result.accepted;
    } catch (e) {
      debugPrint('[SPEAKER VERIFY] error → pass: $e');
      return true;
    }
  }

  /// TTS 전용 — 대화 목록 append 없이 음성으로만 읽어준다.
  ///
  /// append가 필요한 호출부에서는 이 메서드를 호출하기 전에
  /// [_appendConversationMessage]를 직접 호출해야 한다.
  Future<void> _speakAssistantMessage(String text) async {
    if (!mounted || !_isConversationMode) return;
    try {
      await _setAvatarState(ArmiAvatarState.speaking);
      await _voiceEngine.speak(text);
    } catch (error) {
      debugPrint('[ARMI TTS] speak failed: $error');
    } finally {
      if (mounted && _isConversationMode && !_isDirectInputModeActive) {
        await _setAvatarState(ArmiAvatarState.idle);
      }
    }
  }

  /// 대화 모드 여부와 무관하게 TTS를 재생하는 시스템/미션 전용 메서드.
  ///
  /// - [_isConversationMode] 가드 없음 → 퀵버튼·로봇 미션 흐름에서 사용 가능
  /// - STT 재시작 없음 → 대화창이 갑자기 열리는 부작용 없음
  Future<void> _speakSystemOrMissionMessage(String text) async {
    if (!mounted) return;
    // 사용자가 X를 눌러 대화창을 닫은 이후에는 테서렉트가 반응하지 않는다.
    if (_userClosedConversation) return;
    try {
      await _setAvatarState(ArmiAvatarState.speaking);
      await _voiceEngine.speak(text);
    } catch (error) {
      debugPrint('[ARMI TTS] speak failed: $error');
    } finally {
      if (mounted) {
        await _setAvatarState(ArmiAvatarState.idle);
      }
    }
  }

  /// 서버 session messages를 갱신한 뒤 최신 assistant 메시지를
  /// [_speakSystemOrMissionMessage]로 읽는다.
  ///
  /// [_isConversationMode] 가드 없음. STT 재시작 없음.
  /// 읽을 메시지가 없거나 이미 읽은 메시지면 무음으로 넘어간다.
  Future<void> _speakLatestAssistantMessageNoConversation() async {
    final message = await _refreshAndGetLatestAssistantMessage();
    if (!_shouldSpeakAssistantMessage(message)) return;
    _lastSpokenAssistantMessageId = message!.id;
    await _speakSystemOrMissionMessage(message.text);
  }

  /// TTS 완료 후 STT 재시작을 예약한다.
  ///
  /// - TTS 재생 전: 진행 중인 STT 타이머를 취소하고 음성 엔진을 중단해 마이크를 닫는다.
  /// - TTS 완료 후: 즉시 listening 상태로 전환(목소리 듣는 모션)하고 STT 재시작을 예약한다.
  /// 직접입력 모드이거나, 루프 플래그가 꺼져 있거나, 대화 모드를 벗어나면 재시작하지 않는다.
  Future<void> _speakThenRestartConversationListening(
    String message, {
    Duration restartDelay = const Duration(milliseconds: 700),
  }) async {
    if (!mounted || !_isConversationMode) return;

    // TTS 시작 전: 진행 중인 STT 재시작 타이머 취소 + 마이크 중단
    _conversationVoiceRestartTimer?.cancel();
    await _voiceEngine.stop();

    await _speakAssistantMessage(message);

    if (!mounted || !_isConversationMode) return;
    if (!_shouldKeepListeningInConversation) return;
    if (_isDirectInputModeActive) return;

    // TTS 완료 즉시 듣기 모션 표시 (restartDelay 대기 없이 즉시)
    await _switchState(
      avatarState: ArmiAvatarState.listening,
      title: '듣고 있어요',
      subtitle: '천천히 말씀해 주세요.',
      panelMode: _PanelMode.voice,
    );

    _scheduleConversationVoiceRestart(delay: restartDelay);
  }

  /// [delay] 후에 후속 STT를 시작하도록 예약한다.
  void _scheduleConversationVoiceRestart({
    Duration delay = const Duration(milliseconds: 700),
  }) {
    _conversationVoiceRestartTimer?.cancel();
    if (!mounted) return;
    if (!_isConversationMode) return;
    if (!_shouldKeepListeningInConversation) return;
    if (_isDirectInputModeActive) return;
    if (_isRobotMissionFlowActive || _isNurseCallFlowActive) {
      debugPrint('[UI FLOW] skip voice restart: flow active');
      return;
    }
    _conversationVoiceRestartTimer = Timer(delay, () {
      if (!mounted) return;
      if (!_isConversationMode) return;
      if (!_shouldKeepListeningInConversation) return;
      if (_isConversationVoiceLoopActive || _isBusy) return;
      if (_isDirectInputModeActive) return;
      unawaited(_startVoiceFlow(isFollowUp: true));
    });
  }

  // ── 대화창 필터 & 서버 메시지 기반 TTS ─────────────────────────────────────

  /// 상태 안내 시스템 문구인지 판별한다.
  ///
  /// 해당 문구는 대화창과 TTS에서 제외되고 상태 패널/아바타에만 표시된다.
  bool _isSystemStatusText(String text) {
    final trimmed = text.trim();
    return trimmed == '요청을 접수했어요. 처리 상태를 확인하고 있어요.' ||
        trimmed == '요청이 완료됐어요. 또 필요한 게 있으면 말씀해 주세요.' ||
        trimmed == '요청을 처리하고 있어요.' ||
        trimmed == '잠시만 기다려 주세요.';
  }

  /// 대화창에 표시해야 할 메시지인지 판별한다.
  bool _shouldShowConversationMessage({
    required bool isUser,
    required String text,
  }) {
    if (text.trim().isEmpty) return false;
    if (isUser) return true;
    return !_isSystemStatusText(text);
  }

  /// 현재 [_conversationMessages]에서 가장 최근 assistant 메시지를 반환한다.
  ArmiConversationMessage? _latestAssistantMessage() {
    for (final message in _conversationMessages.reversed) {
      if (!message.isUser) return message;
    }
    return null;
  }

  /// 서버에서 session messages를 강제 갱신한 뒤 최신 assistant 메시지를 반환한다.
  Future<ArmiConversationMessage?> _refreshAndGetLatestAssistantMessage() async {
    await _loadSessionMessagesIfNeeded(force: true);
    if (!mounted) return null;
    return _latestAssistantMessage();
  }

  /// [message]를 TTS로 읽어도 되는지 판별한다.
  bool _shouldSpeakAssistantMessage(ArmiConversationMessage? message) {
    if (message == null) return false;
    if (message.isUser) return false;
    if (message.id == _lastSpokenAssistantMessageId) return false;
    final text = message.text.trim();
    if (text.isEmpty) return false;
    if (_isSystemStatusText(text)) return false;
    return true;
  }

  /// 서버 session messages를 갱신한 뒤 최신 assistant 메시지를 TTS로 읽고
  /// 대화 루프를 재시작한다.
  ///
  /// 읽을 메시지가 없거나 이미 읽은 메시지면 바로 루프만 재시작한다.
  Future<void> _speakLatestAssistantMessageThenRestart({
    Duration restartDelay = const Duration(milliseconds: 700),
  }) async {
    final message = await _refreshAndGetLatestAssistantMessage();
    if (!_shouldSpeakAssistantMessage(message)) {
      _scheduleConversationVoiceRestart(delay: restartDelay);
      return;
    }
    _lastSpokenAssistantMessageId = message!.id;
    await _speakThenRestartConversationListening(
      message.text,
      restartDelay: restartDelay,
    );
  }

  Future<void> _openAction(_QuickAction action) async {
    if (action.apiCode == 'TEXT') {
      await _handleDirectInputPressed();
      return;
    }
    _selectedAction = action;
    await _switchState(
      avatarState: ArmiAvatarState.confirm,
      title: '${action.label} 요청',
      subtitle: action.confirmText,
      panelMode: _PanelMode.quickConfirm,
    );
  }

  Future<void> _runQuickActionFlow() async {
    if (_isBusy) return;
    final action = _selectedAction;
    if (action == null) return;
    _isBusy = true;
    _userClosedConversation = false;

    // 웨이크워드 루프를 일시 정지 — 요청 처리 중 오감지 방지
    final shouldResumeWakeWord = _wakeWordEngine.isListening;
    if (_wakeWordEngine.isListening) await _wakeWordEngine.stopListening();

    final isToilet = action.apiCode == 'TOILET';
    debugPrint('[QUICK ACTION] label=${action.label} code=${action.apiCode} inputType=TOUCH');

    // 사용자 발화를 대화 내역에 즉시 추가
    _appendConversationMessage(isUser: true, text: action.utterance);

    try {
      await _handleRequestFlow(
        inputType: 'QUICK_BUTTON',
        utterance: action.utterance,
        quickActionCode: action.apiCode,
        thinkingTitle: isToilet ? '간호사를 호출하고 있어요.' : '요청을 확인하고 있어요.',
        thinkingSubtitle: isToilet ? '화장실 이동 도움을 요청하고 있어요.' : '잠시만 기다려 주세요.',
        action: action,
      );
    } finally {
      _isBusy = false;
      if (mounted && shouldResumeWakeWord && !_wakeWordEngine.isListening) {
        unawaited(_startWakeWordListening());
      }
    }
  }

  Future<void> _openDirectInput() async {
    _isDirectInputModeActive = true;
    _textController.clear();
    await _switchState(
      avatarState: ArmiAvatarState.idle,
      title: '직접 입력',
      subtitle: '필요한 내용을 입력해 주세요.',
      panelMode: _PanelMode.directInput,
    );
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _textFocusNode.requestFocus();
    });
  }

  Future<void> _submitDirectInput() async {
    if (_isBusy) return;
    final text = _textController.text.trim();
    if (text.isEmpty) {
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: '입력이 필요해요',
        subtitle: '요청 내용을 다시 입력해 주세요.',
      );
      return;
    }

    final isSearch =
        text.contains('날씨') || text.contains('뉴스') || text.contains('정보');
    _isBusy = true;
    _userClosedConversation = false;
    // 입력창을 즉시 비워 연속 입력 UX를 제공한다.
    _textController.clear();
    try {
      _appendConversationMessage(
        isUser: true,
        text: text,
      );
      await _handleRequestFlow(
        inputType: 'TEXT',
        utterance: text,
        quickActionCode: null,
        thinkingTitle: isSearch ? '정보를 조회하고 있어요.' : '입력한 요청을 확인하고 있어요.',
        thinkingSubtitle: isSearch ? '필요한 정보를 찾고 있어요.' : '잠시만 기다려 주세요.',
      );
    } finally {
      _isBusy = false;
      // 직접입력 모드가 유지 중이면 입력창에 포커스를 다시 돌려준다.
      if (_isDirectInputModeActive && mounted) {
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted && _isDirectInputModeActive) {
            _textFocusNode.requestFocus();
          }
        });
      }
    }
  }

  Future<void> _triggerEmergency() async {
    if (_isBusy) return;

    // 이미 진행 중인 호출이 있으면 중복 전송 방지
    if (_isNurseCallFlowActive || _activeNurseCallId != null) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('이미 간호사 호출이 진행 중입니다.'),
            duration: Duration(seconds: 2),
          ),
        );
      }
      return;
    }

    _isBusy = true;
    _userClosedConversation = false;
    debugPrint('[EmergencyActionUI] emergency call pressed');
    debugPrint('[UI FLOW] nurse call started');
    try {
      await _switchState(
        avatarState: ArmiAvatarState.thinking,
        title: '긴급 호출을 전송하고 있어요.',
        subtitle: '잠시만 기다려 주세요.',
        panelMode: _PanelMode.emergency,
      );

      if (!_hasTabletSession()) {
        await _switchState(
          avatarState: ArmiAvatarState.confused,
          title: '기기 연결이 필요해요.',
          subtitle: '태블릿 연결 상태를 먼저 확인해 주세요.',
        );
        return;
      }

      final nurseCallRes = await _repository.createNurseCall(
        tabletId: ArmiTabletSessionStore.tabletId!,
        request: const CreateNurseCallReqDto(
          priority: 'EMERGENCY',
          missionId: null,
          requestText: '긴급 도움이 필요합니다',
        ),
      );
      debugPrint('[UI FLOW] nurse call created id=${nurseCallRes.nurseCallId}');
      if (mounted) {
        setState(() {
          _activeNurseCallId = nurseCallRes.nurseCallId;
          _isNurseCallFlowActive = true;
        });
      } else {
        _activeNurseCallId = nurseCallRes.nurseCallId;
        _isNurseCallFlowActive = true;
      }
      await _switchState(
        avatarState: ArmiAvatarState.alert,
        title: '긴급 호출이 전달됐어요.',
        subtitle: '의료진에게 긴급 알림을 보냈어요. 잠시만 기다려 주세요.',
      );
    } catch (error, stackTrace) {
      debugPrint('[UI FLOW] nurse call failed: $error');
      debugPrintStack(stackTrace: stackTrace);
      if (_isAgentUnavailable(error)) {
        debugPrint('[UI FLOW] agent unavailable, do not move to progress');
        await _switchState(
          avatarState: ArmiAvatarState.confused,
          title: '요청 처리 서버가 아직 준비되지 않았어요.',
          subtitle: '잠시 후 다시 시도해 주세요.',
        );
        return;
      }
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: '간호사 호출을 보내지 못했어요.',
        subtitle: '가까운 보호자나 의료진에게 알려 주세요.',
      );
    } finally {
      _isBusy = false;
    }
  }

  // ── Return Home ────────────────────────────────────────────────────────────

  Future<void> _triggerReturnHome() async {
    if (_isSendingReturnHome || _isReturnHomeFlowActive) return;
    if (_isBusy) return;

    _isSendingReturnHome = true;
    debugPrint('[ReturnHome] return home pressed');

    try {
      await _switchState(
        avatarState: ArmiAvatarState.thinking,
        title: '로봇팔 복귀 요청 중...',
        subtitle: '잠시만 기다려 주세요.',
      );

      if (!_hasTabletSession()) {
        await _switchState(
          avatarState: ArmiAvatarState.confused,
          title: '기기 연결이 필요해요.',
          subtitle: '태블릿 연결 상태를 먼저 확인해 주세요.',
        );
        return;
      }

      final res = await _repository.returnHome(
        tabletId: ArmiTabletSessionStore.tabletId!,
        reason: 'User requested return home',
      );
      debugPrint('[ReturnHome] API success missionId=${res.missionId}');

      if (mounted) {
        setState(() {
          _isReturnHomeFlowActive = true;
          _activeMissionId = res.missionId;
        });
      } else {
        _isReturnHomeFlowActive = true;
        _activeMissionId = res.missionId;
      }

      _subscribeMissionIfNeeded(res.missionId);

      await _switchState(
        avatarState: ArmiAvatarState.moving,
        title: '로봇팔이 기본 위치로 이동 중입니다.',
        subtitle: '완료되면 알려드릴게요.',
      );
    } on ArmiApiException catch (e) {
      debugPrint('[ReturnHome] API error ${e.statusCode} ${e.code}: ${e.message}');
      final message = _returnHomeErrorMessage(e);
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: message,
        subtitle: '잠시 후 다시 시도해 주세요.',
      );
    } catch (error, stackTrace) {
      debugPrint('[ReturnHome] failed: $error');
      debugPrintStack(stackTrace: stackTrace);
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: '로봇팔 복귀 요청에 실패했습니다.',
        subtitle: '네트워크 상태를 확인하거나 다시 시도해 주세요.',
      );
    } finally {
      _isSendingReturnHome = false;
    }
  }

  String _returnHomeErrorMessage(ArmiApiException e) {
    switch (e.code) {
      case 'ROBOT_BUSY':
        return '현재 로봇이 다른 작업을 수행 중입니다.';
      case 'RETURN_HOME_ALREADY_IN_PROGRESS':
        return '이미 기본 위치로 복귀 중입니다.';
      default:
        switch (e.statusCode) {
          case 401:
            return '인증이 만료되었습니다. 다시 로그인해 주세요.';
          case 403:
            return '해당 태블릿에서 사용할 수 없는 기능입니다.';
          case 503:
            return '로봇 제어 PC가 연결되어 있지 않습니다.';
          case 404:
            return '연결된 로봇이 없습니다.';
          default:
            return '로봇팔 복귀 요청에 실패했습니다.';
        }
    }
  }

  // ── Quick Put-Back ─────────────────────────────────────────────────────────

  Future<void> _triggerQuickPutBack(String itemCode, String itemLabel) async {
    if (_isSendingQuickPutBack || _isQuickPutBackFlowActive) return;
    if (_isBusy) return;
    if (!_hasTabletSession()) return;

    _isSendingQuickPutBack = true;
    _selectedPutBackItemLabel = itemLabel;
    debugPrint('[QuickPutBack] itemCode=$itemCode label=$itemLabel');

    await _switchState(
      avatarState: ArmiAvatarState.moving,
      title: '$itemLabel 반납 중',
      subtitle: '로봇팔이 물건을 원래 위치로 가져다드리고 있어요.',
      panelMode: _PanelMode.voice,
    );

    try {
      if (!_hasTabletSession()) {
        await _switchState(
          avatarState: ArmiAvatarState.confused,
          title: '기기 연결이 필요해요.',
          subtitle: '태블릿 연결 상태를 먼저 확인해 주세요.',
          panelMode: _PanelMode.actions,
        );
        return;
      }

      final res = await _repository.quickPutBack(
        tabletId: ArmiTabletSessionStore.tabletId!,
        itemCode: itemCode,
      );

      debugPrint('[QuickPutBack] missionId=${res.missionId}');

      if (mounted) {
        setState(() {
          _isQuickPutBackFlowActive = true;
          _activeMissionId = res.missionId;
        });
      } else {
        _isQuickPutBackFlowActive = true;
        _activeMissionId = res.missionId;
      }

      _subscribeMissionIfNeeded(res.missionId);
    } on ArmiApiException catch (e) {
      debugPrint('[QuickPutBack] API error ${e.statusCode} ${e.code}: ${e.message}');
      _selectedPutBackItemLabel = null;
      final message = _quickPutBackErrorMessage(e);
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: message,
        subtitle: '잠시 후 다시 시도해 주세요.',
        panelMode: _PanelMode.actions,
      );
    } catch (error, stackTrace) {
      debugPrint('[QuickPutBack] failed: $error');
      debugPrintStack(stackTrace: stackTrace);
      _selectedPutBackItemLabel = null;
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: '반납 요청에 실패했습니다.',
        subtitle: '네트워크 상태를 확인하거나 다시 시도해 주세요.',
        panelMode: _PanelMode.actions,
      );
    } finally {
      _isSendingQuickPutBack = false;
    }
  }

  String _quickPutBackErrorMessage(ArmiApiException e) {
    switch (e.code) {
      case 'ROBOT_BUSY':
        return '현재 로봇이 다른 작업을 수행 중입니다.';
      case 'ITEM_NOT_FOUND':
        return '해당 물건을 찾을 수 없습니다.';
      default:
        switch (e.statusCode) {
          case 401:
            return '인증이 만료되었습니다. 다시 로그인해 주세요.';
          case 403:
            return '해당 태블릿에서 사용할 수 없는 기능입니다.';
          case 503:
            return '로봇 제어 PC가 연결되어 있지 않습니다.';
          case 404:
            return '연결된 로봇이 없습니다.';
          default:
            return '반납 요청에 실패했습니다.';
        }
    }
  }

  // ── White card surface ─────────────────────────────────────────────────────
  /// 패널 공통 컨테이너 — 흰색 솔리드 카드 스타일
  Future<void> _handleRequestFlow({
    required String inputType,
    required String utterance,
    required String? quickActionCode,
    required String thinkingTitle,
    required String thinkingSubtitle,
    _QuickAction? action,
  }) async {
    if (!_hasTabletSession()) {
      await _switchState(
        avatarState: ArmiAvatarState.confused,
        title: '기기 연결이 필요해요.',
        subtitle: '태블릿 연결 상태를 먼저 확인해 주세요.',
      );
      return;
    }

    await _switchState(
      avatarState: ArmiAvatarState.thinking,
      title: thinkingTitle,
      subtitle: thinkingSubtitle,
    );

    try {
      if (mounted) {
        setState(_clearActiveMission);
      } else {
        _clearActiveMission();
      }

      final created = await _repository.createPatientRequest(
        tabletId: ArmiTabletSessionStore.tabletId!,
        request: CreatePatientRequestReqDto(
          inputType: inputType,
          utterance: utterance,
          quickActionCode: quickActionCode,
        ),
      );

      if (mounted) {
        setState(() {
          _activeSessionId = created.sessionId > 0 ? created.sessionId : null;
        });
      } else {
        _activeSessionId = created.sessionId > 0 ? created.sessionId : null;
      }
      ArmiTabletSessionStore.sessionId = _activeSessionId;
      if (_activeSessionId != null) {
        _subscribeSessionIfNeeded(_activeSessionId!);
      }

      debugPrint('[UI FLOW] request created only, not completed');
      await _switchState(
        avatarState: ArmiAvatarState.confirm,
        title: '요청을 접수했어요.',
        subtitle: '처리 상태를 확인하고 있어요.',
      );

      final status = await _repository.fetchRequestStatus(created.requestId);
      debugPrint('[UI FLOW] request status loaded');

      if (status.sessionId > 0) {
        _activeSessionId = status.sessionId;
        ArmiTabletSessionStore.sessionId = status.sessionId;
      }

      // ── UX flow 결정 ──
      final firstMission = status.derivedMissions.isNotEmpty
          ? status.derivedMissions.first
          : null;
      final hasNurseCall = (status.nurseCallId ?? 0) > 0 ||
          (status.nurseCallStatus?.isNotEmpty ?? false);
      final flowType = hasNurseCall
          ? _RequestUxFlowType.nurseCall
          : _resolveUxFlowType(
              intent: firstMission?.intent,
              taskType: firstMission?.taskType,
              quickActionCode: quickActionCode,
            );
      debugPrint('[UI FLOW] flowType=$flowType');

      // ── 실패 처리 ──
      if (_isFailedStatus(status.requestStatus)) {
        debugPrint('[UI FLOW] failed status confirmed');
        if (quickActionCode == 'TOILET') {
          const failedMessage = '간호사 호출을 보내지 못했어요. 가까운 보호자나 의료진에게 알려 주세요.';
          await _autoCancelCurrentRequestAfterFailure(
            userMessage: failedMessage,
            tryCancelMission: false,
          );
          await _speakSystemOrMissionMessage(failedMessage);
        } else {
          const failedMessage = '요청을 처리하지 못했어요. 로봇 상태를 확인하거나 다시 시도해 주세요.';
          await _autoCancelCurrentRequestAfterFailure(
            userMessage: failedMessage,
            tryCancelMission: false,
          );
          await _speakSystemOrMissionMessage(failedMessage);
        }
        return;
      }

      // ── 간호사 호출 흐름 ──
      if (flowType == _RequestUxFlowType.nurseCall) {
        if (mounted) {
          setState(() {
            _isNurseCallFlowActive = true;
          });
        } else {
          _isNurseCallFlowActive = true;
        }
        await _switchState(
          avatarState: _nurseCallAvatarState(status.nurseCallStatus),
          title: _nurseCallTitleForStatus(status.nurseCallStatus),
          subtitle: _nurseCallSubtitleForStatus(status.nurseCallStatus),
          panelMode: _PanelMode.emergency,
        );
        return;
      }

      // ── 완료 처리 ──
      // robotMission 플로우는 requestStatus 가 dispatch 시점에 COMPLETED 로 마킹되므로
      // request 레벨 완료 판단을 건너뛰고 mission 상태로 판단한다.
      if (_isCompletedStatus(status.requestStatus) &&
          flowType != _RequestUxFlowType.robotMission) {
        if (mounted) {
          setState(() {
            _selectedAction = null;
            _clearActiveMission();
          });
        } else {
          _selectedAction = null;
          _clearActiveMission();
        }
        debugPrint('[UI FLOW] completed status confirmed');

        // latestUserText/latestResponseText를 fallback으로 먼저 표시
        _appendLatestMessageFallbackFromStatus(status);

        // 서버 session messages로 정합성 보정
        await _loadSessionMessagesIfNeeded(force: true);

        await _switchState(
          avatarState: ArmiAvatarState.idle,
          title: '대화할 준비가 됐어요.',
          subtitle: '필요한 게 있으면 이어서 말씀해 주세요.',
          panelMode: _isDirectInputModeActive ? _PanelMode.directInput : _PanelMode.voice,
        );
        if (!_isDirectInputModeActive) {
          await _speakLatestAssistantMessageThenRestart(
            restartDelay: const Duration(milliseconds: 700),
          );
        }
        return;
      }

      // ── 로봇 미션 흐름 ──
      if (status.derivedMissions.isNotEmpty) {
        final missionId = status.derivedMissions.first.missionId;
        final mission = await _repository.fetchMissionState(missionId);
        debugPrint('[UI FLOW] mission state loaded');

        if (mounted) {
          setState(() {
            _activeMissionId = missionId;
            _activeMissionStatus = mission.missionStatus;
            _activeSessionId = mission.sessionId > 0 ? mission.sessionId : _activeSessionId;
          });
        } else {
          _activeMissionId = missionId;
          _activeMissionStatus = mission.missionStatus;
          _activeSessionId = mission.sessionId > 0 ? mission.sessionId : _activeSessionId;
        }
        ArmiTabletSessionStore.sessionId = _activeSessionId;
        if (_activeSessionId != null) {
          _subscribeSessionIfNeeded(_activeSessionId!);
        }
        _subscribeMissionIfNeeded(missionId);
        unawaited(_loadSessionMessagesIfNeeded(force: true));

        if (_isCompletedStatus(mission.missionStatus) ||
            _isCompletedStatus(mission.taskStatus)) {
          if (mounted) {
            setState(() {
              _selectedAction = null;
              _clearActiveMission();
              _isRobotMissionFlowActive = false;
            });
          } else {
            _selectedAction = null;
            _clearActiveMission();
            _isRobotMissionFlowActive = false;
          }
          debugPrint('[UI FLOW] completed status confirmed');
          await _switchState(
            avatarState: ArmiAvatarState.idle,
            title: '대화할 준비가 됐어요.',
            subtitle: '필요한 게 있으면 이어서 말씀해 주세요.',
            panelMode: _PanelMode.voice,
          );
          await _speakLatestAssistantMessageThenRestart(
            restartDelay: const Duration(milliseconds: 700),
          );
          return;
        }

        if (_isFailedStatus(mission.missionStatus) ||
            _isFailedStatus(mission.taskStatus)) {
          if (mounted) {
            setState(() {
              _isRobotMissionFlowActive = false;
            });
          } else {
            _isRobotMissionFlowActive = false;
          }
          debugPrint('[UI FLOW] failed status confirmed');
          const failedMessage = '요청을 처리하지 못했어요. 다시 한 번 말씀해 주세요.';
          await _autoCancelCurrentRequestAfterFailure(
            userMessage: failedMessage,
          );
          await _speakThenRestartConversationListening(failedMessage);
          return;
        }

        // in-progress 미션
        if (flowType == _RequestUxFlowType.robotMission) {
          if (mounted) {
            setState(() {
              _isRobotMissionFlowActive = true;
            });
          } else {
            _isRobotMissionFlowActive = true;
          }
        }

        _applyMissionUiState(
          missionId: missionId,
          missionStatus: mission.missionStatus,
          taskStatus: mission.taskStatus,
        );
        _scheduleConversationVoiceRestart();
        return;
      }

      // ── 대화 폴백 ──
      if (mounted) {
        setState(_clearActiveMission);
      } else {
        _clearActiveMission();
      }

      await _switchState(
        avatarState: ArmiAvatarState.thinking,
        title: '요청을 처리하고 있어요.',
        subtitle: '잠시만 기다려 주세요.',
      );
      _scheduleConversationVoiceRestart();
    } catch (error, stackTrace) {
      debugPrint('[UI FLOW] request failed: $error');
      debugPrintStack(stackTrace: stackTrace);

      if (_isAgentUnavailable(error)) {
        debugPrint('[UI FLOW] agent unavailable, auto cancel current flow');
        const unavailableMessage =
            '요청 처리 서버가 아직 준비되지 않았어요. 잠시 후 다시 시도해 주세요.';
        await _autoCancelCurrentRequestAfterFailure(
          userMessage: unavailableMessage,
        );
        await _speakThenRestartConversationListening(unavailableMessage);
        return;
      }

      // 이전 요청이 처리 중인 경우(409) — 취소 없이 안내만
      if (error is ArmiApiException && error.statusCode == 409) {
        debugPrint('[UI FLOW] 409 conflict, previous request still active');
        const conflictMessage = '이전 요청을 처리하고 있어요. 잠시만 기다려 주세요.';
        _appendConversationMessage(isUser: false, text: conflictMessage);
        await _speakThenRestartConversationListening(conflictMessage);
        return;
      }

      // 502 — Agent 응답 파싱 오류
      if (error is ArmiApiException &&
          (error.statusCode == 502 ||
              error.code == 'AGENT_CLIENT_502_INVALID_RESPONSE')) {
        debugPrint('[UI FLOW] 502 agent invalid response');
        if (quickActionCode == 'TOILET') {
          const failedMessage = '간호사 호출을 보내지 못했어요. 가까운 보호자나 의료진에게 알려 주세요.';
          await _autoCancelCurrentRequestAfterFailure(userMessage: failedMessage);
          await _speakSystemOrMissionMessage(failedMessage);
        } else {
          const failedMessage = '요청을 처리하지 못했어요. 로봇 상태를 확인하거나 다시 시도해 주세요.';
          await _autoCancelCurrentRequestAfterFailure(userMessage: failedMessage);
          await _speakSystemOrMissionMessage(failedMessage);
        }
        return;
      }

      if (quickActionCode == 'TOILET') {
        const failedMessage = '간호사 호출을 보내지 못했어요. 가까운 보호자나 의료진에게 알려 주세요.';
        await _autoCancelCurrentRequestAfterFailure(userMessage: failedMessage);
        await _speakSystemOrMissionMessage(failedMessage);
      } else if (quickActionCode != null) {
        // 퀵버튼(로봇 미션) 실패 — STT 재시작 없음
        const failedMessage = '요청을 처리하지 못했어요. 로봇 상태를 확인하거나 다시 시도해 주세요.';
        await _autoCancelCurrentRequestAfterFailure(userMessage: failedMessage);
        await _speakSystemOrMissionMessage(failedMessage);
      } else {
        // 일반 conversation 실패 — STT 재시작 허용
        const failedMessage = '요청을 처리하지 못했어요. 다시 한 번 말씀해 주세요.';
        await _autoCancelCurrentRequestAfterFailure(userMessage: failedMessage);
        await _speakThenRestartConversationListening(failedMessage);
      }
    }
  }

  Widget _whiteSurface({
    required Widget child,
    double radius = 32,
    EdgeInsets padding = const EdgeInsets.all(28),
  }) {
    final br = BorderRadius.circular(radius);
    return Container(
      decoration: BoxDecoration(
        borderRadius: br,
        color: _surfaceGlassColor,
        border: Border.all(color: _borderColor, width: 1.25),
        boxShadow: const [
          BoxShadow(
            color: Color(0x0F000000),
            blurRadius: 24,
            offset: Offset(0, 10),
          ),
          BoxShadow(
            color: Color(0x10446EAA),
            blurRadius: 42,
            offset: Offset(0, 22),
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: br,
        child: Padding(
          padding: padding,
          child: child,
        ),
      ),
    );
  }

  // ── Left navigation rail ───────────────────────────────────────────────────
  /// 사선 컷팅된 흰색 세로 rail 패널 (CustomClipper 사용)
  Widget _leftNavigationRail({
    required double railWidth,
    required double railHeight,
    required double iconBtnSize,
    required Color accent,
  }) {
    return ClipPath(
      clipper: _RailClipper(
        chamfer: (railWidth * 0.22).clamp(18.0, 28.0),
        cornerRadius: 10.0,
      ),
      child: Container(
        width: railWidth,
        height: railHeight,
        decoration: BoxDecoration(
          color: _surfaceColor,
          boxShadow: const [
            BoxShadow(
              color: Color(0x12000000),
              blurRadius: 22,
              offset: Offset(4, 8),
            ),
            BoxShadow(
              color: Color(0x144C8EDB),
              blurRadius: 34,
              offset: Offset(8, 18),
            ),
          ],
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            for (int i = 0; i < _actions.length; i++) ...[
              _railIconButton(
                action: _actions[i],
                isActive: (_panelMode == _PanelMode.quickConfirm &&
                        _selectedAction == _actions[i]) ||
                    (_panelMode == _PanelMode.directInput &&
                        _actions[i].label == '직접입력'),
                btnSize: iconBtnSize,
                accent: accent,
              ),
              if (i < _actions.length - 1) ...[
                SizedBox(height: (iconBtnSize * 0.14).clamp(10.0, 14.0)),
                Center(
                  child: Container(
                    width: railWidth * 0.45,
                    height: 1.2,
                    decoration: BoxDecoration(
                      color: _isNightMode
                          ? const Color(0xFF2D3F55)
                          : const Color(0xFFD0DCE8),
                      borderRadius: BorderRadius.circular(1),
                    ),
                  ),
                ),
                SizedBox(height: (iconBtnSize * 0.14).clamp(10.0, 14.0)),
              ],
            ],
          ],
        ),
      ),
    );
  }

  Widget _railIconButton({
    required _QuickAction action,
    required bool isActive,
    required double btnSize,
    required Color accent,
  }) {
    return _ArmiPressButton(
      onTap: () => unawaited(_handleRailAction(action)),
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        curve: Curves.easeOutCubic,
        width: btnSize,
        height: btnSize,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          // 활성: accent 연한 배경 / 비활성: 투명 (border 없음)
          color: isActive
              ? accent.withValues(alpha: 0.13)
              : Colors.transparent,
          boxShadow: isActive
              ? [
                  BoxShadow(
                    color: accent.withValues(alpha: 0.24),
                    blurRadius: 16,
                    spreadRadius: -2,
                    offset: const Offset(0, 4),
                  ),
                ]
              : null,
        ),
        child: Icon(
          action.icon,
          size: btnSize * 0.52,
          // 활성: accent 색상 / 비활성: 차분한 슬레이트 블루
          color: isActive
              ? accent
              : (_isNightMode ? const Color(0xFF94A3B8) : const Color(0xFF5C6E86)),
        ),
      ),
    );
  }

  // ── Panel label ────────────────────────────────────────────────────────────

  Widget _panelLabel(String text, double labelSize) {
    return Text(
      text,
      style: TextStyle(
        fontSize: labelSize,
        fontWeight: FontWeight.w700,
        color: _isNightMode
            ? const Color(0xFF64748B)
            : ArmiColors.clinicalBlue.withValues(alpha: 0.60),
        letterSpacing: 0.8,
      ),
    );
  }

  // ── Decision buttons ───────────────────────────────────────────────────────

  Widget _decisionButtons({
    required String leftLabel,
    required VoidCallback onLeft,
    required String rightLabel,
    required VoidCallback onRight,
    required double buttonHeight,
    required double buttonTextSize,
    required Color accent,
  }) {
    return Row(
      children: [
        Expanded(
          child: SizedBox(
            height: buttonHeight,
            child: OutlinedButton(
              onPressed: onLeft,
              style: OutlinedButton.styleFrom(
                foregroundColor: _secondaryTextColor,
                side: BorderSide(
                  color: _isNightMode
                      ? const Color(0xFF2D4A6A)
                      : const Color(0xFFD6E2F0),
                  width: 1.4,
                ),
                backgroundColor: _surfaceColor,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(22),
                ),
                elevation: 0,
              ),
              child: Text(
                leftLabel,
                maxLines: 1,
                softWrap: false,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: buttonTextSize,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: SizedBox(
            height: buttonHeight,
            child: FilledButton(
              onPressed: onRight,
              style: FilledButton.styleFrom(
                backgroundColor: accent,
                foregroundColor: Colors.white,
                elevation: 0,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(22),
                ),
              ),
              child: Text(
                rightLabel,
                maxLines: 1,
                softWrap: false,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: buttonTextSize,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ),
        ),
      ],
    );
  }

  // ── Left dynamic panel ─────────────────────────────────────────────────────

  Widget _buildLeftPanel({
    required double titleSize,
    required double bodySize,
    required double labelSize,
    required double buttonTextSize,
    required double buttonHeight,
    required Color accent,
  }) {
    return AnimatedSwitcher(
      duration: const Duration(milliseconds: 640),
      switchInCurve: Curves.easeOutCubic,
      switchOutCurve: Curves.easeInCubic,
      transitionBuilder: (child, animation) => FadeTransition(
        opacity: animation,
        child: SlideTransition(
          position: Tween<Offset>(
            begin: const Offset(0.0, 0.04),
            end: Offset.zero,
          ).animate(animation),
          child: child,
        ),
      ),
      child: KeyedSubtree(
        key: ValueKey(_panelMode),
        child: _panelContent(
          titleSize: titleSize,
          bodySize: bodySize,
          labelSize: labelSize,
          buttonTextSize: buttonTextSize,
          buttonHeight: buttonHeight,
          accent: accent,
        ),
      ),
    );
  }

  Widget _panelContent({
    required double titleSize,
    required double bodySize,
    required double labelSize,
    required double buttonTextSize,
    required double buttonHeight,
    required Color accent,
  }) {
    switch (_panelMode) {
      case _PanelMode.actions:
        return _idlePanel(
          titleSize: titleSize,
          bodySize: bodySize,
          labelSize: labelSize,
          buttonTextSize: buttonTextSize,
          buttonHeight: buttonHeight,
          accent: accent,
        );
      case _PanelMode.quickConfirm:
        return _confirmPanel(
          titleSize: titleSize,
          bodySize: bodySize,
          labelSize: labelSize,
          buttonTextSize: buttonTextSize,
          buttonHeight: buttonHeight,
          accent: accent,
        );
      case _PanelMode.voice:
        return _voicePanel(
          titleSize: titleSize,
          bodySize: bodySize,
          labelSize: labelSize,
          buttonTextSize: buttonTextSize,
          buttonHeight: buttonHeight,
          accent: accent,
        );
      case _PanelMode.directInput:
        return _directInputPanel(
          titleSize: titleSize,
          bodySize: bodySize,
          labelSize: labelSize,
          buttonTextSize: buttonTextSize,
          buttonHeight: buttonHeight,
          accent: accent,
        );
      case _PanelMode.emergency:
        return _emergencyPanel(
          titleSize: titleSize,
          bodySize: bodySize,
          labelSize: labelSize,
          buttonTextSize: buttonTextSize,
          buttonHeight: buttonHeight,
          accent: accent,
        );
      case _PanelMode.putBack:
        return _putBackPanel(
          titleSize: titleSize,
          bodySize: bodySize,
          labelSize: labelSize,
          buttonTextSize: buttonTextSize,
          buttonHeight: buttonHeight,
          accent: accent,
        );
    }
  }

  // ── Panel: idle (actions) ──────────────────────────────────────────────────

  Widget _idlePanel({
    required double titleSize,
    required double bodySize,
    required double labelSize,
    required double buttonTextSize,
    required double buttonHeight,
    required Color accent,
  }) {
    return _whiteSurface(
      radius: 30,
      padding: const EdgeInsets.fromLTRB(28, 26, 28, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _panelLabel('대기 중', labelSize),
          const SizedBox(height: 10),
          Text(
            _homePromptTitle,
            maxLines: 2,
            style: TextStyle(
              fontSize: titleSize,
              fontWeight: FontWeight.w900,
              height: 1.35,
              color: _primaryTextColor,
              letterSpacing: -1.0,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            '왼쪽 버튼을 눌러\n필요한 항목을 요청하세요.',
            maxLines: 3,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: bodySize,
              fontWeight: FontWeight.w600,
              height: 1.45,
              color: _secondaryTextColor,
            ),
          ),
          const Spacer(),
          SizedBox(
            height: buttonHeight,
            width: double.infinity,
            child: OutlinedButton.icon(
              onPressed: _handleVoiceRequestPressed,
              icon: Icon(Icons.mic_rounded, size: buttonTextSize + 2),
              label: Text(
                '음성으로 요청',
                maxLines: 1,
                softWrap: false,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: buttonTextSize,
                  fontWeight: FontWeight.w800,
                ),
              ),
              style: OutlinedButton.styleFrom(
                foregroundColor: accent,
                side: BorderSide(
                  color: accent.withValues(alpha: 0.50),
                  width: 1.4,
                ),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(22),
                ),
                backgroundColor: accent.withValues(alpha: 0.06),
              ),
            ),
          ),
          const SizedBox(height: 10),
          SizedBox(
            height: buttonHeight,
            width: double.infinity,
            child: OutlinedButton.icon(
              onPressed: _isBusy
                  ? null
                  : () => setState(() => _panelMode = _PanelMode.putBack),
              icon: Icon(Icons.replay_rounded, size: buttonTextSize + 2),
              label: Text(
                '물건 반납하기',
                maxLines: 1,
                softWrap: false,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: buttonTextSize,
                  fontWeight: FontWeight.w800,
                ),
              ),
              style: OutlinedButton.styleFrom(
                foregroundColor: const Color(0xFF44B08F),
                side: BorderSide(
                  color: const Color(0xFF44B08F).withValues(alpha: 0.50),
                  width: 1.4,
                ),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(22),
                ),
                backgroundColor: const Color(0xFF44B08F).withValues(alpha: 0.06),
              ),
            ),
          ),
          const SizedBox(height: 10),
          SizedBox(
            height: buttonHeight * 0.70,
            width: double.infinity,
            child: TextButton.icon(
              onPressed: _isBusy ? null : _navigateToVoiceTraining,
              icon: Icon(
                Icons.record_voice_over_rounded,
                size: buttonTextSize,
              ),
              label: Text(
                '음성 학습 추가하기',
                maxLines: 1,
                softWrap: false,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: buttonTextSize * 0.82,
                  fontWeight: FontWeight.w700,
                ),
              ),
              style: TextButton.styleFrom(
                foregroundColor: _isNightMode
                    ? const Color(0xFF94A3B8)
                    : const Color(0xFF5C6E86),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(18),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  // ── Panel: put-back ───────────────────────────────────────────────────────

  static const List<(String, String, IconData)> _putBackItems = [
    ('CELL_PHONE', '핸드폰', Icons.smartphone_rounded),
    ('REMOTE_CONTROL', '리모컨', Icons.settings_remote_rounded),
    ('CUP', '컵', Icons.local_cafe_rounded),
    ('TISSUE', '휴지', Icons.inventory_2_rounded),
    ('COMB', '빗', Icons.face_retouching_natural_rounded),
    ('DRINKS', '음료', Icons.local_drink_rounded),
    ('BOTTLES', '병', Icons.water_drop_rounded),
    ('ORANGES', '귤', Icons.circle_rounded),
  ];

  Widget _putBackPanel({
    required double titleSize,
    required double bodySize,
    required double labelSize,
    required double buttonTextSize,
    required double buttonHeight,
    required Color accent,
  }) {
    const putBackGreen = Color(0xFF44B08F);
    return _whiteSurface(
      radius: 30,
      padding: const EdgeInsets.fromLTRB(28, 26, 28, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(child: _panelLabel('물건 반납하기', labelSize)),
              GestureDetector(
                onTap: _isBusy
                    ? null
                    : () => setState(() => _panelMode = _PanelMode.actions),
                child: Icon(
                  Icons.close_rounded,
                  size: labelSize + 4,
                  color: _secondaryTextColor,
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            '반납할 물건을 선택하세요.',
            style: TextStyle(
              fontSize: bodySize,
              fontWeight: FontWeight.w600,
              height: 1.4,
              color: _secondaryTextColor,
            ),
          ),
          const SizedBox(height: 14),
          Expanded(
            child: GridView.count(
              crossAxisCount: 2,
              mainAxisSpacing: 10,
              crossAxisSpacing: 10,
              childAspectRatio: 2.2,
              physics: const NeverScrollableScrollPhysics(),
              children: _putBackItems.map((item) {
                final (code, label, icon) = item;
                return OutlinedButton.icon(
                  onPressed: (_isBusy || _isSendingQuickPutBack)
                      ? null
                      : () => _triggerQuickPutBack(code, label),
                  icon: Icon(icon, size: buttonTextSize + 1),
                  label: Text(
                    label,
                    maxLines: 1,
                    softWrap: false,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: buttonTextSize * 0.88,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: putBackGreen,
                    side: BorderSide(
                      color: putBackGreen.withValues(alpha: 0.45),
                      width: 1.2,
                    ),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(18),
                    ),
                    backgroundColor: putBackGreen.withValues(alpha: 0.05),
                  ),
                );
              }).toList(),
            ),
          ),
        ],
      ),
    );
  }

  // ── Panel: quick confirm ───────────────────────────────────────────────────

  Widget _confirmPanel({
    required double titleSize,
    required double bodySize,
    required double labelSize,
    required double buttonTextSize,
    required double buttonHeight,
    required Color accent,
  }) {
    if (_selectedAction == null) return const SizedBox.shrink();
    return _whiteSurface(
      radius: 30,
      padding: const EdgeInsets.fromLTRB(28, 26, 28, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _panelLabel('요청 확인', labelSize),
          const SizedBox(height: 10),
          Text(
            _statusTitle,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: titleSize,
              fontWeight: FontWeight.w900,
              height: 1.35,
              color: _primaryTextColor,
              letterSpacing: -1.0,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            _statusSubtitle,
            maxLines: 3,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: bodySize,
              fontWeight: FontWeight.w600,
              height: 1.45,
              color: _secondaryTextColor,
            ),
          ),
          const Spacer(),
          _decisionButtons(
            leftLabel: '취소하기',
            onLeft: _forceResetHome,
            rightLabel: '전달하기',
            onRight: _runQuickActionFlow,
            buttonHeight: buttonHeight,
            buttonTextSize: buttonTextSize,
            accent: accent,
          ),
        ],
      ),
    );
  }

  // ── Panel: voice ───────────────────────────────────────────────────────────

  Widget _voicePanel({
    required double titleSize,
    required double bodySize,
    required double labelSize,
    required double buttonTextSize,
    required double buttonHeight,
    required Color accent,
  }) {
    return _whiteSurface(
      radius: 30,
      padding: const EdgeInsets.fromLTRB(28, 26, 28, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _panelLabel('음성 요청', labelSize),
          const SizedBox(height: 10),
          Text(
            _statusTitle,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: titleSize,
              fontWeight: FontWeight.w900,
              height: 1.35,
              color: _primaryTextColor,
              letterSpacing: -1.0,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            _statusSubtitle,
            maxLines: 3,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: bodySize,
              fontWeight: FontWeight.w600,
              height: 1.45,
              color: _secondaryTextColor,
            ),
          ),
          const Spacer(),
          _decisionButtons(
            leftLabel: '닫기',
            onLeft: _forceResetHome,
            rightLabel: '중지',
            onRight: _forceResetHome,
            buttonHeight: buttonHeight,
            buttonTextSize: buttonTextSize,
            accent: accent,
          ),
        ],
      ),
    );
  }

  // ── Panel: direct input ────────────────────────────────────────────────────

  Widget _directInputPanel({
    required double titleSize,
    required double bodySize,
    required double labelSize,
    required double buttonTextSize,
    required double buttonHeight,
    required Color accent,
  }) {
    return _whiteSurface(
      radius: 30,
      padding: const EdgeInsets.fromLTRB(28, 26, 28, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _panelLabel('직접 입력', labelSize),
          const SizedBox(height: 14),
          Expanded(
            child: TextField(
              controller: _textController,
              focusNode: _textFocusNode,
              expands: true,
              minLines: null,
              maxLines: null,
              style: TextStyle(
                fontSize: bodySize,
                fontWeight: FontWeight.w600,
                color: _primaryTextColor,
              ),
              decoration: InputDecoration(
                hintText: '필요한 내용을 입력해 주세요.',
                hintStyle: TextStyle(
                  fontSize: bodySize - 2,
                  color: _isNightMode
                      ? const Color(0xFF64748B)
                      : ArmiColors.textMuted,
                ),
                filled: true,
                fillColor: _isNightMode
                    ? const Color(0xFF1A2744)
                    : const Color(0xFFF0F5FB),
                contentPadding: const EdgeInsets.all(18),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(20),
                  borderSide: BorderSide(color: _borderColor),
                ),
                enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(20),
                  borderSide: BorderSide(color: _borderColor),
                ),
                focusedBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(20),
                  borderSide: BorderSide(color: accent, width: 1.4),
                ),
              ),
            ),
          ),
          const SizedBox(height: 14),
          _decisionButtons(
            leftLabel: '홈',
            onLeft: _forceResetHome,
            rightLabel: '전달하기',
            onRight: _submitDirectInput,
            buttonHeight: buttonHeight,
            buttonTextSize: buttonTextSize,
            accent: accent,
          ),
        ],
      ),
    );
  }

  // ── Panel: emergency ───────────────────────────────────────────────────────

  Widget _emergencyPanel({
    required double titleSize,
    required double bodySize,
    required double labelSize,
    required double buttonTextSize,
    required double buttonHeight,
    required Color accent,
  }) {
    return _whiteSurface(
      radius: 30,
      padding: const EdgeInsets.fromLTRB(28, 26, 28, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _panelLabel('긴급 호출', labelSize),
          const SizedBox(height: 10),
          Text(
            _statusTitle,
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: titleSize,
              fontWeight: FontWeight.w900,
              height: 1.35,
              color: _primaryTextColor,
              letterSpacing: -1.0,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            _statusSubtitle,
            maxLines: 3,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: bodySize,
              fontWeight: FontWeight.w600,
              height: 1.45,
              color: _secondaryTextColor,
            ),
          ),
          const Spacer(),
          _decisionButtons(
            leftLabel: '닫기',
            onLeft: _forceResetHome,
            rightLabel: '확인',
            onRight: _forceResetHome,
            buttonHeight: buttonHeight,
            buttonTextSize: buttonTextSize,
            accent: accent,
          ),
        ],
      ),
    );
  }

  // ── Night mode toggle button ───────────────────────────────────────────────
  Widget _buildNightModeToggle({required double btnSize}) {
    return GestureDetector(
      onTap: _toggleNightMode,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 300),
        curve: Curves.easeOutCubic,
        width: btnSize,
        height: btnSize,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(18),
          color: _isNightMode
              ? Colors.white
              : const Color(0xFFDCE8F8),
          border: Border.all(
            color: _isNightMode
                ? const Color(0xFFD6E4F2)
                : const Color(0xFF7FA4CC),
            width: 1.4,
          ),
          boxShadow: [
            BoxShadow(
              color: _isNightMode
                  ? const Color(0x1A0F172A)
                  : const Color(0x227FA4CC),
              blurRadius: 12,
              offset: const Offset(0, 4),
            ),
          ],
        ),
        child: Center(
          child: Icon(
            _isNightMode
                ? Icons.wb_sunny_rounded
                : Icons.nightlight_outlined,
            size: btnSize * 0.60,
            color: _isNightMode
                ? const Color(0xFF2F5B88)
                : const Color(0xFF2F5B88),
          ),
        ),
      ),
    );
  }

  // ── Emergency button ───────────────────────────────────────────────────────
  /// 우상단 빨간 솔리드 긴급 호출 버튼
  Widget _buildEmergencyButton({
    required double width,
    required double height,
    required double textSize,
  }) {
    final isDisabled = _isNurseCallFlowActive || _activeNurseCallId != null;
    return _ArmiPressButton(
      onTap: _triggerEmergency,
      disabled: isDisabled,
      child: Container(
        width: width,
        height: height,
        padding: const EdgeInsets.symmetric(horizontal: 11),
        decoration: BoxDecoration(
          color: const Color(0x99E53935),
          borderRadius: BorderRadius.circular(24),
          border: Border.all(
            color: const Color(0xFFE53935),
            width: 1.6,
          ),
          boxShadow: const [
            BoxShadow(
              color: Color(0x33E53935),
              blurRadius: 20,
              spreadRadius: -4,
              offset: Offset(0, 8),
            ),
          ],
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              Icons.notifications_active_rounded,
              color: Colors.white,
              size: textSize + 3.2,
            ),
            const SizedBox(width: 8),
            Text(
              '긴급 호출',
              style: TextStyle(
                fontSize: textSize,
                fontWeight: FontWeight.w800,
                color: Colors.white,
                letterSpacing: -0.2,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildRobotEmergencyStopButton({
    required double width,
    required double height,
    required double textSize,
  }) {
    final bool isReturnMode = _isRobotStopped;
    final bool isLoading = isReturnMode
        ? (_isSendingReturnHome || _isReturnHomeFlowActive)
        : _isSendingEmergencyStop;

    return _ArmiPressButton(
      onTap: isLoading
          ? null
          : () => unawaited(
                isReturnMode
                    ? _triggerReturnHome()
                    : _sendRobotEmergencyStop(),
              ),
      disabled: isLoading,
      child: Container(
        width: width,
        height: height,
        padding: const EdgeInsets.symmetric(horizontal: 11),
        decoration: BoxDecoration(
          color: const Color(0x99EAB308),
          borderRadius: BorderRadius.circular(19),
          border: Border.all(
            color: const Color(0xFFEAB308),
            width: 1.6,
          ),
          boxShadow: const [
            BoxShadow(
              color: Color(0x33EAB308),
              blurRadius: 18,
              spreadRadius: -4,
              offset: Offset(0, 8),
            ),
          ],
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (isLoading)
              const SizedBox(
                width: 18,
                height: 18,
                child: CircularProgressIndicator(
                  strokeWidth: 2,
                  valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                ),
              )
            else
              Icon(
                isReturnMode
                    ? Icons.home_rounded
                    : Icons.stop_circle_rounded,
                color: Colors.white,
                size: textSize + 2.4,
              ),
            const SizedBox(width: 6),
            Text(
              isReturnMode ? '복귀' : '로봇 정지',
              style: TextStyle(
                fontSize: textSize,
                fontWeight: FontWeight.w800,
                color: Colors.white,
                letterSpacing: -0.2,
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ── Build ──────────────────────────────────────────────────────────────────

  @override
  Widget build(BuildContext context) {
    final accent = _accentForState(_avatarState);

    return Scaffold(
      backgroundColor: _pageBackgroundColor,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final width = constraints.maxWidth;
            final height = constraints.maxHeight;

            // ── Outer card padding ──────────────────────────────────────────
            final hPad = (width * 0.022).clamp(20.0, 38.0);
            final vPad = (height * 0.026).clamp(20.0, 34.0);
            final contentWidth = width - hPad * 2;
            final contentHeight = height - vPad * 2;

            // ── Rail ────────────────────────────────────────────────────────
            // railLeft   : 화면 좌측 끝에서 약간 띄움 (8px)
            // railWidth  : 사선 컷팅 세로 버튼 패널 너비
            // railTop    : 상단 header 영역 아래 시작 위치
            // railHeight : 패널 높이
            const railLeft = 8.0;
            final railWidth = (contentWidth * 0.075).clamp(84.0, 112.0);
            // railTop:
            // - 기존 0.10 / 70~100은 ARMI + 연결됨 pill과 너무 가까워 겹침이 생김
            // - 0.145 / 106~136으로 내려서 상단 헤더와 안정적으로 분리
            final railTop = (contentHeight * 0.145).clamp(106.0, 136.0);
            final railHeight = (contentHeight * 0.74).clamp(500.0, 670.0);

            // ── Gap between rail / panel / avatar area ──────────────────────
            final gap = (contentWidth * 0.016).clamp(16.0, 24.0);

            // ── Left panel ──────────────────────────────────────────────────
            // leftPanelLeft   : railLeft + rail 너비 + gap
            // leftPanelWidth  : 흰색 카드 패널 너비 (1.5× 체감 확대)
            // leftPanelHeight : railTop 기준 약간 위에서 시작, 독자 높이
            final leftPanelLeft = railLeft + railWidth + gap;
            final leftPanelWidth = (contentWidth * 0.34).clamp(400.0, 540.0);
            // leftPanelTop / leftPanelHeight:
            // - panel은 rail과 같은 시작선으로 맞춤
            // - 면적은 기존 대비 크게 유지하되, 상단 헤더와 겹치지 않게 railTop 기준 배치
            final leftPanelTop = railTop;
            final leftPanelHeight = (contentHeight * 0.74).clamp(500.0, 690.0);

            // ── Main (avatar) area ──────────────────────────────────────────
            // mainAreaLeft  : 패널 우측 끝 + gap
            // mainAreaRight : 오른쪽 여백 제외한 끝
            // mainAreaWidth : 아바타가 배치되는 가로 폭
            final mainAreaLeft = leftPanelLeft + leftPanelWidth + gap;
            final mainAreaRight =
                contentWidth - (contentWidth * 0.03).clamp(28.0, 44.0);
            final mainAreaWidth = mainAreaRight - mainAreaLeft;

            // ── Avatar: fixed in right area ─────────────────────────────────
            // avatarSize    : 아바타 WebView 정사각형 크기
            // avatarCenterX : main area 내 아바타 가로 중심 (0.56 — 약간 오른쪽)
            // avatarCenterY : 세로 중심 (contentHeight × 0.49)
            final avatarSize = (mainAreaWidth * 1.09).clamp(676.0, 1118.0);
            final avatarCenterX = mainAreaLeft + mainAreaWidth * 0.56;
            final avatarCenterY = contentHeight * 0.49;
            final avatarLeft = avatarCenterX - avatarSize / 2;
            final avatarTop = avatarCenterY - avatarSize / 2;

            // ── HUD ring center — fraction of contentWidth ──────────────────
            // rings / halos / platform 이 아바타 중심을 따르도록 전달
            final hudCxf = avatarCenterX / contentWidth;

            // ── Emergency button ─────────────────────────────────────────────
            // 우상단 빨간 솔리드 긴급 호출 버튼 크기
            final emergencyActionsGap =
                (contentWidth * 0.01).clamp(10.0, 13.0);
            final emergencyActionWidth =
                ((contentWidth * 0.115).clamp(132.0, 168.0) + 15.0) * 0.8;
            final emergencyCallActionWidth =
                (emergencyActionWidth + 35.688283) * 0.8;
            final emergencyActionHeight =
                (contentHeight * 0.064).clamp(54.0, 68.0) * 0.8;

            // ── Text sizes ──────────────────────────────────────────────────
            final titleSize = (width * 0.028).clamp(34.0, 44.0);
            final bodySize = (width * 0.017).clamp(22.0, 28.0);
            final labelSize = (width * 0.013).clamp(16.0, 20.0);
            final buttonTextSize = (width * 0.018).clamp(20.0, 26.0);
            final buttonHeight = (contentHeight * 0.082).clamp(68.0, 82.0);

            // ── Rail icon button size ────────────────────────────────────────
            // iconBtnSize : 각 아이콘 버튼 지름 (원형)
            // iconBtnSize:
            // - 좌측 rail 버튼은 아이콘만 남기고 크게 보이게 함
            // - rail 내부 overflow 방지를 위해 68~84 범위로 제한
            final iconBtnSize = (railWidth * 0.84).clamp(68.0, 84.0);

            // ── ARMI logo font size ──────────────────────────────────────────
            final logoSize = (width * 0.028).clamp(34.0, 42.0);

            // ── Connection pill height ───────────────────────────────────────
            final connectionPillHeight =
                (contentHeight * 0.055).clamp(38.0, 46.0);
            final stageOffset = _isConversationMode
                ? const Offset(-0.24, 0)
                : Offset.zero;
            final foregroundOffset = _isConversationMode
                ? const Offset(-0.20, 0)
                : Offset.zero;
            final cardOffset = _isConversationMode
                ? const Offset(-1.35, 0)
                : Offset.zero;
            final railOpacity = _isConversationMode ? 0.82 : 1.0;
            final cardOpacity = 1.0;
            final cardScale = _isConversationMode ? 0.98 : 1.0;
            final conversationAvatarLeft =
                contentWidth * 0.5 - avatarSize / 2;
            final conversationAvatarTop =
                contentHeight * 0.46 - avatarSize / 2;
            final showDirectInputComposer = _isDirectInputModeActive;

            return Padding(
              padding: EdgeInsets.fromLTRB(hPad, vPad, hPad, vPad),
              child: Container(
                decoration: BoxDecoration(
                  color: _pageBackgroundColor,
                  borderRadius: BorderRadius.circular(36),
                  boxShadow: [
                    BoxShadow(
                      color: accent.withValues(alpha: 0.05),
                      blurRadius: 32,
                      offset: const Offset(0, 16),
                    ),
                  ],
                ),
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(36),
                  child: Stack(
                    children: [
                      Positioned.fill(
                        child: Image.asset(
                          'assets/images/armi_hud_background.png',
                          fit: BoxFit.cover,
                          alignment: Alignment.center,
                          filterQuality: FilterQuality.high,
                        ),
                      ),
                      // ── 1. Full-screen HUD background ───────────────────
                      // ArmiHudBackground 자체 애니메이션; accent + ring 중심만 전달
                      Positioned.fill(
                        child: RepaintBoundary(
                          child: AnimatedSlide(
                          duration: const Duration(milliseconds: 680),
                          curve: Curves.easeOutCubic,
                          offset: stageOffset,
                          child: ArmiHudBackground(
                            accent: accent,
                            animationValue: _hudController.value,
                            centerXFactor: _isConversationMode ? 0.74 : hudCxf,
                          // x 양수 → 배경 이미지 오른쪽, y 양수 → 아래
                          // backgroundOffset:
                          // - x: contentWidth 비율 기반. 양수면 배경/HUD 이미지가 오른쪽으로 이동
                          // - y: contentHeight 비율 기반. 양수면 아래로 이동
                          // - 하드코딩 290px 대신 태블릿 크기에 맞는 적응형 값 사용
                            backgroundOffset: Offset(
                              contentWidth * 0.24,
                              contentHeight * 0.08,
                            ),
                          // backgroundScale: 배경 이미지 확대율
                            backgroundScale: 1.35,
                          ),
                          ),
                        ),
                      ),

                      // ── 2a. Blue linear gradient ambience ───────────────
                      // 왼쪽 배경 보정:
                      // - 회색 veil 금지
                      // - 레퍼런스처럼 왼쪽에서 파란 공기감이 들어오고 중앙으로 갈수록 사라짐
                      // - 불투명 색(0xFF...)을 쓰면 회색 커튼처럼 보이므로 alpha가 있는 blue만 사용

                      // ── 2b. Blue radial glow — left panel 영역 ──────────
                      // 패널 뒤쪽에만 국소적인 파란 glow를 추가해 왼쪽 잘림/단절감을 완화

                      // ── 2c. Night mode dark overlay ──────────────────────
                      Positioned.fill(
                        child: IgnorePointer(
                          child: AnimatedOpacity(
                            duration: const Duration(milliseconds: 400),
                            opacity: _isNightMode ? 0.82 : 0.0,
                            child: const ColoredBox(color: Color(0xFF07111F)),
                          ),
                        ),
                      ),

                      // ── 3. Tesseract avatar — fixed, never moves ─────────
                      AnimatedPositioned(
                        duration: const Duration(milliseconds: 680),
                        curve: Curves.easeOutCubic,
                        left: _isConversationMode
                            ? conversationAvatarLeft
                            : avatarLeft,
                        top: _isConversationMode
                            ? conversationAvatarTop
                            : avatarTop,
                        width: avatarSize,
                        height: avatarSize,
                        child: RepaintBoundary(
                          child: ArmiAvatarWebView(
                            key: _avatarKey,
                            initialState: _avatarState,
                          ),
                        ),
                      ),

                      // ── 4. Left navigation rail ──────────────────────────
                      // 사선 컷팅 흰색 세로 패널, 화면 좌측 가장자리에서 8px 띄움
                      Positioned(
                        left: railLeft,
                        top: railTop,
                        width: railWidth,
                        height: railHeight,
                        child: AnimatedSlide(
                          duration: const Duration(milliseconds: 680),
                          curve: Curves.easeOutCubic,
                          offset: foregroundOffset,
                          child: AnimatedOpacity(
                            duration: const Duration(milliseconds: 520),
                            opacity: railOpacity,
                            child: _leftNavigationRail(
                              railWidth: railWidth,
                              railHeight: railHeight,
                              iconBtnSize: iconBtnSize,
                              accent: accent,
                            ),
                          ),
                        ),
                      ),

                      // ── 5. Left dynamic panel ────────────────────────────
                      // 상태별 전환 패널 (흰색 카드); 아바타/HUD는 영향 없음
                      Positioned(
                        left: leftPanelLeft,
                        top: leftPanelTop,
                        width: leftPanelWidth,
                        height: leftPanelHeight,
                        child: AnimatedSlide(
                          duration: const Duration(milliseconds: 680),
                          curve: Curves.easeOutCubic,
                          offset: cardOffset,
                          child: AnimatedScale(
                            duration: const Duration(milliseconds: 680),
                            curve: Curves.easeOutCubic,
                            scale: cardScale,
                            child: AnimatedOpacity(
                              duration: const Duration(milliseconds: 520),
                              opacity: cardOpacity,
                              child: _buildLeftPanel(
                                titleSize: titleSize,
                                bodySize: bodySize,
                                labelSize: labelSize,
                                buttonTextSize: buttonTextSize,
                                buttonHeight: buttonHeight,
                                accent: accent,
                              ),
                            ),
                          ),
                        ),
                      ),

                      // ── 6. ARMI logo + 연결됨 pill + 야간 모드 토글 — top-left
                      Positioned(
                        left: 28,
                        top: 26,
                        child: AnimatedSlide(
                          duration: const Duration(milliseconds: 680),
                          curve: Curves.easeOutCubic,
                          offset: foregroundOffset,
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.center,
                            children: [
                              _HeaderLeft(
                                logoSize: logoSize,
                                pillHeight: connectionPillHeight,
                              ),
                              const SizedBox(width: 20.3),
                                _buildEmergencyButton(
                              width: emergencyCallActionWidth,
                              height: emergencyActionHeight,
                              textSize: buttonTextSize.clamp(20.0, 22.0) * 0.8,
                            ),
                              SizedBox(width: emergencyActionsGap),
                            _buildRobotEmergencyStopButton(
                                width: emergencyActionWidth + 0.15,
                                height: emergencyActionHeight,
                                textSize: buttonTextSize.clamp(20.0, 22.0) * 0.8,
                              ),
                            ],
                          ),
                        ),
                      ),

                      // ── 7. Emergency button — top-right ─────────────────
                      // 빨간 솔리드 긴급 호출 버튼 (glow shadow 포함)
                      Positioned(
                        top: 28,
                        right: 34,
                        child: _buildNightModeToggle(
                          btnSize: connectionPillHeight * 1.5,
                        ),
                      ),

                      if (_isConversationMode)
                        Positioned.fill(
                          child: GestureDetector(
                            behavior: HitTestBehavior.translucent,
                            onTap: () {
                              unawaited(_collapseConversationSheet());
                            },
                          ),
                        ),
                      if (_isConversationMode)
                        RepaintBoundary(
                          child: ArmiConversationSheet(
                            controller: _conversationSheetController,
                            messages: _conversationMessages,
                            messageCount: _conversationMessageCount,
                            canCancelMission: _canCancelActiveMission,
                            isCancelingMission: _isCancelingMission,
                            canEmergencyStopRobot: false,
                            isSendingEmergencyStop: _isSendingEmergencyStop,
                            onClose: () => unawaited(_handleConversationClose()),
                            onCancelMission: _canCancelActiveMission
                                ? () {
                                    unawaited(_cancelActiveMission());
                                  }
                                : null,
                            onEmergencyStopRobot: null,
                            onExtentChanged: _onConversationSheetDragChanged,
                            collapseRequestId: _conversationCollapseRequestId,
                            expandRequestId: _conversationExpandRequestId,
                            showDirectInputComposer: showDirectInputComposer,
                            inputController: _textController,
                            inputFocusNode: _textFocusNode,
                            onSubmitDirectInput: () {
                              unawaited(_submitDirectInput());
                            },
                          ),
                        ),

                    ],
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}

// ────────────────────────────────────────────────────────────────────────────
// Header (ARMI logo + connection pill)
// ────────────────────────────────────────────────────────────────────────────

class _HeaderLeft extends StatelessWidget {
  const _HeaderLeft({
    required this.logoSize,
    required this.pillHeight,
  });

  /// ARMI 로고 폰트 크기 — responsive: (width × 0.028).clamp(34, 42)
  final double logoSize;

  /// 연결됨 pill 높이 — responsive: (contentHeight × 0.055).clamp(38, 46)
  final double pillHeight;

  @override
  Widget build(BuildContext context) {
    // pill 내부 텍스트 크기: pillHeight 기준으로 비례
    final pillTextSize = (pillHeight * 0.40).clamp(14.0, 19.0);
    final pillIconSize = (pillHeight * 0.28).clamp(10.0, 14.0);
    final pillHPad = (pillHeight * 0.38).clamp(12.0, 18.0);

    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      mainAxisSize: MainAxisSize.min,
      children: [
        // ARMI 로고
        Text(
          'ARMI',
          style: TextStyle(
            fontSize: logoSize,
            fontWeight: FontWeight.w900,
            color: ArmiColors.clinicalBlue,
            letterSpacing: -0.8,
          ),
        ),
        const SizedBox(width: 16),
        // 연결됨 status pill — 로고 오른쪽에 가로 배치
        Container(
          height: pillHeight,
          padding: EdgeInsets.symmetric(horizontal: pillHPad),
          decoration: BoxDecoration(
            color: Colors.white.withValues(alpha: 0.92),
            borderRadius: BorderRadius.circular(999),
            border: Border.all(
              color: const Color(0xFFD8E8F8),
              width: 1.0,
            ),
            boxShadow: const [
              BoxShadow(
                color: Color(0x10000000),
                blurRadius: 10,
                offset: Offset(0, 4),
              ),
            ],
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.circle,
                size: pillIconSize,
                color: const Color(0xFF18AE66),
              ),
              const SizedBox(width: 8),
              Text(
                '연결됨',
                style: TextStyle(
                  fontSize: pillTextSize,
                  fontWeight: FontWeight.w700,
                  color: ArmiColors.textPrimary,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
