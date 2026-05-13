class TabletSetupAuthReqDto {
  const TabletSetupAuthReqDto({
    required this.tabletId,
    required this.setupPassword,
  });

  final String tabletId;
  final String setupPassword;

  Map<String, dynamic> toJson() {
    return {
      'tabletId': tabletId,
      'setupPassword': setupPassword,
    };
  }
}

class TabletSetupAuthResDto {
  const TabletSetupAuthResDto({
    required this.tabletId,
    required this.patientId,
    this.patientName,
    required this.bedStationId,
    required this.robotId,
    required this.accessToken,
    required this.tokenType,
    required this.expiresIn,
  });

  final String tabletId;
  final int patientId;
  final String? patientName;
  final int bedStationId;
  final String robotId;
  final String accessToken;
  final String tokenType;
  final int expiresIn;

  factory TabletSetupAuthResDto.fromJson(Map<String, dynamic> json) {
    return TabletSetupAuthResDto(
      tabletId: json['tabletId'] as String,
      patientId: json['patientId'] as int,
      patientName: json['patientName'] as String?,
      bedStationId: json['bedStationId'] as int,
      robotId: json['robotId'] as String,
      accessToken: json['accessToken'] as String,
      tokenType: json['tokenType'] as String? ?? 'Bearer',
      expiresIn: json['expiresIn'] as int? ?? 86400,
    );
  }
}
