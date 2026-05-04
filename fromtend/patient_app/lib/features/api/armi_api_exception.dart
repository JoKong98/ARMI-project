class ArmiApiException implements Exception {
  const ArmiApiException({
    required this.statusCode,
    required this.message,
  });

  final int statusCode;
  final String message;

  @override
  String toString() => 'ArmiApiException($statusCode): $message';
}
