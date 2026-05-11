class MissionStateResDto {
  const MissionStateResDto({
    required this.missionId,
    required this.requestId,
    required this.sessionId,
    required this.patientId,
    required this.tabletId,
    required this.bedStationId,
    required this.robotId,
    required this.taskType,
    required this.intent,
    required this.missionStatus,
    required this.taskStatus,
    required this.requestedTarget,
    required this.currentStep,
    required this.progressPercent,
    required this.etaSeconds,
    required this.stepList,
    required this.message,
    required this.failReason,
    required this.errorCode,
    required this.retryCount,
    required this.robotAvailable,
    required this.nurseCallEnabled,
  });

  final int missionId;
  final int requestId;
  final int sessionId;
  final int patientId;
  final String tabletId;
  final int bedStationId;
  final String? robotId;
  final String taskType;
  final String intent;
  final String missionStatus;
  final String taskStatus;
  final String? requestedTarget;
  final String currentStep;
  final int progressPercent;
  final int etaSeconds;
  final List<MissionStepDto> stepList;
  final String message;
  final String? failReason;
  final String? errorCode;
  final int retryCount;
  final bool robotAvailable;
  final bool nurseCallEnabled;

  factory MissionStateResDto.fromJson(Map<String, dynamic> json) {
    return MissionStateResDto(
      missionId: json['missionId'] as int? ?? 0,
      requestId: json['requestId'] as int? ?? 0,
      sessionId: json['sessionId'] as int? ?? 0,
      patientId: json['patientId'] as int? ?? 0,
      tabletId: json['tabletId'] as String? ?? '',
      bedStationId: json['bedStationId'] as int? ?? 0,
      robotId: json['robotId'] as String?,
      taskType: json['taskType'] as String? ?? '',
      intent: json['intent'] as String? ?? '',
      missionStatus: json['missionStatus'] as String? ?? '',
      taskStatus: json['taskStatus'] as String? ?? '',
      requestedTarget: json['requestedTarget'] as String?,
      currentStep: json['currentStep'] as String? ?? 'RECEIVED',
      progressPercent: json['progressPercent'] as int? ?? 0,
      etaSeconds: json['etaSeconds'] as int? ?? 0,
      stepList: (json['stepList'] as List<dynamic>? ?? const [])
          .map((item) => MissionStepDto.fromJson(item as Map<String, dynamic>))
          .toList(),
      message: json['message'] as String? ?? '',
      failReason: json['failReason'] as String?,
      errorCode: json['errorCode'] as String?,
      retryCount: json['retryCount'] as int? ?? 0,
      robotAvailable: json['robotAvailable'] as bool? ?? false,
      nurseCallEnabled: json['nurseCallEnabled'] as bool? ?? false,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'missionId': missionId,
      'requestId': requestId,
      'sessionId': sessionId,
      'patientId': patientId,
      'tabletId': tabletId,
      'bedStationId': bedStationId,
      'robotId': robotId,
      'taskType': taskType,
      'intent': intent,
      'missionStatus': missionStatus,
      'taskStatus': taskStatus,
      'requestedTarget': requestedTarget,
      'currentStep': currentStep,
      'progressPercent': progressPercent,
      'etaSeconds': etaSeconds,
      'stepList': stepList.map((item) => item.toJson()).toList(),
      'message': message,
      'failReason': failReason,
      'errorCode': errorCode,
      'retryCount': retryCount,
      'robotAvailable': robotAvailable,
      'nurseCallEnabled': nurseCallEnabled,
    };
  }
}

class MissionStepDto {
  const MissionStepDto({
    required this.code,
    required this.label,
    required this.done,
    required this.active,
  });

  final String code;
  final String label;
  final bool done;
  final bool active;

  factory MissionStepDto.fromJson(Map<String, dynamic> json) {
    return MissionStepDto(
      code: json['code'] as String? ?? '',
      label: json['label'] as String? ?? '',
      done: json['done'] as bool? ?? false,
      active: json['active'] as bool? ?? false,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'code': code,
      'label': label,
      'done': done,
      'active': active,
    };
  }
}
