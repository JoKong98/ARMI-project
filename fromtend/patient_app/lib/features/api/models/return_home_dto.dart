class ReturnHomeReqDto {
  const ReturnHomeReqDto({this.reason});

  final String? reason;

  Map<String, dynamic> toJson() => {
        if (reason != null) 'reason': reason,
      };
}

class ReturnHomeResDto {
  const ReturnHomeResDto({
    required this.missionId,
    required this.requestId,
    required this.robotId,
    required this.missionStatus,
    required this.taskStatus,
    required this.controlRequestId,
    required this.acceptedAt,
  });

  final int missionId;
  final int requestId;
  final String robotId;
  final String missionStatus;
  final String taskStatus;
  final String controlRequestId;
  final String acceptedAt;

  factory ReturnHomeResDto.fromJson(Map<String, dynamic> json) {
    return ReturnHomeResDto(
      missionId: json['missionId'] as int? ?? 0,
      requestId: json['requestId'] as int? ?? 0,
      robotId: json['robotId'] as String? ?? '',
      missionStatus: json['missionStatus'] as String? ?? '',
      taskStatus: json['taskStatus'] as String? ?? '',
      controlRequestId: json['controlRequestId'] as String? ?? '',
      acceptedAt: json['acceptedAt'] as String? ?? '',
    );
  }
}
