import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

import '../armi_api_config.dart';
import '../armi_api_exception.dart';
import '../armi_tablet_session_store.dart';
import '../models/armi_api_models.dart';
import 'armi_api_repository.dart';

/// Spring Boot EC2 서버와 통신하는 실제 구현체.
///
/// 현재 구현:
/// - 태블릿 초기 인증
/// - 태블릿 홈 스냅샷 조회
///
/// 나머지 API는 이후 단계에서 구현한다.
class SpringArmiApiRepository implements ArmiApiRepository {
  SpringArmiApiRepository({http.Client? client})
      : _client = client ?? http.Client();

  final http.Client _client;

  // ── 태블릿 인증 ────────────────────────────────────────────────

  @override
  Future<TabletSetupAuthResDto> setupTabletAuth(
    TabletSetupAuthReqDto request,
  ) async {
    final uri = Uri.parse('${ArmiApiConfig.baseUrl}${ArmiApiConfig.setupPath}');

    debugPrint('[ARMI AUTH] POST $uri');
    debugPrint('[ARMI AUTH] BODY ${jsonEncode(request.toJson())}');

    final http.Response response;

    try {
      response = await _client
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json; charset=UTF-8',
            },
            body: jsonEncode(request.toJson()),
          )
          .timeout(ArmiApiConfig.connectTimeout);
    } catch (e) {
      debugPrint('[ARMI AUTH] NETWORK ERROR: $e');

      throw const ArmiApiException(
        statusCode: 0,
        message: '서버에 연결할 수 없습니다. 네트워크 상태를 확인해 주세요.',
      );
    }

    final responseText = utf8.decode(response.bodyBytes);

    debugPrint('[ARMI AUTH] STATUS ${response.statusCode}');
    if (response.statusCode != 200) debugPrint('[ARMI AUTH] RESPONSE $responseText');

    final Map<String, dynamic> body;

    try {
      body = jsonDecode(responseText) as Map<String, dynamic>;
    } catch (e) {
      debugPrint('[ARMI AUTH] JSON PARSE ERROR: $e');

      throw ArmiApiException(
        statusCode: response.statusCode,
        message: '서버 응답을 파싱할 수 없습니다.',
      );
    }

    if (response.statusCode == 200 && body['success'] == true) {
      final data = body['data'] as Map<String, dynamic>;
      final auth = TabletSetupAuthResDto.fromJson(data);

      ArmiTabletSessionStore.saveAuth(auth);

      debugPrint('[ARMI AUTH] SUCCESS tabletId=${auth.tabletId}');
      debugPrint('[ARMI AUTH] TOKEN EXISTS=${auth.accessToken.isNotEmpty}');

      return auth;
    }

    throw ArmiApiException(
      statusCode: response.statusCode,
      message: body['message'] as String? ?? '인증에 실패했습니다.',
    );
  }

  // ── 공통 GET helper ──────────────────────────────────────────────

  Future<dynamic> _getData(String path) async {
    final token = ArmiTabletSessionStore.accessToken;

    if (token == null || token.isEmpty) {
      debugPrint('[ARMI GET] NO TOKEN');

      throw const ArmiApiException(
        statusCode: 401,
        message: '인증 정보가 없습니다. 다시 설치 인증을 진행해 주세요.',
      );
    }

    final tokenType = ArmiTabletSessionStore.tokenType ?? 'Bearer';

    final base = ArmiApiConfig.baseUrl.endsWith('/')
        ? ArmiApiConfig.baseUrl.substring(0, ArmiApiConfig.baseUrl.length - 1)
        : ArmiApiConfig.baseUrl;

    final uri = Uri.parse('$base$path');

    debugPrint('[ARMI GET] GET $uri');

    final http.Response response;

    try {
      response = await _client
          .get(
            uri,
            headers: {
              'Authorization': '$tokenType $token',
            },
          )
          .timeout(ArmiApiConfig.receiveTimeout);
    } catch (e) {
      debugPrint('[ARMI GET] NETWORK ERROR: $e');

      throw const ArmiApiException(
        statusCode: 0,
        message: '서버에 연결할 수 없습니다. 네트워크 상태를 확인해 주세요.',
      );
    }

    final responseText = utf8.decode(response.bodyBytes);

    debugPrint('[ARMI GET] STATUS ${response.statusCode}');
    if (response.statusCode != 200) debugPrint('[ARMI GET] RESPONSE $responseText');

    final Map<String, dynamic> body;

    try {
      body = jsonDecode(responseText) as Map<String, dynamic>;
    } catch (e) {
      debugPrint('[ARMI GET] JSON PARSE ERROR: $e');

      throw ArmiApiException(
        statusCode: response.statusCode,
        message: '서버 응답을 파싱할 수 없습니다.',
      );
    }

    if (response.statusCode == 200 && body['success'] == true) {
      return body['data'];
    }

    throw ArmiApiException(
      statusCode: response.statusCode,
      message: body['message'] as String? ?? '??? ??????.',
      code: body['code'] as String?,
    );
  }

  // ── 태블릿 홈 스냅샷 조회 ───────────────────────────────────────

  @override
  Future<ArmiHomeSnapshotDto> fetchHomeSnapshot(String tabletId) async {
    final data = await _getData(ArmiApiConfig.homePath(tabletId));
    final snapshot = ArmiHomeSnapshotDto.fromJson(data as Map<String, dynamic>);

    ArmiTabletSessionStore.saveHomeSnapshot(snapshot);

    return snapshot;
  }

  // ── 공통 PATCH helper ────────────────────────────────────────────

  Future<Map<String, dynamic>> _patchData(
    String path,
    Map<String, dynamic> payload,
  ) async {
    final token = ArmiTabletSessionStore.accessToken;

    if (token == null || token.isEmpty) {
      debugPrint('[ARMI PATCH] NO TOKEN');
      throw const ArmiApiException(
        statusCode: 401,
        message: '인증 정보가 없습니다. 다시 설치 인증을 진행해 주세요.',
      );
    }

    final tokenType = ArmiTabletSessionStore.tokenType ?? 'Bearer';

    final base = ArmiApiConfig.baseUrl.endsWith('/')
        ? ArmiApiConfig.baseUrl.substring(0, ArmiApiConfig.baseUrl.length - 1)
        : ArmiApiConfig.baseUrl;

    final uri = Uri.parse('$base$path');

    debugPrint('[ARMI PATCH] PATCH $uri');

    final http.Response response;
    try {
      response = await _client
          .patch(
            uri,
            headers: {
              'Content-Type': 'application/json; charset=UTF-8',
              'Authorization': '$tokenType $token',
            },
            body: jsonEncode(payload),
          )
          .timeout(ArmiApiConfig.receiveTimeout);
    } catch (e) {
      debugPrint('[ARMI PATCH] NETWORK ERROR: $e');
      throw const ArmiApiException(
        statusCode: 0,
        message: '서버에 연결할 수 없습니다. 네트워크 상태를 확인해 주세요.',
      );
    }

    final responseText = utf8.decode(response.bodyBytes);

    debugPrint('[ARMI PATCH] STATUS ${response.statusCode}');
    if (response.statusCode < 200 || response.statusCode >= 300) debugPrint('[ARMI PATCH] RESPONSE $responseText');

    final Map<String, dynamic> body;
    try {
      body = responseText.isEmpty
          ? <String, dynamic>{}
          : jsonDecode(responseText) as Map<String, dynamic>;
    } catch (e) {
      debugPrint('[ARMI PATCH] JSON PARSE ERROR: $e');
      debugPrint('[ARMI PATCH] NON-JSON RESPONSE: $responseText');
      throw ArmiApiException(
        statusCode: response.statusCode,
        message: response.statusCode >= 500
            ? '서버가 일시적으로 응답하지 않습니다.'
            : '서버 응답을 파싱할 수 없습니다.',
      );
    }

    if (response.statusCode >= 200 &&
        response.statusCode < 300 &&
        body['success'] == true) {
      final data = body['data'];
      if (data is Map<String, dynamic>) {
        return data;
      }
      return <String, dynamic>{};
    }

    throw ArmiApiException(
      statusCode: response.statusCode,
      message: body['message'] as String? ?? '요청에 실패했습니다.',
      code: body['code'] as String?,
    );
  }

  // ── 음성 등록 완료 ─────────────────────────────────────────────

  @override
  Future<VoiceRegistrationCompleteResDto> completeVoiceRegistration({
    required String tabletId,
    required VoiceRegistrationCompleteReqDto request,
  }) async {
    final data = await _patchData(
      ArmiApiConfig.voiceRegistrationPath(tabletId),
      request.toJson(),
    );

    final result = VoiceRegistrationCompleteResDto.fromJson(data);

    if (result.voiceState != null && result.voiceState!.isNotEmpty) {
      ArmiTabletSessionStore.voiceState = result.voiceState;
    } else if (result.voiceRegistered) {
      ArmiTabletSessionStore.voiceState = 'REGISTERED';
    }

    return result;
  }

  // ── 공통 POST helper ─────────────────────────────────────────────

  Future<Map<String, dynamic>> _postData(
    String path,
    Map<String, dynamic> payload,
  ) async {
    final token = ArmiTabletSessionStore.accessToken;

    if (token == null || token.isEmpty) {
      debugPrint('[ARMI POST] NO TOKEN');
      throw const ArmiApiException(
        statusCode: 401,
        message: '인증 정보가 없습니다. 다시 설치 인증을 진행해 주세요.',
      );
    }

    final tokenType = ArmiTabletSessionStore.tokenType ?? 'Bearer';

    final base = ArmiApiConfig.baseUrl.endsWith('/')
        ? ArmiApiConfig.baseUrl.substring(0, ArmiApiConfig.baseUrl.length - 1)
        : ArmiApiConfig.baseUrl;

    final uri = Uri.parse('$base$path');

    debugPrint('[ARMI POST] POST $uri');

    final http.Response response;
    try {
      response = await _client
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json; charset=UTF-8',
              'Authorization': '$tokenType $token',
            },
            body: jsonEncode(payload),
          )
          .timeout(ArmiApiConfig.receiveTimeout);
    } catch (e) {
      debugPrint('[ARMI POST] NETWORK ERROR: $e');
      throw const ArmiApiException(
        statusCode: 0,
        message: '서버에 연결할 수 없습니다. 네트워크 상태를 확인해 주세요.',
      );
    }

    final responseText = utf8.decode(response.bodyBytes);

    debugPrint('[ARMI POST] STATUS ${response.statusCode}');
    if (response.statusCode < 200 || response.statusCode >= 300) debugPrint('[ARMI POST] RESPONSE $responseText');

    final Map<String, dynamic> body;
    try {
      body = responseText.isEmpty
          ? <String, dynamic>{}
          : jsonDecode(responseText) as Map<String, dynamic>;
    } catch (e) {
      debugPrint('[ARMI POST] JSON PARSE ERROR: $e');
      throw ArmiApiException(
        statusCode: response.statusCode,
        message: response.statusCode >= 500
            ? '서버가 일시적으로 응답하지 않습니다.'
            : '서버 응답을 파싱할 수 없습니다.',
      );
    }

    if (response.statusCode >= 200 &&
        response.statusCode < 300 &&
        body['success'] == true) {
      final data = body['data'];
      if (data is Map<String, dynamic>) {
        return data;
      }
      return <String, dynamic>{};
    }

    throw ArmiApiException(
      statusCode: response.statusCode,
      message: body['message'] as String? ?? '요청에 실패했습니다.',
      code: body['code'] as String?,
    );
  }

  // ── 환자 요청 생성 ──────────────────────────────────────────────

  @override
  Future<CreatePatientRequestResDto> createPatientRequest({
    required String tabletId,
    required CreatePatientRequestReqDto request,
  }) async {
    final data = await _postData(
      ArmiApiConfig.patientRequestsPath(tabletId),
      request.toJson(),
    );
    return CreatePatientRequestResDto.fromJson(data);
  }

  // ── 미구현 메서드: 이후 단계에서 구현 ───────────────────────────

  @override
  Future<RequestStatusResDto> fetchRequestStatus(int requestId) async {
    final data = await _getData(ArmiApiConfig.requestStatusPath(requestId));
    return RequestStatusResDto.fromJson(data as Map<String, dynamic>);
  }

  @override
  Future<MissionStateResDto> fetchMissionState(
    int missionId, {
    int stepIndex = 0,
  }) async {
    final data = await _getData(ArmiApiConfig.missionStatePath(missionId));
    return MissionStateResDto.fromJson(data as Map<String, dynamic>);
  }

  @override
  Future<CancelMissionResDto> cancelMission({
    required int missionId,
    String? cancelReason,
  }) async {
    final data = await _postData(
      ArmiApiConfig.missionCancelPath(missionId),
      CancelMissionReqDto(cancelReason: cancelReason).toJson(),
    );

    return CancelMissionResDto.fromJson(data);
  }

  @override
  Future<SessionMessagesResDto> fetchSessionMessages(int sessionId) async {
    final data = await _getData(ArmiApiConfig.sessionMessagesPath(sessionId));
    return SessionMessagesResDto.fromJson(data as Map<String, dynamic>);
  }

  @override
  Future<List<StaffNurseCallDto>> fetchStaffNurseCalls({
    String? status,
  }) async {
    // TODO: status query parameter? ??? ?? ?? ? ??
    final data = await _getData(ArmiApiConfig.staffNurseCallsPath);

    if (data is List) {
      return data
          .whereType<Map>()
          .map(
            (item) =>
                StaffNurseCallDto.fromJson(Map<String, dynamic>.from(item)),
          )
          .toList();
    }

    if (data is Map<String, dynamic> && data['content'] is List) {
      return (data['content'] as List)
          .whereType<Map>()
          .map(
            (item) =>
                StaffNurseCallDto.fromJson(Map<String, dynamic>.from(item)),
          )
          .toList();
    }

    return const [];
  }

  @override
  Future<StaffNurseCallDto> updateStaffNurseCallStatus({
    required int nurseCallId,
    required NurseCallStatus nurseCallStatus,
  }) async {
    final data = await _patchData(
      '/api/v1/staff/nurse-calls/$nurseCallId/status',
      UpdateNurseCallStatusReqDto(
        nurseCallStatus: nurseCallStatus,
      ).toJson(),
    );

    if (data.isNotEmpty) {
      return StaffNurseCallDto.fromJson(data);
    }

    // TODO: 백엔드 응답 data 구조가 비어 있을 수 있는지 확인 필요
    return StaffNurseCallDto(
      nurseCallId: nurseCallId,
      nurseCallStatus: nurseCallStatus.apiValue,
    );
  }

  @override
  Future<void> emergencyStopRobot({
    String? robotId,
  }) async {
    final resolvedRobotId = robotId ?? ArmiTabletSessionStore.robotId;

    if (resolvedRobotId == null || resolvedRobotId.isEmpty) {
      throw const ArmiApiException(
        statusCode: 400,
        code: 'ROBOT_ID_REQUIRED',
        message: 'Robot ID is required for emergency stop.',
      );
    }

    await _postData(
      '/api/v1/robots/$resolvedRobotId/emergency-stop',
      const <String, dynamic>{},
    );
  }

  @override
  Future<CreateNurseCallResDto> createNurseCall({
    required String tabletId,
    required CreateNurseCallReqDto request,
  }) async {
    final data = await _postData(
      ArmiApiConfig.nurseCallsPath(tabletId),
      request.toJson(),
    );
    return CreateNurseCallResDto.fromJson(data);
  }

  @override
  Future<ReturnHomeResDto> returnHome({
    required String tabletId,
    String? reason,
  }) async {
    final data = await _postData(
      ArmiApiConfig.returnHomePath(tabletId),
      ReturnHomeReqDto(reason: reason).toJson(),
    );
    return ReturnHomeResDto.fromJson(data);
  }

  @override
  Future<QuickPutBackResDto> quickPutBack({
    required String tabletId,
    required String itemCode,
  }) async {
    final data = await _postData(
      ArmiApiConfig.quickPutBackPath(tabletId),
      QuickPutBackReqDto(itemCode: itemCode).toJson(),
    );
    return QuickPutBackResDto.fromJson(data);
  }
}
