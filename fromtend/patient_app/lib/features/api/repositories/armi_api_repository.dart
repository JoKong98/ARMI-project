import '../models/armi_api_models.dart';

abstract class ArmiApiRepository {
  Future<TabletSetupAuthResDto> setupTabletAuth(TabletSetupAuthReqDto request);

  Future<ArmiHomeSnapshotDto> fetchHomeSnapshot(String tabletId);

  Future<CreatePatientRequestResDto> createPatientRequest({
    required String tabletId,
    required CreatePatientRequestReqDto request,
  });

  Future<RequestStatusResDto> fetchRequestStatus(int requestId);

  Future<MissionStateResDto> fetchMissionState(
    int missionId, {
    int stepIndex = 0,
  });

  Future<CancelMissionResDto> cancelMission({
    required int missionId,
    String? cancelReason,
  });

  Future<SessionMessagesResDto> fetchSessionMessages(int sessionId);

  Future<List<StaffNurseCallDto>> fetchStaffNurseCalls({
    String? status,
  });

  Future<StaffNurseCallDto> updateStaffNurseCallStatus({
    required int nurseCallId,
    required NurseCallStatus nurseCallStatus,
  });

  Future<void> emergencyStopRobot({
    String? robotId,
  });

  Future<VoiceRegistrationCompleteResDto> completeVoiceRegistration({
    required String tabletId,
    required VoiceRegistrationCompleteReqDto request,
  });

  Future<CreateNurseCallResDto> createNurseCall({
    required String tabletId,
    required CreateNurseCallReqDto request,
  });

  Future<ReturnHomeResDto> returnHome({
    required String tabletId,
    String? reason,
  });

  Future<QuickPutBackResDto> quickPutBack({
    required String tabletId,
    required String itemCode,
  });
}
