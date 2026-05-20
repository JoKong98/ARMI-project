class QuickPutBackReqDto {
  const QuickPutBackReqDto({required this.itemCode});

  final String itemCode;

  Map<String, dynamic> toJson() => {'itemCode': itemCode};
}

class QuickPutBackResDto {
  const QuickPutBackResDto({
    required this.missionId,
    required this.requestId,
    required this.chatMessageId,
    required this.robotId,
    required this.itemCode,
    required this.targetItem,
    required this.missionStatus,
    required this.taskStatus,
    required this.controlRequestId,
    required this.acceptedAt,
  });

  final int missionId;
  final int requestId;
  final int chatMessageId;
  final String robotId;
  final String itemCode;
  final String targetItem;
  final String missionStatus;
  final String taskStatus;
  final String controlRequestId;
  final String acceptedAt;

  factory QuickPutBackResDto.fromJson(Map<String, dynamic> json) {
    return QuickPutBackResDto(
      missionId: json['missionId'] as int? ?? 0,
      requestId: json['requestId'] as int? ?? 0,
      chatMessageId: json['chatMessageId'] as int? ?? 0,
      robotId: json['robotId'] as String? ?? '',
      itemCode: json['itemCode'] as String? ?? '',
      targetItem: json['targetItem'] as String? ?? '',
      missionStatus: json['missionStatus'] as String? ?? '',
      taskStatus: json['taskStatus'] as String? ?? '',
      controlRequestId: json['controlRequestId'] as String? ?? '',
      acceptedAt: json['acceptedAt'] as String? ?? '',
    );
  }
}
