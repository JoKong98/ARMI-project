class RequestStatusResDto {
  const RequestStatusResDto({
    required this.requestId,
    required this.sessionId,
    required this.patientId,
    required this.requestStatus,
    required this.latestUserText,
    required this.latestResponseText,
    required this.derivedMissions,
    required this.nurseCallId,
    required this.nurseCallStatus,
    required this.patientInquiryId,
    required this.inquiryStatus,
    required this.errorCode,
    required this.failReason,
    required this.createdAt,
    required this.updatedAt,
  });

  final int requestId;
  final int sessionId;
  final int patientId;
  final String requestStatus;
  final String latestUserText;
  final String? latestResponseText;
  final List<DerivedMissionDto> derivedMissions;
  final int? nurseCallId;
  final String? nurseCallStatus;
  final int? patientInquiryId;
  final String? inquiryStatus;
  final String? errorCode;
  final String? failReason;
  final String createdAt;
  final String updatedAt;

  factory RequestStatusResDto.fromJson(Map<String, dynamic> json) {
    // 서버는 latestMessage: { userText, aiResponseText } 중첩 구조로 반환한다.
    // flat 필드(latestUserText, latestResponseText)는 fallback으로만 사용.
    final nested = json['latestMessage'] as Map<String, dynamic>?;

    return RequestStatusResDto(
      requestId: json['requestId'] as int? ?? 0,
      sessionId: json['sessionId'] as int? ?? 0,
      patientId: json['patientId'] as int? ?? 0,
      requestStatus: json['requestStatus'] as String? ?? '',
      latestUserText: nested?['userText'] as String? ??
          json['latestUserText'] as String? ?? '',
      latestResponseText: nested?['aiResponseText'] as String? ??
          json['latestResponseText'] as String?,
      derivedMissions: (json['derivedMissions'] as List<dynamic>? ?? const [])
          .map((item) => DerivedMissionDto.fromJson(item as Map<String, dynamic>))
          .toList(),
      nurseCallId: json['nurseCallId'] as int?,
      nurseCallStatus: json['nurseCallStatus'] as String?,
      patientInquiryId: json['patientInquiryId'] as int?,
      inquiryStatus: json['inquiryStatus'] as String?,
      errorCode: json['errorCode'] as String?,
      failReason: json['failReason'] as String?,
      createdAt: json['createdAt'] as String? ?? '',
      updatedAt: json['updatedAt'] as String? ?? '',
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'requestId': requestId,
      'sessionId': sessionId,
      'patientId': patientId,
      'requestStatus': requestStatus,
      'latestUserText': latestUserText,
      'latestResponseText': latestResponseText,
      'derivedMissions': derivedMissions.map((item) => item.toJson()).toList(),
      'nurseCallId': nurseCallId,
      'nurseCallStatus': nurseCallStatus,
      'patientInquiryId': patientInquiryId,
      'inquiryStatus': inquiryStatus,
      'errorCode': errorCode,
      'failReason': failReason,
      'createdAt': createdAt,
      'updatedAt': updatedAt,
    };
  }
}

class DerivedMissionDto {
  const DerivedMissionDto({
    required this.missionId,
    required this.taskType,
    required this.intent,
    required this.missionStatus,
  });

  final int missionId;
  final String taskType;
  final String intent;
  final String missionStatus;

  factory DerivedMissionDto.fromJson(Map<String, dynamic> json) {
    return DerivedMissionDto(
      missionId: json['missionId'] as int? ?? 0,
      taskType: json['taskType'] as String? ?? '',
      intent: json['intent'] as String? ?? '',
      missionStatus: json['missionStatus'] as String? ?? '',
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'missionId': missionId,
      'taskType': taskType,
      'intent': intent,
      'missionStatus': missionStatus,
    };
  }
}
