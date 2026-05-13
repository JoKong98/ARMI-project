import 'models/armi_api_models.dart';

/// 태블릿 인증/홈 스냅샷 정보를 앱 실행 중 메모리에 저장하는 임시 세션 저장소.
///
/// 현재는 메모리 저장 방식이므로 앱을 완전히 종료하면 값이 사라진다.
/// 추후 자동 로그인/세션 유지가 필요하면 shared_preferences 기반으로 교체한다.
class ArmiTabletSessionStore {
  ArmiTabletSessionStore._();

  static String? tabletId;
  static int? patientId;
  static String? patientName;
  static int? bedStationId;
  static String? robotId;

  static String? accessToken;
  static String? tokenType;
  static int? expiresIn;

  static String? voiceState;
  static bool hasActiveSession = false;
  static bool hasActiveMission = false;
  static bool hasActiveNurseCall = false;
  static int? sessionId;

  static bool get hasSession {
    return tabletId != null &&
        tabletId!.isNotEmpty &&
        accessToken != null &&
        accessToken!.isNotEmpty;
  }

  static void saveAuth(TabletSetupAuthResDto auth) {
    tabletId = auth.tabletId;
    patientId = auth.patientId;
    patientName = auth.patientName;
    bedStationId = auth.bedStationId;
    robotId = auth.robotId;

    accessToken = auth.accessToken;
    tokenType = auth.tokenType;
    expiresIn = auth.expiresIn;
  }

  static void saveHomeSnapshot(ArmiHomeSnapshotDto snapshot) {
    tabletId = snapshot.tabletId;
    patientId = snapshot.patientId;
    patientName = snapshot.patientName ?? patientName;
    bedStationId = snapshot.bedStationId;
    robotId = snapshot.robotId;

    voiceState = snapshot.voiceState;
    hasActiveSession = snapshot.hasActiveSession;
    hasActiveMission = snapshot.hasActiveMission;
    hasActiveNurseCall = snapshot.hasActiveNurseCall;
  }

  static void clear() {
    tabletId = null;
    patientId = null;
    patientName = null;
    bedStationId = null;
    robotId = null;

    accessToken = null;
    tokenType = null;
    expiresIn = null;

    voiceState = null;
    hasActiveSession = false;
    hasActiveMission = false;
    hasActiveNurseCall = false;
    sessionId = null;
  }
}
