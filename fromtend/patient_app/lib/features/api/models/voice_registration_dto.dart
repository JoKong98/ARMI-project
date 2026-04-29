class VoiceRegistrationCompleteReqDto {
  const VoiceRegistrationCompleteReqDto({
    required this.voiceRegistered,
  });

  final bool voiceRegistered;

  Map<String, dynamic> toJson() {
    return {
      'voiceRegistered': voiceRegistered,
    };
  }
}

class VoiceRegistrationCompleteResDto {
  const VoiceRegistrationCompleteResDto({
    required this.tabletId,
    required this.patientId,
    required this.voiceRegistered,
    required this.voiceState,
  });

  final String tabletId;
  final int patientId;
  final bool voiceRegistered;
  final String voiceState;

  factory VoiceRegistrationCompleteResDto.fromJson(Map<String, dynamic> json) {
    return VoiceRegistrationCompleteResDto(
      tabletId: json['tabletId'] as String,
      patientId: json['patientId'] as int,
      voiceRegistered: json['voiceRegistered'] as bool? ?? false,
      voiceState: json['voiceState'] as String? ?? 'IDLE',
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'tabletId': tabletId,
      'patientId': patientId,
      'voiceRegistered': voiceRegistered,
      'voiceState': voiceState,
    };
  }
}
