/// EC2 서버 주소 설정
///
/// baseUrl을 실제 EC2 퍼블릭 IP 또는 도메인으로 교체하세요.
/// 예: 'http://13.125.xxx.xxx:8080'
///     'https://api.armi-care.com'
class ArmiApiConfig {
  ArmiApiConfig._();

  // TODO: 아래 baseUrl을 실제 EC2 주소로 교체하세요.
  static const String baseUrl = 'https://k14a208.p.ssafy.io';

  static const Duration connectTimeout = Duration(seconds: 10);
  static const Duration receiveTimeout = Duration(seconds: 300);

  static const String setupPath = '/api/v1/tablets/auth/setup';

  static String homePath(String tabletId) => '/api/v1/tablets/$tabletId/home';

  static String voiceRegistrationPath(String tabletId) =>
      '/api/v1/tablets/$tabletId/voice-registration';

  static String patientRequestsPath(String tabletId) =>
      '/api/v1/tablets/$tabletId/requests';

  static String nurseCallsPath(String tabletId) =>
      '/api/v1/tablets/$tabletId/nurse-calls';

  static const String staffNurseCallsPath = '/api/v1/staff/nurse-calls';

  static String requestStatusPath(int requestId) =>
      '/api/v1/requests/$requestId';

  static String missionStatePath(int missionId) =>
      '/api/v1/missions/$missionId/state';

  static String missionCancelPath(int missionId) =>
      '/api/v1/missions/$missionId/cancel';

  static String sessionMessagesPath(int sessionId) =>
      '/api/v1/sessions/$sessionId/messages';

  static String returnHomePath(String tabletId) =>
      '/api/v1/tablets/$tabletId/return-home';

  static String quickPutBackPath(String tabletId) =>
      '/api/v1/tablets/$tabletId/quick-actions/put-back';
}
