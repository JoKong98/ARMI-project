class ArmiHomeSnapshotDto {
  const ArmiHomeSnapshotDto({
    required this.patientId,
    this.patientName,
    required this.bedStationId,
    required this.tabletId,
    required this.robotId,
    required this.robotAvailable,
    required this.hasActiveSession,
    required this.hasActiveMission,
    required this.hasActiveNurseCall,
    required this.voiceState,
    required this.quickActions,
  });

  final int patientId;
  final String? patientName;
  final int bedStationId;
  final String tabletId;
  final String? robotId;
  final bool robotAvailable;
  final bool hasActiveSession;
  final bool hasActiveMission;
  final bool hasActiveNurseCall;
  final String voiceState;
  final List<ArmiQuickActionDto> quickActions;

  factory ArmiHomeSnapshotDto.fromJson(Map<String, dynamic> json) {
    return ArmiHomeSnapshotDto(
      patientId: json['patientId'] as int? ?? 0,
      patientName: json['patientName'] as String?,
      bedStationId: json['bedStationId'] as int? ?? 0,
      tabletId: json['tabletId'] as String,
      robotId: json['robotId'] as String?,
      robotAvailable: json['robotAvailable'] as bool? ?? false,
      hasActiveSession: json['hasActiveSession'] as bool? ?? false,
      hasActiveMission: json['hasActiveMission'] as bool? ?? false,
      hasActiveNurseCall: json['hasActiveNurseCall'] as bool? ?? false,
      voiceState: json['voiceState'] as String? ?? 'IDLE',
      quickActions: (json['quickActions'] as List<dynamic>? ?? const [])
          .map((item) => ArmiQuickActionDto.fromJson(item as Map<String, dynamic>))
          .toList(),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'patientId': patientId,
      'patientName': patientName,
      'bedStationId': bedStationId,
      'tabletId': tabletId,
      'robotId': robotId,
      'robotAvailable': robotAvailable,
      'hasActiveSession': hasActiveSession,
      'hasActiveMission': hasActiveMission,
      'hasActiveNurseCall': hasActiveNurseCall,
      'voiceState': voiceState,
      'quickActions': quickActions.map((item) => item.toJson()).toList(),
    };
  }
}

class ArmiQuickActionDto {
  const ArmiQuickActionDto({
    required this.code,
    required this.label,
  });

  final String code;
  final String label;

  factory ArmiQuickActionDto.fromJson(Map<String, dynamic> json) {
    return ArmiQuickActionDto(
      code: json['code'] as String,
      label: json['label'] as String,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'code': code,
      'label': label,
    };
  }
}
