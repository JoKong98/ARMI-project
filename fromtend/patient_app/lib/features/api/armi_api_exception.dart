class ArmiApiException implements Exception {
  const ArmiApiException({
    required this.statusCode,
    required this.message,
    this.code,
  });

  final int statusCode;
  final String message;

  /// 서버가 응답 본문으로 내려주는 오류 코드.
  /// 예: 'PATIENT_409_VOICE_ALREADY_REGISTERED'
  final String? code;

  @override
  String toString() => 'ArmiApiException($statusCode, code=$code): $message';
}
