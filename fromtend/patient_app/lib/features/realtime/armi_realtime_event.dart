/// WebSocket(STOMP)으로 수신되는 실시간 이벤트 통합 모델.
///
/// 서버가 `/topic/tablets/{tabletId}`, `/topic/tablets/{tabletId}/sessions/{sessionId}`,
/// `/topic/missions/{missionId}` 채널로 발송하는 JSON 페이로드를 하나의 타입으로 표현한다.
class ArmiRealtimeEvent {
  const ArmiRealtimeEvent({
    required this.eventType,
    this.tabletId,
    this.requestId,
    this.sessionId,
    this.missionId,
    this.nurseCallId,
    this.intent,
    this.taskType,
    this.missionStatus,
    this.taskStatus,
    this.nurseCallStatus,
    this.currentStep,
    this.progress,
    this.estimatedSeconds,
    this.failCode,
    this.message,
    this.raw,
  });

  final String eventType;

  final String? tabletId;
  final int? requestId;
  final int? sessionId;
  final int? missionId;
  final int? nurseCallId;

  final String? intent;
  final String? taskType;
  final String? missionStatus;
  final String? taskStatus;
  final String? nurseCallStatus;
  final String? currentStep;
  final int? progress;
  final int? estimatedSeconds;
  final String? failCode;
  final String? message;

  final Map<String, dynamic>? raw;

  factory ArmiRealtimeEvent.fromJson(Map<String, dynamic> json) {
    return ArmiRealtimeEvent(
      eventType: ((json['type'] ?? json['eventType']) as String? ?? 'UNKNOWN').trim(),
      tabletId: json['tabletId'] as String?,
      requestId: _parseInt(json['requestId']),
      sessionId: _parseInt(json['sessionId']),
      missionId: _parseInt(json['missionId']),
      nurseCallId: _parseInt(json['nurseCallId']),
      intent: json['intent'] as String?,
      taskType: json['taskType'] as String?,
      missionStatus: json['missionStatus'] as String?,
      taskStatus: json['taskStatus'] as String?,
      nurseCallStatus: json['nurseCallStatus'] as String?,
      currentStep: json['currentStep'] as String?,
      progress: _parseInt(json['progressPercent'] ?? json['progress']),
      estimatedSeconds: _parseInt(json['estimatedSeconds']),
      failCode: (json['errorCode'] ?? json['failCode']) as String?,
      message: json['message'] as String?,
      raw: json,
    );
  }

  /// 미션 상태 변경 관련 신호인지 판별한다.
  bool get hasMissionSignal =>
      missionId != null ||
      missionStatus != null ||
      taskStatus != null;

  /// 간호사 호출 관련 신호인지 판별한다.
  bool get hasNurseCallSignal =>
      nurseCallId != null || nurseCallStatus != null;

  /// 세션(대화) 관련 신호인지 판별한다.
  bool get hasSessionSignal => sessionId != null;

  static int? _parseInt(dynamic value) {
    if (value == null) return null;
    if (value is int) return value;
    if (value is double) return value.toInt();
    if (value is String) return int.tryParse(value);
    return null;
  }

  @override
  String toString() =>
      'ArmiRealtimeEvent(type=$eventType, missionId=$missionId, '
      'missionStatus=$missionStatus, taskStatus=$taskStatus, '
      'nurseCallId=$nurseCallId, nurseCallStatus=$nurseCallStatus)';
}
