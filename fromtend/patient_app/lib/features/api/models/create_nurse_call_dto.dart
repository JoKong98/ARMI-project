class CreateNurseCallReqDto {
  const CreateNurseCallReqDto({
    required this.priority,
    this.missionId,
    this.requestText,
  });

  final int? missionId;
  final String priority;
  final String? requestText;

  Map<String, dynamic> toJson() {
    return {
      'missionId': missionId,
      'priority': priority,
      'requestText': requestText,
    };
  }
}

class CreateNurseCallResDto {
  const CreateNurseCallResDto({
    required this.nurseCallId,
    required this.missionId,
    required this.requestId,
    required this.sessionId,
    required this.nurseCallStatus,
    required this.priority,
    required this.createdAt,
    required this.cancelEnabled,
  });

  final int nurseCallId;
  final int missionId;
  final int requestId;
  final int sessionId;
  final String nurseCallStatus;
  final String priority;
  final String createdAt;
  final bool cancelEnabled;

  factory CreateNurseCallResDto.fromJson(Map<String, dynamic> json) {
    return CreateNurseCallResDto(
      nurseCallId: json['nurseCallId'] as int? ?? 0,
      missionId: json['missionId'] as int? ?? 0,
      requestId: json['requestId'] as int? ?? 0,
      sessionId: json['sessionId'] as int? ?? 0,
      nurseCallStatus: json['nurseCallStatus'] as String? ?? '',
      priority: json['priority'] as String? ?? 'NORMAL',
      createdAt: json['createdAt'] as String? ?? '',
      cancelEnabled: json['cancelEnabled'] as bool? ?? false,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'nurseCallId': nurseCallId,
      'missionId': missionId,
      'requestId': requestId,
      'sessionId': sessionId,
      'nurseCallStatus': nurseCallStatus,
      'priority': priority,
      'createdAt': createdAt,
      'cancelEnabled': cancelEnabled,
    };
  }
}
