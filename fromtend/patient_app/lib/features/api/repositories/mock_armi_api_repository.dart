import '../../ai/models/patient_ai_analysis.dart';
import '../../ai/services/armi_local_ai_service.dart';
import '../armi_api_exception.dart';
import '../armi_tablet_session_store.dart';
import '../models/armi_api_models.dart';
import 'armi_api_repository.dart';

class MockArmiApiRepository implements ArmiApiRepository {
  MockArmiApiRepository({
    ArmiLocalAiService? localAiService,
  }) : _localAiService = localAiService ?? ArmiLocalAiService();

  static const _tabletId = 'TAB-05';
  static const _patientId = 101;
  static const _bedStationId = 12;
  static const _robotId = 'ROBOT-01';
  static const _sessionId = 3001;

  int _nextRequestId = 7001;
  int _nextChatMessageId = 11001;
  int _nextMissionId = 5001;
  int _nextNurseCallId = 9001;

  bool _voiceRegistered = true;
  bool _hasActiveMission = false;
  bool _hasActiveNurseCall = false;
  final ArmiLocalAiService _localAiService;

  final Map<int, RequestStatusResDto> _requestStatuses = {};
  final Map<int, List<ChatMessageItemDto>> _sessionMessages = {
    _sessionId: const [],
  };
  final Map<int, _MissionSeed> _missionSeeds = {};

  @override
  Future<TabletSetupAuthResDto> setupTabletAuth(
    TabletSetupAuthReqDto request,
  ) async {
    await Future<void>.delayed(const Duration(milliseconds: 600));
    if (request.tabletId != _tabletId ||
        request.setupPassword != 'hospital-setup-password') {
      throw Exception('Invalid tablet setup credentials');
    }
    return TabletSetupAuthResDto(
      tabletId: _tabletId,
      patientId: _patientId,
      bedStationId: _bedStationId,
      robotId: _robotId,
      accessToken: 'mock-access-token',
      tokenType: 'Bearer',
      expiresIn: 86400,
    );
  }

  @override
  Future<ArmiHomeSnapshotDto> fetchHomeSnapshot(String tabletId) async {
    await Future<void>.delayed(const Duration(milliseconds: 400));
    return ArmiHomeSnapshotDto(
      patientId: _patientId,
      bedStationId: _bedStationId,
      tabletId: tabletId,
      robotId: _robotId,
      robotAvailable: true,
      hasActiveSession: true,
      hasActiveMission: _hasActiveMission,
      hasActiveNurseCall: _hasActiveNurseCall,
      voiceState: _voiceRegistered ? 'IDLE' : 'UNREGISTERED',
      quickActions: const [
        ArmiQuickActionDto(code: 'WATER', label: '물'),
        ArmiQuickActionDto(code: 'PHONE', label: '휴대폰'),
        ArmiQuickActionDto(code: 'TISSUE', label: '티슈'),
        ArmiQuickActionDto(code: 'TOILET', label: '화장실'),
      ],
    );
  }

  @override
  Future<CreatePatientRequestResDto> createPatientRequest({
    required String tabletId,
    required CreatePatientRequestReqDto request,
  }) async {
    await Future<void>.delayed(const Duration(milliseconds: 450));
    final requestId = _nextRequestId++;
    final chatMessageId = _nextChatMessageId++;
    final acceptedAt = DateTime.now().toIso8601String();

    final normalized = await _normalizeRequest(request);
    final userMessage = ChatMessageItemDto(
      chatMessageId: chatMessageId,
      requestId: requestId,
      speaker: 'USER',
      text: normalized.userText,
      createdAt: acceptedAt,
    );
    final aiMessage = ChatMessageItemDto(
      chatMessageId: chatMessageId,
      requestId: requestId,
      speaker: 'AI',
      text: normalized.responseText,
      createdAt: DateTime.now()
          .add(const Duration(seconds: 1))
          .toIso8601String(),
    );
    _sessionMessages[_sessionId] = [
      ...?_sessionMessages[_sessionId],
      userMessage,
      aiMessage,
    ];

    final derivedMissions = <DerivedMissionDto>[];
    if (normalized.needsMission) {
      final missionId = _nextMissionId++;
      _missionSeeds[missionId] = _MissionSeed(
        requestId: requestId,
        requestedTarget: normalized.targetLabel,
        stepLabels: normalized.stepLabels,
        message: normalized.progressMessage,
      );
      derivedMissions.add(
        DerivedMissionDto(
          missionId: missionId,
          taskType: 'ROBOT_ACTION',
          intent: normalized.intent,
          missionStatus: 'IN_PROGRESS',
        ),
      );
      _hasActiveMission = true;
    }

    final requestStatus = RequestStatusResDto(
      requestId: requestId,
      sessionId: _sessionId,
      patientId: _patientId,
      requestStatus:
          derivedMissions.isNotEmpty ? 'ACTION_PLANNED' : 'COMPLETED',
      latestUserText: normalized.userText,
      latestResponseText: normalized.responseText,
      derivedMissions: derivedMissions,
      nurseCallId: null,
      nurseCallStatus: null,
      patientInquiryId: normalized.isInquiry ? 3001 : null,
      inquiryStatus: normalized.isInquiry ? 'SAVED' : null,
      errorCode: null,
      failReason: null,
      createdAt: acceptedAt,
      updatedAt: DateTime.now().toIso8601String(),
    );
    _requestStatuses[requestId] = requestStatus;

    return CreatePatientRequestResDto(
      requestId: requestId,
      sessionId: _sessionId,
      chatMessageId: chatMessageId,
      requestStatus:
          derivedMissions.isNotEmpty ? 'AI_PROCESSING' : 'COMPLETED',
      acceptedAt: acceptedAt,
    );
  }

  @override
  Future<RequestStatusResDto> fetchRequestStatus(int requestId) async {
    await Future<void>.delayed(const Duration(milliseconds: 320));
    return _requestStatuses[requestId]!;
  }

  @override
  Future<MissionStateResDto> fetchMissionState(
    int missionId, {
    int stepIndex = 0,
  }) async {
    await Future<void>.delayed(const Duration(milliseconds: 280));
    final seed = _missionSeeds[missionId]!;
    final safeStep = stepIndex.clamp(0, seed.stepLabels.length - 1);
    final progressValues = [28, 63, 100];
    final etaValues = [58, 24, 0];
    final currentLabel = seed.stepLabels[safeStep];

    if (safeStep >= seed.stepLabels.length - 1) {
      _hasActiveMission = false;
    }

    return MissionStateResDto(
      missionId: missionId,
      requestId: seed.requestId,
      sessionId: _sessionId,
      patientId: _patientId,
      tabletId: _tabletId,
      bedStationId: _bedStationId,
      robotId: _robotId,
      taskType: 'ROBOT_ACTION',
      intent: 'DELIVER_OBJECT',
      missionStatus: safeStep >= seed.stepLabels.length - 1
          ? 'COMPLETED'
          : 'IN_PROGRESS',
      taskStatus: switch (safeStep) {
        0 => 'RECEIVED',
        1 => 'SEARCHING',
        _ => safeStep >= seed.stepLabels.length - 1
            ? 'COMPLETED'
            : 'DELIVERING',
      },
      requestedTarget: seed.requestedTarget,
      currentStep: switch (safeStep) {
        0 => 'RECEIVED',
        1 => 'SEARCHING',
        _ => safeStep >= seed.stepLabels.length - 1
            ? 'COMPLETED'
            : 'DELIVERING',
      },
      progressPercent: progressValues[safeStep],
      etaSeconds: etaValues[safeStep],
      stepList: List.generate(
        seed.stepLabels.length,
        (index) => MissionStepDto(
          code: seed.stepLabels[index].toUpperCase().replaceAll(' ', '_'),
          label: seed.stepLabels[index],
          done: index < safeStep,
          active: index == safeStep,
        ),
      ),
      message: safeStep >= seed.stepLabels.length - 1
          ? '${seed.requestedTarget ?? '요청한 물건'} 전달이 완료되었습니다.'
          : seed.message.replaceFirst('{step}', currentLabel),
      failReason: null,
      errorCode: null,
      retryCount: 0,
      robotAvailable: true,
      nurseCallEnabled: true,
    );
  }

  @override
  Future<CancelMissionResDto> cancelMission({
    required int missionId,
    String? cancelReason,
  }) async {
    await Future<void>.delayed(const Duration(milliseconds: 240));
    _hasActiveMission = false;
    _missionSeeds.remove(missionId);

    return CancelMissionResDto(
      missionId: missionId,
      requestId: 1,
      sessionId: 1,
      tabletId: 'TAB-001',
      previousStatus: 'IN_PROGRESS',
      missionStatus: 'CANCELED',
      canceledAt: DateTime.now().toIso8601String(),
    );
  }

  @override
  Future<SessionMessagesResDto> fetchSessionMessages(int sessionId) async {
    await Future<void>.delayed(const Duration(milliseconds: 220));
    return SessionMessagesResDto(
      sessionId: sessionId,
      chatMessages: List<ChatMessageItemDto>.from(
        _sessionMessages[sessionId] ?? const [],
      )..sort((a, b) => (a.createdAt ?? '').compareTo(b.createdAt ?? '')),
    );
  }

  @override
  Future<List<StaffNurseCallDto>> fetchStaffNurseCalls({
    String? status,
  }) async {
    return const [];
  }

  @override
  Future<StaffNurseCallDto> updateStaffNurseCallStatus({
    required int nurseCallId,
    required NurseCallStatus nurseCallStatus,
  }) async {
    return StaffNurseCallDto(
      nurseCallId: nurseCallId,
      nurseCallStatus: nurseCallStatus.apiValue,
      priority: 'EMERGENCY',
      patientId: _patientId,
      roomCode: '301',
      bedNumber: '1',
      requestText: '긴급 도움이 필요합니다',
      missionId: 1,
      requestId: 1,
      sessionId: _sessionId,
      cancelEnabled: nurseCallStatus == NurseCallStatus.pending ||
          nurseCallStatus == NurseCallStatus.inProgress,
    );
  }

  @override
  Future<void> emergencyStopRobot({
    String? robotId,
  }) async {
    final resolvedRobotId = robotId ?? ArmiTabletSessionStore.robotId ?? 'ROB-001';

    if (resolvedRobotId.isEmpty) {
      throw const ArmiApiException(
        statusCode: 400,
        code: 'ROBOT_ID_REQUIRED',
        message: 'Robot ID is required for emergency stop.',
      );
    }

    return;
  }

  @override
  Future<VoiceRegistrationCompleteResDto> completeVoiceRegistration({
    required String tabletId,
    required VoiceRegistrationCompleteReqDto request,
  }) async {
    await Future<void>.delayed(const Duration(milliseconds: 220));
    _voiceRegistered = request.voiceRegistered;
    return VoiceRegistrationCompleteResDto(
      tabletId: tabletId,
      patientId: _patientId,
      voiceRegistered: _voiceRegistered,
      voiceState: _voiceRegistered ? 'IDLE' : 'UNREGISTERED',
    );
  }

  @override
  Future<CreateNurseCallResDto> createNurseCall({
    required String tabletId,
    required CreateNurseCallReqDto request,
  }) async {
    await Future<void>.delayed(const Duration(milliseconds: 320));
    _hasActiveNurseCall = true;
    return CreateNurseCallResDto(
      nurseCallId: _nextNurseCallId++,
      missionId: request.missionId ?? _nextMissionId++,
      requestId: _nextRequestId++,
      sessionId: _sessionId,
      nurseCallStatus: 'PENDING',
      priority: request.priority,
      createdAt: DateTime.now().toIso8601String(),
      cancelEnabled: true,
    );
  }

  @override
  Future<ReturnHomeResDto> returnHome({
    required String tabletId,
    String? reason,
  }) async {
    await Future<void>.delayed(const Duration(milliseconds: 300));
    final missionId = _nextMissionId++;
    return ReturnHomeResDto(
      missionId: missionId,
      requestId: _nextRequestId++,
      robotId: _robotId,
      missionStatus: 'READY',
      taskStatus: 'RECEIVED',
      controlRequestId: 'ctrl-mock-$missionId',
      acceptedAt: DateTime.now().toIso8601String(),
    );
  }

  Future<_NormalizedRequest> _normalizeRequest(
    CreatePatientRequestReqDto request,
  ) async {
    final quickAction = request.quickActionCode?.toUpperCase();
    final utterance = (request.utterance ?? '').trim();

    if (request.inputType == 'QUICK_BUTTON') {
      switch (quickAction) {
        case 'WATER':
          return const _NormalizedRequest(
            userText: '물 가져다줘',
            responseText: '네, 물을 가져다드릴게요.',
            targetLabel: '물',
            needsMission: true,
            intent: 'DELIVER_OBJECT',
            stepLabels: ['요청 확인', '물 찾는 중', '전달 완료'],
            progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
          );
        case 'PHONE':
          return const _NormalizedRequest(
            userText: '휴대폰 가져다줘',
            responseText: '네, 휴대폰을 가져다드릴게요.',
            targetLabel: '휴대폰',
            needsMission: true,
            intent: 'DELIVER_OBJECT',
            stepLabels: ['요청 확인', '휴대폰 찾는 중', '전달 완료'],
            progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
          );
        case 'TISSUE':
          return const _NormalizedRequest(
            userText: '티슈 가져다줘',
            responseText: '네, 티슈를 가져다드릴게요.',
            targetLabel: '티슈',
            needsMission: true,
            intent: 'DELIVER_OBJECT',
            stepLabels: ['요청 확인', '티슈 준비 중', '전달 완료'],
            progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
          );
        case 'TOILET':
          return const _NormalizedRequest(
            userText: '화장실 가고 싶어요. 도와주세요',
            responseText: '네, 화장실 이동을 도와드릴게요.',
            targetLabel: '화장실',
            needsMission: true,
            intent: 'DELIVER_OBJECT',
            stepLabels: ['요청 확인', '이동 준비 중', '도움 완료'],
            progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
          );
      }
    }

    if (utterance.isNotEmpty) {
      final analysis = await _localAiService.analyzePatientRequest(utterance);
      return _fromAiAnalysis(analysis, utterance);
    }

    final lower = utterance.toLowerCase();
    if (lower.contains('물')) {
      return const _NormalizedRequest(
        userText: '물 좀 줘',
        responseText: '네, 물을 가져다드릴게요.',
        targetLabel: '물',
        needsMission: true,
        intent: 'DELIVER_OBJECT',
        stepLabels: ['요청 확인', '물 찾는 중', '전달 완료'],
        progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
      );
    }
    if (lower.contains('핸드폰') || lower.contains('휴대폰')) {
      return const _NormalizedRequest(
        userText: '휴대폰 가져다줘',
        responseText: '네, 휴대폰을 가져다드릴게요.',
        targetLabel: '휴대폰',
        needsMission: true,
        intent: 'DELIVER_OBJECT',
        stepLabels: ['요청 확인', '휴대폰 찾는 중', '전달 완료'],
        progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
      );
    }
    if (lower.contains('티슈') || lower.contains('휴지')) {
      return const _NormalizedRequest(
        userText: '티슈 가져다줘',
        responseText: '네, 티슈를 가져다드릴게요.',
        targetLabel: '티슈',
        needsMission: true,
        intent: 'DELIVER_OBJECT',
        stepLabels: ['요청 확인', '티슈 준비 중', '전달 완료'],
        progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
      );
    }
    if (lower.contains('간호사') || lower.contains('도와')) {
      return const _NormalizedRequest(
        userText: '간호사 불러줘',
        responseText: '간호사를 호출할게요.',
        targetLabel: null,
        needsMission: false,
        intent: 'CALL_NURSE',
        stepLabels: [],
        progressMessage: '',
      );
    }
    if (lower.contains('아파') ||
        lower.contains('통증') ||
        lower.contains('문의') ||
        lower.contains('불편')) {
      return _NormalizedRequest(
        userText: utterance,
        responseText: '말씀하신 내용을 의료진에게 전달할 준비를 했어요.',
        targetLabel: null,
        needsMission: false,
        intent: 'SAVE_STAFF_MESSAGE',
        stepLabels: const [],
        progressMessage: '',
        isInquiry: true,
      );
    }
    return _NormalizedRequest(
      userText: utterance.isEmpty ? '요청을 확인해 주세요.' : utterance,
      responseText: '네, 말씀하신 내용을 확인했어요.',
      targetLabel: null,
      needsMission: false,
      intent: 'SMALL_TALK',
      stepLabels: const [],
      progressMessage: '',
    );
  }
  _NormalizedRequest _fromAiAnalysis(
    PatientAiAnalysis analysis,
    String originalText,
  ) {
    final fallbackUserText =
        originalText.isEmpty ? '요청 내용을 다시 말씀해 주세요.' : originalText;
    final needsMission = analysis.needsMission && analysis.targetCode != 'NONE';

    return _NormalizedRequest(
      userText: analysis.normalizedUserText.isEmpty
          ? fallbackUserText
          : analysis.normalizedUserText,
      responseText: analysis.replyText,
      targetLabel: analysis.targetLabel,
      needsMission: needsMission,
      intent: analysis.intent,
      stepLabels: needsMission
          ? (analysis.stepLabels.isEmpty
              ? const ['요청 확인', '물품 준비 중', '전달 완료']
              : analysis.stepLabels)
          : const [],
      progressMessage: needsMission
          ? (analysis.progressMessage.isEmpty
              ? 'ARMI가 {step} 단계를 진행하고 있어요.'
              : analysis.progressMessage)
          : '',
      isInquiry: analysis.isInquiry,
    );
  }
}

class _MissionSeed {
  const _MissionSeed({
    required this.requestId,
    required this.requestedTarget,
    required this.stepLabels,
    required this.message,
  });

  final int requestId;
  final String? requestedTarget;
  final List<String> stepLabels;
  final String message;
}

class _NormalizedRequest {
  const _NormalizedRequest({
    required this.userText,
    required this.responseText,
    required this.targetLabel,
    required this.needsMission,
    required this.intent,
    required this.stepLabels,
    required this.progressMessage,
    this.isInquiry = false,
  });

  final String userText;
  final String responseText;
  final String? targetLabel;
  final bool needsMission;
  final String intent;
  final List<String> stepLabels;
  final String progressMessage;
  final bool isInquiry;
}
