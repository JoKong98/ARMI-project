import 'dart:async';
import 'package:flutter/material.dart';

import '../api/models/armi_api_models.dart';
import '../api/repositories/mock_armi_api_repository.dart';
import '../api/services/armi_flow_mock_service.dart';
import '../voice/armi_voice_page.dart';
import '../../theme/armi_colors.dart';
import 'models/armi_flow_screen.dart';
import 'models/assistant_ui_state.dart';
import 'models/quick_request.dart';
import 'widgets/armi_action_buttons.dart';
import 'widgets/armi_completed_check.dart';
import 'widgets/armi_confirm_card.dart';
import 'widgets/armi_hero_section.dart';
import 'widgets/armi_progress_stepper.dart';
import 'widgets/armi_quick_dock.dart';
import 'widgets/armi_screen_metrics.dart';
import 'widgets/armi_status_card.dart';
import 'widgets/armi_top_bar.dart';
import 'widgets/adaptive_ai_core.dart';

/// 홈 화면 진입 원인 — 로봇 첫 표정·버블 결정에 사용.
enum HomeEntryReason {
  initial,       // 앱 최초 진입
  completed,     // 요청 완료 후 자동 복귀
  cancelled,     // 취소·뒤로가기
  emergencyBack, // 긴급 호출 취소 후 복귀
}

class ArmiHomeScreen extends StatefulWidget {
  const ArmiHomeScreen({super.key});

  @override
  State<ArmiHomeScreen> createState() => _ArmiHomeScreenState();
}

class _ArmiHomeScreenState extends State<ArmiHomeScreen> {
  static const _tabletId = 'TAB-05';

  final ArmiFlowMockService _mockService = ArmiFlowMockService(
    repository: MockArmiApiRepository(),
  );

  ArmiFlowScreen _screen = ArmiFlowScreen.home;
  QuickRequest? _request;
  int _progressStep = 0;
  Timer? _autoTimer;
  bool _isInitializing = true;
  bool _isBusy = false;
  String? _screenError;

  /// 현재 홈 진입 이유 — _HomeBody 생성 시 전달.
  HomeEntryReason _homeReason = HomeEntryReason.initial;

  /// 홈 방문 횟수 — KeyedSubtree 키 갱신으로 _HomeBodyState 재생성 보장.
  int _homeVisit = 0;

  final TextEditingController _noteController = TextEditingController();
  ArmiHomeSnapshotDto? _homeSnapshot;
  RequestStatusResDto? _requestStatus;
  MissionStateResDto? _missionState;
  SessionMessagesResDto? _sessionMessages;
  CreateNurseCallResDto? _nurseCallResponse;

  @override
  void initState() {
    super.initState();
    _loadHomeSnapshot();
  }

  List<QuickRequest> get _quickRequests {
    final mapped = _homeSnapshot?.quickActions
            .map((item) => QuickRequestX.fromApiCode(item.code))
            .whereType<QuickRequest>()
            .toList() ??
        const <QuickRequest>[];
    if (mapped.isNotEmpty) {
      return mapped;
    }
    return const [
      QuickRequest.water,
      QuickRequest.phone,
      QuickRequest.tissue,
      QuickRequest.towel,
    ];
  }

  @override
  void dispose() {
    _autoTimer?.cancel();
    _noteController.dispose();
    super.dispose();
  }

  Future<void> _loadHomeSnapshot() async {
    setState(() {
      _isInitializing = true;
      _screenError = null;
    });
    try {
      final snapshot = await _mockService.loadHome(_tabletId);
      if (!mounted) return;
      setState(() {
        _homeSnapshot = snapshot;
        _isInitializing = false;
      });
    } catch (error) {
      debugPrint('Home snapshot load failed: $error');
      if (!mounted) return;
      setState(() {
        _isInitializing = false;
        _screenError = '홈 상태를 불러오지 못했어요.';
      });
    }
  }

  void _setScreen(ArmiFlowScreen next) {
    _autoTimer?.cancel();
    setState(() => _screen = next);
  }

  void _goHome({HomeEntryReason reason = HomeEntryReason.cancelled}) {
    _autoTimer?.cancel();
    setState(() {
      _screen = ArmiFlowScreen.home;
      _request = null;
      _progressStep = 0;
      _homeReason = reason;
      _homeVisit++;
      _screenError = null;
    });
  }

  void _openListening() {
    _autoTimer?.cancel();
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => const ArmiVoicePage(),
      ),
    );
  }

  void _openVoiceTextInput() {
    _autoTimer?.cancel();
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => const ArmiVoicePage(startWithTextInput: true),
      ),
    );
  }

  void _openConfirming(QuickRequest req) {
    _autoTimer?.cancel();
    setState(() {
      _request = req;
      _screen = ArmiFlowScreen.confirming;
      _screenError = null;
    });
  }

  void _handleConfirmNo() {
    if (_request != QuickRequest.directInput) {
      _goHome();
      return;
    }
    _openRetry();
  }

  Future<void> _startProgress() async {
    final req = _request ?? QuickRequest.water;
    _autoTimer?.cancel();
    setState(() {
      _isBusy = true;
      _screenError = null;
    });

    try {
      final result = await _mockService.submitQuickRequest(
        tabletId: _tabletId,
        request: req,
      );
      if (!mounted) return;
      if (result.missionState == null) {
        setState(() {
          _isBusy = false;
          _requestStatus = result.requestStatus;
          _sessionMessages = result.sessionMessages;
          _screen = ArmiFlowScreen.directInput;
        });
        return;
      }
      setState(() {
        _request = req;
        _requestStatus = result.requestStatus;
        _sessionMessages = result.sessionMessages;
        _missionState = result.missionState;
        _progressStep = 0;
        _screen = ArmiFlowScreen.progress;
        _isBusy = false;
      });
      _scheduleNextProgressStep(result.missionState!.missionId);
    } catch (error) {
      debugPrint('Quick request flow failed: $error');
      if (!mounted) return;
      setState(() {
        _isBusy = false;
        _screenError = '요청을 처리하지 못했어요. 다시 시도해 주세요.';
        _screen = ArmiFlowScreen.retry;
      });
    }
  }

  void _scheduleNextProgressStep(int missionId) {
    _autoTimer?.cancel();
    _autoTimer = Timer(const Duration(milliseconds: 1500), () {
      if (!mounted) return;
      final last = (_missionState?.stepList.length ?? 1) - 1;
      if (_progressStep >= last) {
        _openCompleted();
      } else {
        _advanceMissionState(missionId, _progressStep + 1);
      }
    });
  }

  Future<void> _advanceMissionState(int missionId, int nextStep) async {
    try {
      final state = await _mockService.loadMissionState(
        missionId: missionId,
        stepIndex: nextStep,
      );
      if (!mounted) return;
      setState(() {
        _progressStep = nextStep;
        _missionState = state;
      });
      _scheduleNextProgressStep(missionId);
    } catch (error) {
      debugPrint('Mission state advance failed: $error');
      if (!mounted) return;
      setState(() {
        _screenError = '진행 상태를 불러오지 못했어요.';
        _screen = ArmiFlowScreen.retry;
      });
    }
  }

  void _openCompleted() {
    _autoTimer?.cancel();
    setState(() => _screen = ArmiFlowScreen.completed);
    _autoTimer = Timer(const Duration(milliseconds: 3000), () {
      if (!mounted) return;
      _goHome(reason: HomeEntryReason.completed);
    });
  }

  void _openDirectInput() => _openVoiceTextInput();

  void _openRetry() => _setScreen(ArmiFlowScreen.retry);

  Future<void> _openEmergency() async {
    setState(() {
      _isBusy = true;
      _screenError = null;
    });
    try {
      final response = await _mockService.createNurseCall(
        tabletId: _tabletId,
        priority: 'HIGH',
        requestText: '도움이 필요해요.',
      );
      if (!mounted) return;
      setState(() {
        _nurseCallResponse = response;
        _screen = ArmiFlowScreen.emergency;
        _isBusy = false;
      });
    } catch (error) {
      debugPrint('Nurse call flow failed: $error');
      if (!mounted) return;
      setState(() {
        _isBusy = false;
        _screenError = '간호사 호출을 시작하지 못했어요.';
      });
    }
  }

  Future<void> _submitDirectInput() async {
    final text = _noteController.text.trim();
    if (text.isEmpty) {
      _openRetry();
      return;
    }
    setState(() {
      _isBusy = true;
      _screenError = null;
    });
    try {
      final result = await _mockService.submitDirectInput(
        tabletId: _tabletId,
        text: text,
      );
      if (!mounted) return;
      setState(() {
        _request = QuickRequest.directInput;
        _requestStatus = result.requestStatus;
        _sessionMessages = result.sessionMessages;
        _isBusy = false;
      });
      _noteController.clear();
    } catch (error) {
      debugPrint('Direct input flow failed: $error');
      if (!mounted) return;
      setState(() {
        _isBusy = false;
        _screenError = '입력한 내용을 전달하지 못했어요.';
        _screen = ArmiFlowScreen.retry;
      });
    }
  }

  QuickRequest get _activeRequest => _request ?? QuickRequest.water;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: ArmiColors.pageBackground,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final metrics = ArmiScreenMetrics.fromConstraints(constraints);

            return Padding(
              padding: EdgeInsets.all(metrics.outerPadding),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(metrics.panelRadius),
                child: Container(
                  decoration: const BoxDecoration(
                    color: ArmiColors.background,
                  ),
                  child: Padding(
                    padding: EdgeInsets.all(metrics.innerPadding),
                    child: Column(
                      children: [
                        ArmiTopBar(
                          metrics: metrics,
                          onNurseCallTap: _openEmergency,
                          roomLabel: '행복병원 | 501호',
                          statusLabel: (_homeSnapshot?.robotAvailable ?? true)
                              ? '간호 스테이션 연결됨'
                              : '로봇 연결 상태 확인 필요',
                        ),
                        SizedBox(height: metrics.topGap),
                        Expanded(
                          child: Stack(
                            children: [
                              AnimatedSwitcher(
                            duration: const Duration(milliseconds: 320),
                            switchInCurve: Curves.easeOutCubic,
                            switchOutCurve: Curves.easeInCubic,
                            transitionBuilder: (child, anim) => FadeTransition(
                              opacity: anim,
                              child: SlideTransition(
                                position: Tween<Offset>(
                                  begin: const Offset(0, 0.04),
                                  end: Offset.zero,
                                ).animate(anim),
                                child: child,
                              ),
                            ),
                            child: KeyedSubtree(
                              key: _screen == ArmiFlowScreen.home
                                  ? ValueKey('home_$_homeVisit')
                                  : ValueKey(_screen),
                              child: _buildBody(metrics),
                            ),
                          ),
                              if (_isBusy)
                                Positioned.fill(
                                  child: IgnorePointer(
                                    child: Container(
                                      color: Colors.white.withValues(alpha: 0.60),
                                      alignment: Alignment.center,
                                      child: const CircularProgressIndicator(
                                        color: ArmiColors.primary,
                                      ),
                                    ),
                                  ),
                                ),
                            ],
                          ),
                        ),
                        if (_screenError != null) ...[
                          SizedBox(height: metrics.cardGap),
                          Text(
                            _screenError!,
                            style: TextStyle(
                              fontSize: metrics.promptTextSize * 0.92,
                              fontWeight: FontWeight.w700,
                              color: ArmiColors.nurseCallBright,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
              ),
            );
          },
        ),
      ),
    );
  }

  Widget _buildBody(ArmiScreenMetrics m) {
    if (_isInitializing) {
      return _HomeLoadingBody(metrics: m);
    }

    switch (_screen) {
      case ArmiFlowScreen.home:
        return _HomeBody(
          metrics: m,
          onListenTap: _openListening,
          onRequestTap: (req) => _openConfirming(req),
          onQuickSubmit: (req) {
            setState(() => _request = req);
            unawaited(_startProgress());
          },
          onDirectInputTap: _openDirectInput,
          entryReason: _homeReason,
          requests: _quickRequests,
          robotAvailable: _homeSnapshot?.robotAvailable ?? true,
          hasActiveMission: _homeSnapshot?.hasActiveMission ?? false,
          hasActiveNurseCall: _homeSnapshot?.hasActiveNurseCall ?? false,
        );
      case ArmiFlowScreen.listening:
        return _ListeningBody(
          metrics: m,
          onCancel: _goHome,
          onDirectInput: _openDirectInput,
        );
      case ArmiFlowScreen.confirming:
        return _ConfirmingBody(
          metrics: m,
          request: _activeRequest,
          onYes: _startProgress,
          onNo: _handleConfirmNo,
        );
      case ArmiFlowScreen.progress:
        return _ProgressBody(
          metrics: m,
          request: _activeRequest,
          step: _progressStep,
          missionState: _missionState,
        );
      case ArmiFlowScreen.completed:
        return _CompletedBody(
          metrics: m,
          request: _activeRequest,
          onHome: _goHome,
          responseText: _requestStatus?.latestResponseText,
        );
      case ArmiFlowScreen.directInput:
        return _DirectInputBody(
          metrics: m,
          controller: _noteController,
          onSubmit: _submitDirectInput,
          onHome: _goHome,
          sessionMessages: _sessionMessages,
          requestStatus: _requestStatus,
          isBusy: _isBusy,
        );
      case ArmiFlowScreen.retry:
        return _RetryBody(
          metrics: m,
          onListen: _openListening,
          onDirectInput: _openDirectInput,
        );
      case ArmiFlowScreen.emergency:
        return _EmergencyBody(
          metrics: m,
          onCancel: () => _goHome(reason: HomeEntryReason.emergencyBack),
          nurseCall: _nurseCallResponse,
        );
    }
  }
}

// ── _HomeBody — StatefulWidget (표정·수면·버블 관리) ─────────────────────────

class _HomeBody extends StatefulWidget {
  const _HomeBody({
    required this.metrics,
    required this.onListenTap,
    required this.onRequestTap,
    required this.onQuickSubmit,
    required this.onDirectInputTap,
    required this.requests,
    required this.robotAvailable,
    required this.hasActiveMission,
    required this.hasActiveNurseCall,
    this.entryReason = HomeEntryReason.initial,
  });

  final ArmiScreenMetrics metrics;
  final VoidCallback onListenTap;
  final ValueChanged<QuickRequest> onRequestTap;
  final ValueChanged<QuickRequest> onQuickSubmit;
  final VoidCallback onDirectInputTap;
  final List<QuickRequest> requests;
  final bool robotAvailable;
  final bool hasActiveMission;
  final bool hasActiveNurseCall;

  /// 이 홈 인스턴스가 왜 등장했는지 — 첫 표정·버블 결정.
  final HomeEntryReason entryReason;

  @override
  State<_HomeBody> createState() => _HomeBodyState();
}

enum _HomeOverlayMode { idle, quick }

class _HomeBodyState extends State<_HomeBody> {
  AssistantUiState _robotState = AssistantUiState.idle;
  bool _isSleeping = false;
  _HomeOverlayMode _overlayMode = _HomeOverlayMode.idle;
  QuickRequest? _selectedQuickRequest;
  Timer? _expressionTimer;
  Timer? _sleepTimer;

  @override
  void initState() {
    super.initState();
    _scheduleSleep();
  }

  @override
  void dispose() {
    _expressionTimer?.cancel();
    _sleepTimer?.cancel();
    super.dispose();
  }

  void _scheduleSleep() {
    _sleepTimer?.cancel();
    _sleepTimer = Timer(const Duration(seconds: 45), _enterSleep);
  }

  void _enterSleep() {
    if (!mounted) return;
    _expressionTimer?.cancel();
    setState(() {
      _isSleeping = true;
      _overlayMode = _HomeOverlayMode.idle;
      _selectedQuickRequest = null;
      _robotState = AssistantUiState.idle;
    });
  }

  void _wake() {
    if (_isSleeping) {
      setState(() => _isSleeping = false);
    }
    _scheduleSleep();
  }

  void _openConversation() {
    _wake();
    widget.onListenTap();
  }

  void _openQuickRequest(QuickRequest request) {
    _wake();
    setState(() {
      _overlayMode = _HomeOverlayMode.quick;
      _selectedQuickRequest = request;
      _robotState = AssistantUiState.thinking;
    });
  }

  void _closeOverlay() {
    setState(() {
      _overlayMode = _HomeOverlayMode.idle;
      _selectedQuickRequest = null;
      _robotState = AssistantUiState.idle;
    });
    _scheduleSleep();
  }

  @override
  Widget build(BuildContext context) {
    final m = widget.metrics;
    final compact = m.isCompact;
    final isQuickMode = _overlayMode == _HomeOverlayMode.quick;
    final showOverlay = isQuickMode;
    final footerHeight =
        m.actionHeight +
        (m.bottomDockTopGap * 1.6) +
        m.bottomDockHeight +
        (m.bottomDockTopGap * 0.8);

    return GestureDetector(
      onTap: _wake,
      behavior: HitTestBehavior.translucent,
      child: Column(
        children: [
          Expanded(
            child: LayoutBuilder(
              builder: (context, constraints) {
                final characterDisplaySize = compact
                    ? (constraints.maxHeight * 0.52).clamp(260.0, 400.0)
                    : (constraints.maxHeight * 0.62).clamp(380.0, 560.0);
                final idleCenterX = constraints.maxWidth * 0.5;
                final idleCenterY = constraints.maxHeight * 0.5;
                final overlayCenterX = constraints.maxWidth * 0.22;
                final overlayCenterY = constraints.maxHeight * 0.94;
                final idleLeft = idleCenterX - (characterDisplaySize / 2);
                final idleTop = idleCenterY - (characterDisplaySize / 2);
                final overlayLeft = overlayCenterX - (characterDisplaySize / 2);
                final overlayTop = overlayCenterY - (characterDisplaySize / 2);
                final panelLeft = overlayLeft +
                    characterDisplaySize +
                    (constraints.maxWidth * 0.05);
                final panelTop = compact
                    ? constraints.maxHeight * 0.04
                    : constraints.maxHeight * 0.035;
                final panelBottomInset = compact
                    ? constraints.maxHeight * 0.04
                    : constraints.maxHeight * 0.03;

                return Stack(
                  clipBehavior: Clip.none,
                  children: [
                    AnimatedPositioned(
                      duration: const Duration(milliseconds: 720),
                      curve: Curves.easeInOutCubic,
                      left: showOverlay ? panelLeft : constraints.maxWidth,
                      right: 0,
                      top: panelTop,
                      bottom: panelBottomInset,
                      child: AnimatedOpacity(
                        duration: const Duration(milliseconds: 520),
                        opacity: showOverlay ? 1 : 0,
                        child: isQuickMode
                            ? _QuickRequestPanel(
                                metrics: m,
                                request: _selectedQuickRequest ?? QuickRequest.water,
                                onClose: _closeOverlay,
                                onConfirm: () {
                                  final request = _selectedQuickRequest;
                                  if (request == null) return;
                                  widget.onQuickSubmit(request);
                                },
                              )
                            : _InlineConversationPanel(metrics: m),
                      ),
                    ),
                    AnimatedPositioned(
                      duration: const Duration(milliseconds: 720),
                      curve: Curves.easeInOutCubic,
                      left: showOverlay ? overlayLeft : idleLeft,
                      top: showOverlay ? overlayTop : idleTop,
                      child: SizedBox(
                        width: characterDisplaySize,
                        height: characterDisplaySize,
                        child: AnimatedOpacity(
                          duration: const Duration(milliseconds: 420),
                          opacity: _isSleeping ? 0.48 : 1.0,
                          child: Stack(
                            clipBehavior: Clip.none,
                            alignment: Alignment.center,
                            children: [
                              SizedBox(
                                width: characterDisplaySize,
                                height: characterDisplaySize,
                                child: AdaptiveAiCore(
                                  state: _robotState,
                                  size: characterDisplaySize,
                                ),
                              ),
                              if (_isSleeping)
                                Positioned(
                                  bottom: characterDisplaySize * 0.88,
                                  child: _CenteredSleepEffect(
                                    compact: compact,
                                    characterSize: characterDisplaySize,
                                  ),
                                ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  ],
                );
              },
            ),
          ),
          SizedBox(height: m.bottomDockTopGap * 2.0),
          SizedBox(
            height: footerHeight,
            child: Stack(
              children: [
                AnimatedSlide(
                  duration: const Duration(milliseconds: 720),
                  curve: Curves.easeInOutCubic,
                  offset: showOverlay ? const Offset(0, 1.3) : Offset.zero,
                  child: AnimatedOpacity(
                    duration: const Duration(milliseconds: 420),
                    opacity: showOverlay ? 0 : 1,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        IgnorePointer(
                          ignoring: _isSleeping,
                          child: AnimatedOpacity(
                            duration: const Duration(milliseconds: 320),
                            opacity: _isSleeping ? 0 : 1,
                            child: Align(
                              alignment: Alignment.centerLeft,
                              child: PrimaryActionButton(
                                metrics: m,
                                label: '말로 요청하기',
                                icon: Icons.mic_none_rounded,
                                onTap: _openConversation,
                              ),
                            ),
                          ),
                        ),
                        SizedBox(height: m.bottomDockTopGap * 1.6),
                        ArmiQuickDock(
                          metrics: m,
                          requests: widget.requests,
                          showLabels: true,
                          onRequestTap: (req) {
                            _openQuickRequest(req);
                          },
                          onDirectInputTap: () {
                            _wake();
                            widget.onDirectInputTap();
                          },
                        ),
                      ],
                    ),
                  ),
                ),
                if (showOverlay)
                  Align(
                    alignment: Alignment.bottomCenter,
                    child: SingleActionButton(
                      metrics: m,
                      label: '닫기',
                      onTap: _closeOverlay,
                      tone: SingleActionTone.soft,
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _StageLayout extends StatelessWidget {
  const _StageLayout({
    required this.metrics,
    required this.hero,
    required this.footer,
    this.footerHeight,
  });

  final ArmiScreenMetrics metrics;
  final Widget hero;
  final Widget footer;
  final double? footerHeight;

  @override
  Widget build(BuildContext context) {
    final height = footerHeight ?? (metrics.isCompact ? 188.0 : 220.0);

    return Column(
      children: [
        Expanded(
          child: Align(
            alignment: const Alignment(0, -0.02),
            child: hero,
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        SizedBox(
          height: height,
          child: Align(
            alignment: Alignment.bottomCenter,
            child: footer,
          ),
        ),
      ],
    );
  }
}

class _InlineConversationPanel extends StatelessWidget {
  const _InlineConversationPanel({
    required this.metrics,
  });

  final ArmiScreenMetrics metrics;

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.94),
        borderRadius: BorderRadius.circular(metrics.surfaceRadius),
        border: Border.all(
          color: ArmiColors.border.withValues(alpha: 0.75),
        ),
      ),
      padding: EdgeInsets.all(metrics.surfacePaddingX),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Container(
                width: metrics.promptIconCircle,
                height: metrics.promptIconCircle,
                decoration: const BoxDecoration(
                  color: ArmiColors.iconCircle,
                  shape: BoxShape.circle,
                ),
                child: Icon(
                  Icons.mic_none_rounded,
                  color: ArmiColors.primary,
                  size: metrics.promptIconCircle * 0.44,
                ),
              ),
              SizedBox(width: metrics.cardGap),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      '음성 요청',
                      style: TextStyle(
                        fontSize: metrics.promptTextSize * 0.92,
                        fontWeight: FontWeight.w800,
                        color: ArmiColors.primaryDeep,
                      ),
                    ),
                    SizedBox(height: metrics.smallGap * 0.45),
                    Text(
                      '말씀하신 내용이 이곳에 대화처럼 정리됩니다.',
                      style: TextStyle(
                        fontSize: metrics.progressLabelSize,
                        fontWeight: FontWeight.w600,
                        color: ArmiColors.textSecondary,
                        height: 1.35,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          SizedBox(height: metrics.sectionGap * 0.85),
          Expanded(
            child: Container(
              padding: EdgeInsets.all(metrics.surfacePaddingY),
              decoration: BoxDecoration(
                color: ArmiColors.surfaceSoft,
                borderRadius: BorderRadius.circular(metrics.surfaceRadius * 0.82),
                border: Border.all(
                  color: ArmiColors.border.withValues(alpha: 0.72),
                ),
              ),
              child: LayoutBuilder(
                builder: (context, constraints) {
                  final userWidth = constraints.maxWidth * 0.58;
                  final aiWidth = constraints.maxWidth * 0.78;
                  final userHeight = constraints.maxHeight * 0.18;
                  final aiHeight = constraints.maxHeight * 0.24;

                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        '최근 대화 미리보기',
                        style: TextStyle(
                          fontSize: metrics.progressLabelSize * 0.95,
                          fontWeight: FontWeight.w700,
                          color: ArmiColors.textSecondary,
                        ),
                      ),
                      SizedBox(height: metrics.cardGap),
                      Align(
                        alignment: Alignment.centerRight,
                        child: _GhostBubble(
                          width: userWidth,
                          height: userHeight,
                          color: ArmiColors.primaryTint,
                          borderColor: ArmiColors.primary.withValues(alpha: 0.12),
                          label: '물 좀 가져다줘',
                          labelColor: ArmiColors.primaryDeep,
                        ),
                      ),
                      SizedBox(height: metrics.cardGap),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: _GhostBubble(
                          width: aiWidth,
                          height: aiHeight,
                          color: Colors.white,
                          borderColor: ArmiColors.border.withValues(alpha: 0.85),
                          label: '네, 요청 내용을 확인하고 있어요.',
                          labelColor: ArmiColors.textPrimary,
                        ),
                      ),
                      const Spacer(),
                    ],
                  );
                },
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _QuickRequestPanel extends StatelessWidget {
  const _QuickRequestPanel({
    required this.metrics,
    required this.request,
    required this.onClose,
    required this.onConfirm,
  });

  final ArmiScreenMetrics metrics;
  final QuickRequest request;
  final VoidCallback onClose;
  final VoidCallback onConfirm;

  @override
  Widget build(BuildContext context) {
    final buttonHeight = metrics.isCompact ? 68.0 : 74.0;

    return Container(
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.96),
        borderRadius: BorderRadius.circular(metrics.surfaceRadius),
        border: Border.all(
          color: ArmiColors.border.withValues(alpha: 0.75),
        ),
      ),
      padding: EdgeInsets.all(metrics.surfacePaddingX),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Container(
                width: metrics.promptIconCircle,
                height: metrics.promptIconCircle,
                decoration: const BoxDecoration(
                  color: ArmiColors.iconCircle,
                  shape: BoxShape.circle,
                ),
                child: Icon(
                  request.icon,
                  color: ArmiColors.primary,
                  size: metrics.promptIconCircle * 0.46,
                ),
              ),
              SizedBox(width: metrics.cardGap),
              Expanded(
                child: Text(
                  '빠른 요청',
                  style: TextStyle(
                    fontSize: metrics.promptTextSize,
                    fontWeight: FontWeight.w800,
                    color: ArmiColors.primaryDeep,
                  ),
                ),
              ),
            ],
          ),
          SizedBox(height: metrics.sectionGap),
          Expanded(
            child: Container(
              padding: EdgeInsets.all(metrics.surfacePaddingY * 1.1),
              decoration: BoxDecoration(
                color: ArmiColors.surfaceSoft,
                borderRadius: BorderRadius.circular(metrics.surfaceRadius * 0.82),
                border: Border.all(
                  color: ArmiColors.border.withValues(alpha: 0.72),
                ),
              ),
              child: SingleChildScrollView(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      request.label,
                      style: TextStyle(
                        fontSize: metrics.promptTextSize * 1.56,
                        fontWeight: FontWeight.w800,
                        color: ArmiColors.primaryDeep,
                      ),
                    ),
                    SizedBox(height: metrics.smallGap * 1.2),
                    Text(
                      request.progressSubtitle,
                      style: TextStyle(
                        fontSize: metrics.promptTextSize * 0.96,
                        fontWeight: FontWeight.w600,
                        color: ArmiColors.textSecondary,
                        height: 1.45,
                      ),
                    ),
                    SizedBox(height: metrics.sectionGap * 1.1),
                    Container(
                      width: double.infinity,
                      padding: EdgeInsets.symmetric(
                        horizontal: metrics.surfacePaddingY * 1.1,
                        vertical: metrics.surfacePaddingY * 1.1,
                      ),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(
                          metrics.surfaceRadius * 0.68,
                        ),
                        border: Border.all(
                          color: ArmiColors.primaryLight.withValues(alpha: 0.55),
                        ),
                      ),
                      child: Text(
                        request.confirmHeadline.replaceAll('\n', ' '),
                        style: TextStyle(
                          fontSize: metrics.promptTextSize * 1.12,
                          fontWeight: FontWeight.w700,
                          color: ArmiColors.textPrimary,
                          height: 1.35,
                        ),
                      ),
                    ),
                    SizedBox(height: metrics.sectionGap * 1.1),
                    Text(
                      '요청을 확인한 뒤 바로 전달할까요?',
                      style: TextStyle(
                        fontSize: metrics.promptTextSize * 0.86,
                        fontWeight: FontWeight.w700,
                        color: ArmiColors.textSecondary,
                        height: 1.35,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
          SizedBox(height: metrics.sectionGap),
          Row(
            children: [
              Expanded(
                child: _OverlayActionButton(
                  height: buttonHeight,
                  label: '아니요',
                  icon: Icons.close_rounded,
                  filled: false,
                  onTap: onClose,
                ),
              ),
              SizedBox(width: metrics.cardGap),
              Expanded(
                child: _OverlayActionButton(
                  height: buttonHeight,
                  label: '전달하기',
                  icon: Icons.send_rounded,
                  filled: true,
                  onTap: onConfirm,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _GhostBubble extends StatelessWidget {
  const _GhostBubble({
    required this.width,
    required this.height,
    required this.color,
    required this.borderColor,
    this.label,
    this.labelColor,
  });

  final double width;
  final double height;
  final Color color;
  final Color borderColor;
  final String? label;
  final Color? labelColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: width,
      height: height,
      alignment: Alignment.center,
      padding: const EdgeInsets.symmetric(horizontal: 18),
      decoration: BoxDecoration(
        color: color,
        borderRadius: BorderRadius.circular(28),
        border: Border.all(color: borderColor),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.shadow.withValues(alpha: 0.04),
            blurRadius: 14,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: label == null
          ? null
          : Text(
              label!,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.w700,
                color: labelColor ?? ArmiColors.textPrimary,
                height: 1.3,
              ),
            ),
    );
  }
}

class _OverlayActionButton extends StatelessWidget {
  const _OverlayActionButton({
    required this.height,
    required this.label,
    required this.icon,
    required this.filled,
    required this.onTap,
  });

  final double height;
  final String label;
  final IconData icon;
  final bool filled;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final bg = filled ? ArmiColors.primary : Colors.white;
    final fg = filled ? Colors.white : ArmiColors.textSecondary;

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(height * 0.5),
      child: Container(
        height: height,
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(height * 0.5),
          border: Border.all(
            color: filled ? ArmiColors.primary : ArmiColors.border,
            width: 1.6,
          ),
          boxShadow: filled
              ? [
                  BoxShadow(
                    color: ArmiColors.primary.withValues(alpha: 0.18),
                    blurRadius: 18,
                    offset: const Offset(0, 8),
                  ),
                ]
              : null,
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, color: fg, size: height * 0.34),
            const SizedBox(width: 10),
            Flexible(
              child: Text(
                label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: height * 0.31,
                  fontWeight: FontWeight.w800,
                  color: fg,
                  letterSpacing: -0.4,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _CenteredSleepEffect extends StatefulWidget {
  const _CenteredSleepEffect({
    required this.compact,
    required this.characterSize,
  });

  final bool compact;
  final double characterSize;

  @override
  State<_CenteredSleepEffect> createState() => _CenteredSleepEffectState();
}

class _CenteredSleepEffectState extends State<_CenteredSleepEffect>
    with TickerProviderStateMixin {
  late final List<AnimationController> _controllers;

  static const _delays = [0, 700, 1400];

  @override
  void initState() {
    super.initState();
    _controllers = List.generate(3, (i) {
      final controller = AnimationController(
        vsync: this,
        duration: const Duration(milliseconds: 2200),
      );
      Future.delayed(Duration(milliseconds: _delays[i]), () {
        if (mounted) controller.repeat();
      });
      return controller;
    });
  }

  @override
  void dispose() {
    for (final controller in _controllers) {
      controller.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final base = (widget.characterSize * 0.075).clamp(14.0, 32.0);
    final configs = [
      (size: base * 0.70, dx: 0.0, dy: 0.0),
      (size: base * 0.86, dx: base * 0.8, dy: -base * 0.35),
      (size: base * 1.02, dx: base * 1.7, dy: -base * 0.82),
    ];

    return SizedBox(
      width: base * 4.0,
      height: base * 3.2,
      child: Stack(
        clipBehavior: Clip.none,
        children: List.generate(3, (i) {
          final cfg = configs[i];
          return AnimatedBuilder(
            animation: _controllers[i],
            builder: (_, __) {
              final t = _controllers[i].value;
              final opacity = (t < 0.15
                      ? t / 0.15
                      : t > 0.65
                          ? 1.0 - (t - 0.65) / 0.35
                          : 1.0)
                  .clamp(0.0, 1.0);
              final rise = t * base * 1.7;

              return Positioned(
                left: cfg.dx,
                bottom: cfg.dy + rise,
                child: Opacity(
                  opacity: opacity,
                  child: Text(
                    'Z',
                    style: TextStyle(
                      fontSize: cfg.size,
                      fontWeight: FontWeight.w900,
                      color: ArmiColors.primaryLight,
                    ),
                  ),
                ),
              );
            },
          );
        }),
      ),
    );
  }
}

class _ListeningBody extends StatelessWidget {
  const _ListeningBody({
    required this.metrics,
    required this.onCancel,
    required this.onDirectInput,
  });

  final ArmiScreenMetrics metrics;
  final VoidCallback onCancel;
  final VoidCallback onDirectInput;

  @override
  Widget build(BuildContext context) {
    return _StageLayout(
      metrics: metrics,
      hero: ArmiHeroSection(
        metrics: metrics,
        state: AssistantUiState.listening,
        headline: '듣고 있어요',
        subtitle: '천천히 말씀해 주세요.',
        helper: ArmiHelperChip(
          metrics: metrics,
          label: '예: 물 좀 가져다줘',
          icon: Icons.chat_bubble_outline_rounded,
        ),
      ),
      footer: ActionRow(
        metrics: metrics,
        primaryLabel: '취소',
        primaryIcon: Icons.mic_off_rounded,
        onPrimaryTap: onCancel,
        secondaryLabel: '직접 입력',
        secondaryIcon: Icons.keyboard_alt_outlined,
        onSecondaryTap: onDirectInput,
      ),
    );
  }
}

class _ConfirmingBody extends StatelessWidget {
  const _ConfirmingBody({
    required this.metrics,
    required this.request,
    required this.onYes,
    required this.onNo,
  });

  final ArmiScreenMetrics metrics;
  final QuickRequest request;
  final VoidCallback onYes;
  final VoidCallback onNo;

  @override
  Widget build(BuildContext context) {
    return _StageLayout(
      metrics: metrics,
      hero: ArmiHeroSection(
        metrics: metrics,
        state: AssistantUiState.thinking,
        headline: '이 요청이\n맞나요?',
        subtitle: '확인 후 바로 전달할게요.',
        compactCharacter: true,
      ),
      footer: ArmiConfirmCard(
        metrics: metrics,
        requestLabel: request.confirmHeadline,
        onYes: onYes,
        onNo: onNo,
      ),
      footerHeight: metrics.isCompact ? 210.0 : 250.0,
    );
  }
}

class _ProgressBody extends StatelessWidget {
  const _ProgressBody({
    required this.metrics,
    required this.request,
    required this.step,
    required this.missionState,
  });

  final ArmiScreenMetrics metrics;
  final QuickRequest request;
  final int step;
  final MissionStateResDto? missionState;

  @override
  Widget build(BuildContext context) {
    return _StageLayout(
      metrics: metrics,
      hero: ArmiHeroSection(
        metrics: metrics,
        state: AssistantUiState.yes,
        headline: missionState == null
            ? request.progressHeadline
            : '${missionState!.requestedTarget ?? request.label} 요청을\n진행하고 있어요',
        subtitle: missionState?.message ?? request.progressSubtitle,
        compactCharacter: true,
      ),
      footer: ArmiProgressStepper(
        metrics: metrics,
        steps:
            missionState?.stepList.map((item) => item.label).toList() ??
                request.progressSteps,
        currentStep: step,
      ),
      footerHeight: metrics.isCompact ? 220.0 : 270.0,
    );
  }
}

class _CompletedBody extends StatelessWidget {
  const _CompletedBody({
    required this.metrics,
    required this.request,
    required this.onHome,
    required this.responseText,
  });

  final ArmiScreenMetrics metrics;
  final QuickRequest request;
  final VoidCallback onHome;
  final String? responseText;

  @override
  Widget build(BuildContext context) {
    return _StageLayout(
      metrics: metrics,
      hero: ArmiHeroSection(
        metrics: metrics,
        state: AssistantUiState.yes,
        headline: '완료했어요',
        subtitle: responseText ?? request.completedHeadline.replaceAll('\n', ' '),
        compactCharacter: true,
      ),
      footer: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          ArmiCompletedCheck(
            metrics: metrics,
            message: '요청한 내용을 처리했어요.',
          ),
          SizedBox(height: metrics.sectionGap),
          SingleActionButton(
            metrics: metrics,
            label: '홈으로',
            tone: SingleActionTone.soft,
            onTap: onHome,
          ),
        ],
      ),
      footerHeight: metrics.isCompact ? 220.0 : 260.0,
    );
  }
}

class _DirectInputBody extends StatelessWidget {
  const _DirectInputBody({
    required this.metrics,
    required this.controller,
    required this.onSubmit,
    required this.onHome,
    required this.sessionMessages,
    required this.requestStatus,
    required this.isBusy,
  });

  final ArmiScreenMetrics metrics;
  final TextEditingController controller;
  final VoidCallback onSubmit;
  final VoidCallback onHome;
  final SessionMessagesResDto? sessionMessages;
  final RequestStatusResDto? requestStatus;
  final bool isBusy;

  String _formatChatMeta(ChatMessageItemDto message) {
    final when = DateTime.tryParse(message.createdAt)?.toLocal();
    final hour = when?.hour ?? 10;
    final minute = when?.minute ?? 30;
    final period = hour >= 12 ? '오후' : '오전';
    final displayHour = hour == 0 ? 12 : (hour > 12 ? hour - 12 : hour);
    final minuteText = minute.toString().padLeft(2, '0');
    final actor = message.speaker == 'USER' ? '사용자 요청' : 'ARMI 응답';
    return '$period $displayHour:$minuteText · $actor';
  }

  @override
  Widget build(BuildContext context) {
    final previewText = controller.text.trim();
    final hasRecoveredMessages =
        sessionMessages != null && sessionMessages!.chatMessages.isNotEmpty;

    return Column(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                '직접 입력 대화',
                style: TextStyle(
                  fontSize: metrics.heroTitleSize * 0.64,
                  fontWeight: FontWeight.w800,
                  color: ArmiColors.primaryDeep,
                  letterSpacing: -1.0,
                ),
              ),
              SizedBox(height: metrics.smallGap),
              Text(
                requestStatus == null
                    ? '입력한 내용을 위에서 아래로 확인한 뒤 전달할 수 있어요.'
                    : '세션 ${requestStatus!.sessionId} 대화와 최근 응답을 복구했어요.',
                style: TextStyle(
                  fontSize: metrics.heroSubtitleSize * 1.08,
                  fontWeight: FontWeight.w500,
                  color: ArmiColors.textSecondary,
                  height: 1.4,
                ),
              ),
              SizedBox(height: metrics.sectionGap),
              Expanded(
                child: ArmiSurfaceCard(
                  metrics: metrics,
                  backgroundColor: ArmiColors.surfaceSoft,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        hasRecoveredMessages ? '세션 대화 내역' : '대화 미리보기',
                        style: TextStyle(
                          fontSize: metrics.promptTextSize * 0.9,
                          fontWeight: FontWeight.w800,
                          color: ArmiColors.primaryDeep,
                        ),
                      ),
                      SizedBox(height: metrics.cardGap),
                      Expanded(
                        child: SingleChildScrollView(
                          physics: const BouncingScrollPhysics(),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              if (!hasRecoveredMessages) ...[
                                _ChatMetaText(
                                  text: '오전 10:30 · 사용자 요청',
                                  alignRight: true,
                                  fontSize: metrics.progressLabelSize * 0.95,
                                ),
                                SizedBox(height: metrics.smallGap * 0.6),
                                _ChatBubble(
                                  text: previewText.isEmpty
                                      ? '예: 어제 수술한 부위가 조금씩 아파요.'
                                      : previewText,
                                  alignRight: true,
                                  isPrimary: true,
                                  fontSize: metrics.inputTextSize * 1.18,
                                ),
                                SizedBox(height: metrics.cardGap * 1.2),
                                _ChatMetaText(
                                  text: '오전 10:31 · ARMI 응답',
                                  alignRight: false,
                                  fontSize: metrics.progressLabelSize * 0.95,
                                ),
                                SizedBox(height: metrics.smallGap * 0.6),
                                _ChatBubble(
                                  text: previewText.isEmpty
                                      ? '입력하신 요청을 확인하면 이 자리에서 응답을 보여드릴게요.'
                                      : '입력하신 내용을 확인했어요.\n이 상태로 의료진에게 전달할 준비가 되었어요.',
                                  alignRight: false,
                                  isPrimary: false,
                                  fontSize: metrics.inputTextSize * 1.08,
                                ),
                              ] else ...[
                                for (final message in sessionMessages!.chatMessages) ...[
                                  _ChatMetaText(
                                    text: _formatChatMeta(message),
                                    alignRight: message.speaker == 'USER',
                                    fontSize: metrics.progressLabelSize * 0.95,
                                  ),
                                  SizedBox(height: metrics.smallGap * 0.6),
                                  _ChatBubble(
                                    text: message.text,
                                    alignRight: message.speaker == 'USER',
                                    isPrimary: message.speaker == 'USER',
                                    fontSize: message.speaker == 'USER'
                                        ? metrics.inputTextSize * 1.18
                                        : metrics.inputTextSize * 1.08,
                                  ),
                                  SizedBox(height: metrics.cardGap * 1.2),
                                ],
                              ],
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
        SizedBox(height: metrics.sectionGap),
        if (isBusy) ...[
          const LinearProgressIndicator(color: ArmiColors.primary),
          SizedBox(height: metrics.sectionGap),
        ],
        ArmiInputCard(metrics: metrics, controller: controller),
        SizedBox(height: metrics.sectionGap),
        ActionRow(
          metrics: metrics,
          primaryLabel: hasRecoveredMessages ? '다시 입력하기' : '전달하기',
          primaryIcon: hasRecoveredMessages
              ? Icons.edit_rounded
              : Icons.send_rounded,
          onPrimaryTap: onSubmit,
          secondaryLabel: '홈으로',
          secondaryIcon: Icons.home_outlined,
          onSecondaryTap: onHome,
        ),
      ],
    );
  }
}

class _ChatMetaText extends StatelessWidget {
  const _ChatMetaText({
    required this.text,
    required this.alignRight,
    required this.fontSize,
  });

  final String text;
  final bool alignRight;
  final double fontSize;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: alignRight ? Alignment.centerRight : Alignment.centerLeft,
      child: Text(
        text,
        style: TextStyle(
          fontSize: fontSize,
          fontWeight: FontWeight.w600,
          color: ArmiColors.textMuted,
        ),
      ),
    );
  }
}

class _ChatBubble extends StatelessWidget {
  const _ChatBubble({
    required this.text,
    required this.alignRight,
    required this.isPrimary,
    required this.fontSize,
  });

  final String text;
  final bool alignRight;
  final bool isPrimary;
  final double fontSize;

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: alignRight ? Alignment.centerRight : Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 760),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 26, vertical: 22),
          decoration: BoxDecoration(
            color: isPrimary ? ArmiColors.primary : Colors.white,
            borderRadius: BorderRadius.circular(28),
            boxShadow: [
              BoxShadow(
                color: ArmiColors.shadow.withValues(alpha: 0.08),
                blurRadius: 18,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: Text(
            text,
            style: TextStyle(
              fontSize: fontSize,
              fontWeight: FontWeight.w700,
              color: isPrimary ? Colors.white : ArmiColors.textPrimary,
              height: 1.45,
              letterSpacing: -0.4,
            ),
          ),
        ),
      ),
    );
  }
}

class _RetryBody extends StatelessWidget {
  const _RetryBody({
    required this.metrics,
    required this.onListen,
    required this.onDirectInput,
  });

  final ArmiScreenMetrics metrics;
  final VoidCallback onListen;
  final VoidCallback onDirectInput;

  @override
  Widget build(BuildContext context) {
    return _StageLayout(
      metrics: metrics,
      hero: ArmiHeroSection(
        metrics: metrics,
        state: AssistantUiState.jump,
        headline: '다시 확인이\n필요해요',
        subtitle: '요청을 정확하게 듣지 못했어요.',
        compactCharacter: true,
      ),
      footer: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          ArmiPromptCard(
            metrics: metrics,
            label: '한 번만 더 천천히 말씀해 주세요.',
            icon: Icons.mic_none_rounded,
            tintColor: ArmiColors.warning,
            tintSoft: const Color(0xFFFFF4E0),
            backgroundColor: const Color(0xFFFFF8EE),
          ),
          SizedBox(height: metrics.sectionGap),
          ActionRow(
            metrics: metrics,
            primaryLabel: '다시 말하기',
            primaryIcon: Icons.mic_none_rounded,
            onPrimaryTap: onListen,
            secondaryLabel: '직접 입력',
            secondaryIcon: Icons.keyboard_alt_outlined,
            onSecondaryTap: onDirectInput,
          ),
        ],
      ),
      footerHeight: metrics.isCompact ? 250.0 : 300.0,
    );
  }
}

class _EmergencyBody extends StatelessWidget {
  const _EmergencyBody({
    required this.metrics,
    required this.onCancel,
    required this.nurseCall,
  });

  final ArmiScreenMetrics metrics;
  final VoidCallback onCancel;
  final CreateNurseCallResDto? nurseCall;

  @override
  Widget build(BuildContext context) {
    return _StageLayout(
      metrics: metrics,
      hero: ArmiHeroSection(
        metrics: metrics,
        state: AssistantUiState.alert,
        headline: '간호사를\n호출하고 있어요',
        subtitle: '잠시만 기다려 주세요.',
        compactCharacter: true,
      ),
      footer: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          ArmiPromptCard(
            metrics: metrics,
            label: nurseCall == null
                ? '가장 가까운 병동으로 알림을 보내고 있어요.'
                : '호출 우선순위 ${nurseCall!.priority}로 간호 스테이션에 전달했어요.',
            icon: Icons.notifications_active_rounded,
            tintColor: ArmiColors.nurseCall,
            tintSoft: const Color(0xFFFFEBEE),
            backgroundColor: ArmiColors.nurseCallSoft,
          ),
          SizedBox(height: metrics.sectionGap),
          SingleActionButton(
            metrics: metrics,
            label: '호출 취소',
            tone: SingleActionTone.soft,
            onTap: onCancel,
          ),
        ],
      ),
      footerHeight: metrics.isCompact ? 250.0 : 300.0,
    );
  }
}

class _HomeLoadingBody extends StatelessWidget {
  const _HomeLoadingBody({required this.metrics});

  final ArmiScreenMetrics metrics;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          const CircularProgressIndicator(color: ArmiColors.primary),
          SizedBox(height: metrics.cardGap),
          Text(
            '홈 상태를 불러오고 있어요.',
            style: TextStyle(
              fontSize: metrics.promptTextSize,
              fontWeight: FontWeight.w700,
              color: ArmiColors.textSecondary,
            ),
          ),
        ],
      ),
    );
  }
}
