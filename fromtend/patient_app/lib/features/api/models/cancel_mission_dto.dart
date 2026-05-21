class CancelMissionReqDto {
  const CancelMissionReqDto({this.cancelReason});

  final String? cancelReason;

  Map<String, dynamic> toJson() => {
        'cancelReason': cancelReason,
      };
}

class CancelMissionResDto {
  const CancelMissionResDto({
    required this.missionId,
    required this.previousStatus,
    required this.missionStatus,
    this.requestId,
    this.sessionId,
    this.tabletId,
    this.canceledAt,
  });

  final int missionId;
  final int? requestId;
  final int? sessionId;
  final String? tabletId;
  final String previousStatus;
  final String missionStatus;
  final String? canceledAt;

  factory CancelMissionResDto.fromJson(Map<String, dynamic> json) {
    int? asInt(dynamic value) {
      if (value is int) return value;
      if (value is num) return value.toInt();
      return null;
    }

    return CancelMissionResDto(
      missionId: asInt(json['missionId']) ?? 0,
      requestId: asInt(json['requestId']),
      sessionId: asInt(json['sessionId']),
      tabletId: json['tabletId'] as String?,
      previousStatus: json['previousStatus'] as String? ?? '',
      missionStatus: json['missionStatus'] as String? ?? '',
      canceledAt: json['canceledAt'] as String?,
    );
  }
}
