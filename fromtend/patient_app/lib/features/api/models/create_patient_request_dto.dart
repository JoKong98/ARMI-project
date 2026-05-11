class CreatePatientRequestReqDto {
  const CreatePatientRequestReqDto({
    required this.inputType,
    this.utterance,
    this.quickActionCode,
  });

  final String inputType;
  final String? utterance;
  final String? quickActionCode;

  Map<String, dynamic> toJson() {
    return {
      'inputType': inputType,
      'utterance': utterance,
      'quickActionCode': quickActionCode,
    };
  }
}

class CreatePatientRequestResDto {
  const CreatePatientRequestResDto({
    required this.requestId,
    required this.sessionId,
    required this.chatMessageId,
    required this.requestStatus,
    required this.acceptedAt,
  });

  final int requestId;
  final int sessionId;
  final int chatMessageId;
  final String requestStatus;
  final String acceptedAt;

  factory CreatePatientRequestResDto.fromJson(Map<String, dynamic> json) {
    return CreatePatientRequestResDto(
      requestId: json['requestId'] as int? ?? 0,
      sessionId: json['sessionId'] as int? ?? 0,
      chatMessageId: json['chatMessageId'] as int? ?? 0,
      requestStatus: json['requestStatus'] as String? ?? '',
      acceptedAt: json['acceptedAt'] as String? ?? '',
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'requestId': requestId,
      'sessionId': sessionId,
      'chatMessageId': chatMessageId,
      'requestStatus': requestStatus,
      'acceptedAt': acceptedAt,
    };
  }
}
