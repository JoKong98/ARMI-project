import '../../home/models/quick_request.dart';
import '../models/armi_api_models.dart';
import '../repositories/armi_api_repository.dart';

class ArmiFlowMockService {
  const ArmiFlowMockService({
    required ArmiApiRepository repository,
  }) : _repository = repository;

  final ArmiApiRepository _repository;

  Future<ArmiHomeSnapshotDto> loadHome(String tabletId) {
    return _repository.fetchHomeSnapshot(tabletId);
  }

  Future<CreatePatientRequestResDto> submitQuickRequestOnly({
    required String tabletId,
    required QuickRequest request,
  }) {
    return _repository.createPatientRequest(
      tabletId: tabletId,
      request: CreatePatientRequestReqDto(
        inputType: 'QUICK_BUTTON',
        utterance: request.utterance.isEmpty ? null : request.utterance,
        quickActionCode: request.apiCode,
      ),
    );
  }

  Future<CreatePatientRequestResDto> submitDirectInputOnly({
    required String tabletId,
    required String text,
  }) {
    return _repository.createPatientRequest(
      tabletId: tabletId,
      request: CreatePatientRequestReqDto(
        inputType: 'TEXT',
        utterance: text,
      ),
    );
  }

  Future<ArmiMissionFlowResult> submitQuickRequest({
    required String tabletId,
    required QuickRequest request,
  }) async {
    final createResponse = await _repository.createPatientRequest(
      tabletId: tabletId,
      request: CreatePatientRequestReqDto(
        inputType: 'QUICK_BUTTON',
        utterance: request.utterance.isEmpty ? null : request.utterance,
        quickActionCode: request.apiCode,
      ),
    );
    final requestStatus =
        await _repository.fetchRequestStatus(createResponse.requestId);
    final sessionMessages =
        await _repository.fetchSessionMessages(createResponse.sessionId);
    final mission = requestStatus.derivedMissions.isEmpty
        ? null
        : await _repository.fetchMissionState(
            requestStatus.derivedMissions.first.missionId,
          );

    return ArmiMissionFlowResult(
      createResponse: createResponse,
      requestStatus: requestStatus,
      sessionMessages: sessionMessages,
      missionState: mission,
    );
  }

  Future<ArmiConversationFlowResult> submitDirectInput({
    required String tabletId,
    required String text,
  }) async {
    final createResponse = await _repository.createPatientRequest(
      tabletId: tabletId,
      request: CreatePatientRequestReqDto(
        inputType: 'TEXT',
        utterance: text,
      ),
    );
    final requestStatus =
        await _repository.fetchRequestStatus(createResponse.requestId);
    final sessionMessages =
        await _repository.fetchSessionMessages(createResponse.sessionId);

    return ArmiConversationFlowResult(
      createResponse: createResponse,
      requestStatus: requestStatus,
      sessionMessages: sessionMessages,
    );
  }

  Future<RequestStatusResDto> loadRequestStatus(int requestId) {
    return _repository.fetchRequestStatus(requestId);
  }

  Future<MissionStateResDto> loadMissionState({
    required int missionId,
    required int stepIndex,
  }) {
    return _repository.fetchMissionState(missionId, stepIndex: stepIndex);
  }

  Future<SessionMessagesResDto> loadSessionMessages(int sessionId) {
    return _repository.fetchSessionMessages(sessionId);
  }

  Future<CreateNurseCallResDto> createNurseCall({
    required String tabletId,
    required String priority,
    String? requestText,
    int? missionId,
  }) {
    return _repository.createNurseCall(
      tabletId: tabletId,
      request: CreateNurseCallReqDto(
        missionId: missionId,
        priority: priority,
        requestText: requestText,
      ),
    );
  }
}

class ArmiMissionFlowResult {
  const ArmiMissionFlowResult({
    required this.createResponse,
    required this.requestStatus,
    required this.sessionMessages,
    required this.missionState,
  });

  final CreatePatientRequestResDto createResponse;
  final RequestStatusResDto requestStatus;
  final SessionMessagesResDto sessionMessages;
  final MissionStateResDto? missionState;
}

class ArmiConversationFlowResult {
  const ArmiConversationFlowResult({
    required this.createResponse,
    required this.requestStatus,
    required this.sessionMessages,
  });

  final CreatePatientRequestResDto createResponse;
  final RequestStatusResDto requestStatus;
  final SessionMessagesResDto sessionMessages;
}
