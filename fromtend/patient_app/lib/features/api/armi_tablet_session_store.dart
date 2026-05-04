import 'models/tablet_setup_auth_dto.dart';

/// 태블릿 인증 세션을 메모리에 보관한다.
///
/// 앱이 재시작되면 초기화되므로 앱 재시작 시 다시 인증이 필요하다.
class ArmiTabletSessionStore {
  ArmiTabletSessionStore._();

  static String? tabletId;
  static int? patientId;
  static int? bedStationId;
  static String? robotId;
  static String? accessToken;
  static String? tokenType;
  static int? expiresIn;

  static bool get isAuthenticated =>
      accessToken != null && accessToken!.isNotEmpty;

  static void save(TabletSetupAuthResDto data) {
    tabletId = data.tabletId;
    patientId = data.patientId;
    bedStationId = data.bedStationId;
    robotId = data.robotId;
    accessToken = data.accessToken;
    tokenType = data.tokenType;
    expiresIn = data.expiresIn;
  }

  static void clear() {
    tabletId = null;
    patientId = null;
    bedStationId = null;
    robotId = null;
    accessToken = null;
    tokenType = null;
    expiresIn = null;
  }
}
