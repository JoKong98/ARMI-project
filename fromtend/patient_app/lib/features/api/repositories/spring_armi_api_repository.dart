import 'dart:convert';

import 'package:http/http.dart' as http;

import '../armi_api_config.dart';
import '../armi_api_exception.dart';
import '../models/armi_api_models.dart';
import 'armi_api_repository.dart';

/// Spring Boot EC2 서버와 통신하는 실제 구현체.
///
/// 1차에서는 [setupTabletAuth]만 구현하며,
/// 나머지 메서드는 [UnimplementedError]를 던진다.
class SpringArmiApiRepository implements ArmiApiRepository {
  SpringArmiApiRepository({http.Client? client})
      : _client = client ?? http.Client();

  final http.Client _client;

  // ── 1차 구현: 태블릿 인증 ────────────────────────────────────────

  @override
  Future<TabletSetupAuthResDto> setupTabletAuth(
    TabletSetupAuthReqDto request,
  ) async {
    final uri = Uri.parse('${ArmiApiConfig.baseUrl}${ArmiApiConfig.setupPath}');

    final http.Response response;
    try {
      response = await _client
          .post(
            uri,
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(request.toJson()),
          )
          .timeout(ArmiApiConfig.connectTimeout);
    } catch (e) {
      throw ArmiApiException(
        statusCode: 0,
        message: '서버에 연결할 수 없습니다. 네트워크 상태를 확인해 주세요.',
      );
    }

    final Map<String, dynamic> body;
    try {
      body = jsonDecode(response.body) as Map<String, dynamic>;
    } catch (_) {
      throw ArmiApiException(
        statusCode: response.statusCode,
        message: '서버 응답을 파싱할 수 없습니다.',
      );
    }

    if (response.statusCode == 200 && body['success'] == true) {
      final data = body['data'] as Map<String, dynamic>;
      return TabletSetupAuthResDto.fromJson(data);
    }

    throw ArmiApiException(
      statusCode: response.statusCode,
      message: body['message'] as String? ?? '인증에 실패했습니다.',
    );
  }

  // ── 미구현 메서드 (2차 이후 구현) ────────────────────────────────

  @override
  Future<ArmiHomeSnapshotDto> fetchHomeSnapshot(String tabletId) =>
      throw UnimplementedError('fetchHomeSnapshot is not implemented yet.');

  @override
  Future<CreatePatientRequestResDto> createPatientRequest({
    required String tabletId,
    required CreatePatientRequestReqDto request,
  }) =>
      throw UnimplementedError('createPatientRequest is not implemented yet.');

  @override
  Future<RequestStatusResDto> fetchRequestStatus(int requestId) =>
      throw UnimplementedError('fetchRequestStatus is not implemented yet.');

  @override
  Future<MissionStateResDto> fetchMissionState(
    int missionId, {
    int stepIndex = 0,
  }) =>
      throw UnimplementedError('fetchMissionState is not implemented yet.');

  @override
  Future<SessionMessagesResDto> fetchSessionMessages(int sessionId) =>
      throw UnimplementedError('fetchSessionMessages is not implemented yet.');

  @override
  Future<VoiceRegistrationCompleteResDto> completeVoiceRegistration({
    required String tabletId,
    required VoiceRegistrationCompleteReqDto request,
  }) =>
      throw UnimplementedError(
          'completeVoiceRegistration is not implemented yet.');

  @override
  Future<CreateNurseCallResDto> createNurseCall({
    required String tabletId,
    required CreateNurseCallReqDto request,
  }) =>
      throw UnimplementedError('createNurseCall is not implemented yet.');
}
