import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:stomp_dart_client/stomp_dart_client.dart';

import 'armi_realtime_event.dart';

// ── 연결 상태 enum ─────────────────────────────────────────────────────────────

enum WsConnectionState {
  /// 한 번도 연결하지 않았거나 명시적으로 disconnect() 한 상태.
  disconnected,

  /// activate() 직후, onConnect 콜백이 오기 전.
  connecting,

  /// STOMP onConnect 콜백 수신 후 정상 연결 상태.
  connected,

  /// 끊김 감지 후 3 s 대기 중이거나 재연결 시도 중.
  reconnecting,

  /// 토큰 오류 등으로 재연결을 포기한 상태.
  failed,
}

// ── ArmiRealtimeService ────────────────────────────────────────────────────────

/// STOMP over native WebSocket 실시간 이벤트 수신 서비스.
///
/// 연결 관리:
/// - [connect] — 최초 연결 및 tablet 채널 구독
/// - [subscribeSession] / [subscribeMission] — 세션·미션 채널 구독
/// - [disconnect] — 명시적 종료
/// - [dispose]  — 앱 전체 종료 시 스트림 닫기
///
/// 재연결:
/// - 끊김 감지(onDisconnect / onWebSocketError / onStompError) 시
///   3 s 후 자동 재연결을 시도한다.
/// - 재연결 성공 시 subscription registry 를 기준으로 topic 을 재구독하고
///   [onReconnected] 콜백을 호출한다.
/// - 토큰이 없거나 STOMP 인증 에러가 발생하면 재연결을 중단하고
///   상태를 [WsConnectionState.failed] 로 전환한다.
class ArmiRealtimeService {
  static const String _defaultSocketUrl = 'wss://k14a208.p.ssafy.io/ws';

  /// 연속 재연결 실패 허용 횟수. 초과 시 [WsConnectionState.failed] 로 전환.
  static const int _maxReconnectAttempts = 10;

  // ── 이벤트 스트림 ─────────────────────────────────────────────────────────────

  final StreamController<ArmiRealtimeEvent> _controller =
      StreamController<ArmiRealtimeEvent>.broadcast();

  final StreamController<WsConnectionState> _stateController =
      StreamController<WsConnectionState>.broadcast();

  /// 수신된 [ArmiRealtimeEvent]를 방출하는 브로드캐스트 스트림.
  Stream<ArmiRealtimeEvent> get events => _controller.stream;

  /// 연결 상태 변경을 방출하는 브로드캐스트 스트림.
  Stream<WsConnectionState> get connectionStateStream =>
      _stateController.stream;

  // ── 상태 ──────────────────────────────────────────────────────────────────────

  WsConnectionState _state = WsConnectionState.disconnected;

  WsConnectionState get connectionState => _state;
  bool get isConnected => _state == WsConnectionState.connected;

  // ── STOMP 클라이언트 ──────────────────────────────────────────────────────────

  StompClient? _client;

  /// 클라이언트 세대 카운터.
  ///
  /// _destroyClient() 호출마다 증가한다.
  /// 각 StompClient 의 콜백 클로저는 생성 시점의 세대 값을 캡처하여
  /// 구 클라이언트의 지연 콜백이 현재 상태를 오염시키지 않도록 막는다.
  int _clientGeneration = 0;

  // ── Reconnect 제어 ────────────────────────────────────────────────────────────

  /// 중복 reconnect 방지 lock.
  bool _isReconnecting = false;
  Timer? _reconnectTimer;

  /// 현재 연결 사이클의 연속 재연결 시도 횟수.
  ///
  /// [_onConnected] 또는 [connect]/[disconnect] 호출 시 0 으로 리셋된다.
  int _reconnectAttempts = 0;

  /// 한 번이라도 onConnect 성공한 적 있는지 (초기 연결 vs 재연결 구분).
  bool _everConnected = false;

  // ── 연결 파라미터 (재연결 시 재사용) ───────────────────────────────────────────

  String? _tabletId;
  String? _token;

  // ── Subscription registry ─────────────────────────────────────────────────────
  //
  // 재연결 후 어떤 topic 을 재구독해야 하는지 기억한다.
  // 실제 StompUnsubscribe 핸들은 _activeSubs 에 보관한다.

  String? _registeredTabletId;
  int? _registeredSessionId;
  int? _registeredMissionId;

  final Map<String, StompUnsubscribe> _activeSubs = {};

  // ── 콜백 ──────────────────────────────────────────────────────────────────────

  /// 재연결 + 재구독 완료 후 REST fallback 재동기화를 위해 호출되는 콜백.
  void Function()? onReconnected;

  // ── 공개 제어 API ─────────────────────────────────────────────────────────────

  /// STOMP 연결을 시작하고, 연결 성공 시 tablet 채널을 구독한다.
  ///
  /// 이미 연결 중이거나, 연결된 상태이거나, 재연결 대기 중이면 아무것도 하지 않는다.
  void connect({required String tabletId, String? token}) {
    if (_state == WsConnectionState.connected ||
        _state == WsConnectionState.connecting ||
        _state == WsConnectionState.reconnecting) {
      debugPrint('[WS CONNECT] skip — already $_state');
      return;
    }

    _tabletId = tabletId;
    _token = token;
    _registeredTabletId = tabletId;
    _reconnectAttempts = 0;

    _setState(WsConnectionState.connecting);
    _createAndActivate();
  }

  // ── 채널 구독 (공개) ──────────────────────────────────────────────────────────

  /// `/topic/tablets/{tabletId}` 구독.
  void subscribeTablet(String tabletId) {
    _registeredTabletId = tabletId;
    if (isConnected) _doSubscribeTablet(tabletId);
  }

  /// `/topic/tablets/{tabletId}/sessions/{sessionId}` 구독.
  ///
  /// 이미 동일 sessionId를 구독 중이면 건너뛴다.
  void subscribeSession({required String tabletId, required int sessionId}) {
    if (_registeredSessionId == sessionId) return;
    _registeredSessionId = sessionId;
    if (isConnected) _doSubscribeSession(tabletId, sessionId);
    debugPrint('[WS RESUBSCRIBE] session registered: $sessionId');
  }

  /// `/topic/missions/{missionId}` 구독.
  ///
  /// 이미 동일 missionId를 구독 중이면 건너뛴다.
  void subscribeMission(int missionId) {
    if (_registeredMissionId == missionId) return;
    _registeredMissionId = missionId;
    if (isConnected) _doSubscribeMission(missionId);
    debugPrint('[WS RESUBSCRIBE] mission registered: $missionId');
  }

  /// 세션 구독 해제 및 registry 에서 제거.
  void unsubscribeSession() {
    final tabletId = _registeredTabletId;
    final sessionId = _registeredSessionId;
    if (tabletId != null && sessionId != null) {
      final topic = '/topic/tablets/$tabletId/sessions/$sessionId';
      _cancelSub(topic);
    }
    _registeredSessionId = null;
    debugPrint('[WS DISCONNECT] unsubscribed session');
  }

  /// 미션 구독 해제 및 registry 에서 제거.
  void unsubscribeMission() {
    final missionId = _registeredMissionId;
    if (missionId != null) {
      final topic = '/topic/missions/$missionId';
      _cancelSub(topic);
    }
    _registeredMissionId = null;
    debugPrint('[WS DISCONNECT] unsubscribed mission');
  }

  // ── 연결 해제 ─────────────────────────────────────────────────────────────────

  /// 모든 구독을 해제하고 STOMP 연결을 종료한다. 재연결하지 않는다.
  Future<void> disconnect() async {
    _isReconnecting = false;
    _reconnectAttempts = 0;
    _reconnectTimer?.cancel();
    _reconnectTimer = null;

    _activeSubs.clear();
    _registeredSessionId = null;
    _registeredMissionId = null;
    _registeredTabletId = null;
    _everConnected = false;

    _setState(WsConnectionState.disconnected);
    _destroyClient();
    debugPrint('[WS DISCONNECT] disconnected and cleaned up');
  }

  /// [disconnect] 후 스트림 컨트롤러를 닫는다. 앱 전체 종료 시에만 호출한다.
  Future<void> dispose() async {
    await disconnect();
    if (!_controller.isClosed) await _controller.close();
    if (!_stateController.isClosed) await _stateController.close();
  }

  // ── STOMP 클라이언트 생성/파괴 ─────────────────────────────────────────────────

  void _createAndActivate() {
    final token = _token;
    if (token == null || token.isEmpty) {
      debugPrint('[WS TOKEN INVALID] no token — cannot connect');
      _setState(WsConnectionState.failed);
      _isReconnecting = false;
      return;
    }

    final tabletId = _tabletId;
    if (tabletId == null || tabletId.isEmpty) {
      debugPrint('[WS CONNECT] no tabletId — cannot connect');
      _setState(WsConnectionState.failed);
      _isReconnecting = false;
      return;
    }

    _destroyClient();

    // _destroyClient() 가 세대를 증가시켰으므로 현재 세대를 캡처한다.
    // 아래 콜백들은 이 값과 현재 _clientGeneration 을 비교해
    // 구 클라이언트에서 온 지연 콜백을 무시한다.
    final int gen = _clientGeneration;

    final headers = <String, String>{
      'Authorization': 'Bearer $token',
      'accept-version': '1.2',
      'heart-beat': '10000,10000', // 클라이언트→서버 10s, 서버→클라이언트 10s 요청
    };

    _client = StompClient(
      config: StompConfig(
        url: _defaultSocketUrl,
        stompConnectHeaders: headers,
        webSocketConnectHeaders: headers,
        onConnect: (frame) {
          if (gen != _clientGeneration) return;
          _onConnected(frame);
        },
        onDisconnect: (_) {
          if (gen != _clientGeneration) return;
          _onDisconnectDetected('onDisconnect');
        },
        onWebSocketError: (error) {
          if (gen != _clientGeneration) return;
          _onDisconnectDetected('onWebSocketError: $error');
        },
        onStompError: (frame) {
          if (gen != _clientGeneration) return;
          _onStompError(frame);
        },
        onUnhandledFrame: (frame) =>
            debugPrint('[WS ERROR] unhandled frame: ${frame.command}'),
        onDebugMessage: kDebugMode
            ? (String msg) => debugPrint('[WS HEARTBEAT] $msg')
            : (String _) {},
        // 자체 reconnect 루프를 사용하므로 stomp_dart_client 내장 reconnect 비활성화.
        reconnectDelay: Duration.zero,
        heartbeatOutgoing: const Duration(milliseconds: 10000),
        heartbeatIncoming: const Duration(milliseconds: 15000), // 15s 내 PONG 없으면 reconnect
        connectionTimeout: const Duration(milliseconds: 10000),
      ),
    );

    _client!.activate();
    debugPrint('[WS CONNECT] activating → $_defaultSocketUrl (tabletId=$tabletId)');
  }

  void _destroyClient() {
    // 세대를 먼저 증가시켜 기존 클라이언트의 모든 콜백을 무효화한다.
    _clientGeneration++;
    try {
      _client?.deactivate();
    } catch (e) {
      debugPrint('[WS ERROR] deactivate error: $e');
    }
    _client = null;
    _activeSubs.clear();
  }

  // ── STOMP 이벤트 핸들러 ───────────────────────────────────────────────────────

  void _onConnected(StompFrame frame) {
    final wasReconnect = _everConnected;
    _everConnected = true;
    _isReconnecting = false;
    _reconnectAttempts = 0;
    _reconnectTimer?.cancel();
    _reconnectTimer = null;

    // 서버가 응답한 CONNECTED 프레임 헤더 전체 출력
    debugPrint('[WS CONNECTED FRAME] headers=${frame.headers}');

    _setState(WsConnectionState.connected);

    if (wasReconnect) {
      debugPrint('[WS RECONNECT] connected — resubscribing all topics');
      _resubscribeAll();
      onReconnected?.call();
    } else {
      debugPrint('[WS CONNECT] connected');
      final tabletId = _registeredTabletId;
      if (tabletId != null) _doSubscribeTablet(tabletId);
    }
  }

  void _onDisconnectDetected(String source) {
    debugPrint('[WS DISCONNECT] detected — source=$source state=$_state');

    if (_state == WsConnectionState.disconnected ||
        _state == WsConnectionState.failed) {
      return;
    }

    // 기존 subscriptions 는 죽었으므로 핸들 정리 (registry 는 유지).
    _activeSubs.clear();

    _scheduleReconnect();
  }

  void _onStompError(StompFrame frame) {
    final body = frame.body ?? '';
    debugPrint('[WS ERROR] STOMP error: $body');

    // 토큰 관련 인증 실패 → 재연결 중단
    final bodyUpper = body.toUpperCase();
    if (bodyUpper.contains('401') ||
        bodyUpper.contains('UNAUTHORIZED') ||
        bodyUpper.contains('INVALID_TOKEN') ||
        bodyUpper.contains('ACCESS_DENIED') ||
        bodyUpper.contains('FORBIDDEN')) {
      debugPrint('[WS TOKEN INVALID] auth error — stopping reconnect');
      _isReconnecting = false;
      _reconnectTimer?.cancel();
      _setState(WsConnectionState.failed);
      return;
    }

    _onDisconnectDetected('onStompError');
  }

  // ── Reconnect 흐름 ────────────────────────────────────────────────────────────

  void _scheduleReconnect() {
    if (_isReconnecting) {
      debugPrint('[WS RECONNECT] already reconnecting — skip');
      return;
    }

    _reconnectAttempts++;
    if (_reconnectAttempts > _maxReconnectAttempts) {
      debugPrint(
        '[WS RECONNECT] max attempts ($_maxReconnectAttempts) reached — giving up',
      );
      _setState(WsConnectionState.failed);
      return;
    }

    _isReconnecting = true;
    _setState(WsConnectionState.reconnecting);

    _reconnectTimer?.cancel();
    _reconnectTimer = Timer(
      const Duration(milliseconds: 3000),
      _attemptReconnect,
    );
    debugPrint(
      '[WS RECONNECT] scheduled in 3 s '
      '(attempt $_reconnectAttempts/$_maxReconnectAttempts)',
    );
  }

  void _attemptReconnect() {
    if (!_isReconnecting) return;

    final token = _token;
    if (token == null || token.isEmpty) {
      debugPrint('[WS TOKEN INVALID] no token on reconnect — stopping');
      _isReconnecting = false;
      _setState(WsConnectionState.failed);
      return;
    }

    // _createAndActivate() 전에 lock을 해제한다.
    // 연결 시도가 실패하면 _onDisconnectDetected() → _scheduleReconnect()가
    // 다시 lock을 잡고 다음 시도를 예약해야 하기 때문이다.
    // lock이 풀려 있는 짧은 구간에 중복 disconnect 이벤트가 오더라도
    // _destroyClient()의 generation 증가가 구 클라이언트 콜백을 무효화한다.
    _isReconnecting = false;
    debugPrint('[WS RECONNECT] attempting...');
    _createAndActivate();
  }

  // ── Subscription registry 재구독 ──────────────────────────────────────────────

  void _resubscribeAll() {
    final tabletId = _registeredTabletId;

    if (tabletId != null) {
      _doSubscribeTablet(tabletId);
    }

    final sessionId = _registeredSessionId;
    if (sessionId != null && tabletId != null) {
      _doSubscribeSession(tabletId, sessionId);
    }

    final missionId = _registeredMissionId;
    if (missionId != null) {
      _doSubscribeMission(missionId);
    }

    debugPrint(
      '[WS RESUBSCRIBE] done — '
      'tablet=$tabletId session=$sessionId mission=$missionId',
    );
  }

  // ── 구독 실제 실행 (내부) ──────────────────────────────────────────────────────

  void _doSubscribeTablet(String tabletId) {
    final topic = '/topic/tablets/$tabletId';
    _subscribeTopic(topic);
    debugPrint('[WS RESUBSCRIBE] $topic');
  }

  void _doSubscribeSession(String tabletId, int sessionId) {
    final topic = '/topic/tablets/$tabletId/sessions/$sessionId';
    _subscribeTopic(topic);
    debugPrint('[WS RESUBSCRIBE] $topic');
  }

  void _doSubscribeMission(int missionId) {
    final topic = '/topic/missions/$missionId';
    _subscribeTopic(topic);
    debugPrint('[WS RESUBSCRIBE] $topic');
  }

  void _subscribeTopic(String topic) {
    final client = _client;
    if (client == null || !isConnected) return;

    // 기존 구독 해제 후 재구독 (중복 방지).
    _cancelSub(topic);

    debugPrint('[WS → SUBSCRIBE] $topic');
    final unsub = client.subscribe(
      destination: topic,
      callback: _dispatch,
    );
    _activeSubs[topic] = unsub;
    debugPrint('[WS ✓ SUBSCRIBED] $topic');
  }

  void _cancelSub(String topic) {
    try {
      _activeSubs[topic]?.call(unsubscribeHeaders: {});
    } catch (_) {}
    _activeSubs.remove(topic);
  }

  // ── 이벤트 파싱 & 방출 ────────────────────────────────────────────────────────

  void _dispatch(StompFrame frame) {
    try {
      final body = frame.body;
      debugPrint('[WS ← RECV] topic=${frame.headers['destination']} body=$body');
      if (body == null || body.trim().isEmpty) return;

      final decoded = jsonDecode(body);
      if (decoded is! Map<String, dynamic>) {
        debugPrint('[WS ERROR] ignored non-object payload');
        return;
      }

      final event = ArmiRealtimeEvent.fromJson(decoded);
      debugPrint('[WS ← EVENT] $event');

      if (!_controller.isClosed) {
        _controller.add(event);
      }
    } catch (error, stackTrace) {
      debugPrint('[WS ERROR] dispatch error: $error');
      debugPrintStack(stackTrace: stackTrace);
    }
  }

  // ── 상태 전환 ─────────────────────────────────────────────────────────────────

  void _setState(WsConnectionState next) {
    if (_state == next) return;
    _state = next;
    debugPrint('[WS CONNECT] state → $next');
    if (!_stateController.isClosed) {
      _stateController.add(next);
    }
  }
}
