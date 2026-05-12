enum NurseCallStatus {
  pending,
  inProgress,
  resolved,
  canceled,
}

extension NurseCallStatusApiValue on NurseCallStatus {
  String get apiValue {
    switch (this) {
      case NurseCallStatus.pending:
        return 'PENDING';
      case NurseCallStatus.inProgress:
        return 'IN_PROGRESS';
      case NurseCallStatus.resolved:
        return 'RESOLVED';
      case NurseCallStatus.canceled:
        return 'CANCELED';
    }
  }
}

NurseCallStatus? nurseCallStatusFromApiValue(String? value) {
  switch (value) {
    case 'PENDING':
      return NurseCallStatus.pending;
    case 'IN_PROGRESS':
      return NurseCallStatus.inProgress;
    case 'RESOLVED':
      return NurseCallStatus.resolved;
    case 'CANCELED':
      return NurseCallStatus.canceled;
    default:
      return null;
  }
}

class UpdateNurseCallStatusReqDto {
  const UpdateNurseCallStatusReqDto({
    required this.nurseCallStatus,
  });

  final NurseCallStatus nurseCallStatus;

  Map<String, dynamic> toJson() {
    return <String, dynamic>{
      'nurseCallStatus': nurseCallStatus.apiValue,
    };
  }
}

class StaffNurseCallDto {
  const StaffNurseCallDto({
    required this.nurseCallId,
    required this.nurseCallStatus,
    this.priority,
    this.patientId,
    this.patientName,
    this.roomCode,
    this.bedNumber,
    this.requestText,
    this.createdAt,
    this.updatedAt,
    this.missionId,
    this.requestId,
    this.sessionId,
    this.cancelEnabled,
  });

  final int? nurseCallId;
  final String nurseCallStatus;
  final String? priority;
  final int? patientId;
  final String? patientName;
  final String? roomCode;
  final String? bedNumber;
  final String? requestText;
  final String? createdAt;
  final String? updatedAt;
  final int? missionId;
  final int? requestId;
  final int? sessionId;
  final bool? cancelEnabled;

  factory StaffNurseCallDto.fromJson(Map<String, dynamic> json) {
    return StaffNurseCallDto(
      nurseCallId: _asInt(json['nurseCallId']),
      nurseCallStatus: _asString(json['nurseCallStatus']) ?? '',
      priority: _asString(json['priority']),
      patientId: _asInt(json['patientId']),
      patientName: _asString(json['patientName']),
      roomCode: _asString(json['roomCode']),
      bedNumber: _asString(json['bedNumber']),
      requestText: _asString(json['requestText']),
      createdAt: _asString(json['createdAt']),
      updatedAt: _asString(json['updatedAt']),
      missionId: _asInt(json['missionId']),
      requestId: _asInt(json['requestId']),
      sessionId: _asInt(json['sessionId']),
      cancelEnabled: _asBool(json['cancelEnabled']),
    );
  }

  static int? _asInt(Object? value) {
    if (value is int) return value;
    if (value is num) return value.toInt();
    if (value is String) return int.tryParse(value);
    return null;
  }

  static String? _asString(Object? value) {
    if (value == null) return null;
    if (value is String) return value;
    return value.toString();
  }

  static bool? _asBool(Object? value) {
    if (value is bool) return value;
    if (value is String) {
      if (value.toLowerCase() == 'true') return true;
      if (value.toLowerCase() == 'false') return false;
    }
    return null;
  }
}
