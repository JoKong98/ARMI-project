import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:stomp_dart_client/stomp_dart_client.dart';

import 'armi_realtime_event.dart';

/// STOMP over native WebSocket 실시간 이벤트 수신 서비스.
///
/// 사용 순서:
/// 1. [connect] — 연결 및 tablet 채널 구독
/// 2. [subscribeSession] / [subscribeMission] — 세션·미션 채널 구독
/// 3. [events] 스트림에서 이벤트 소비
/// 4. [disconnect] — 앱 종료 또는 화면 dispose 시 호출
///
/// WebSocket 장애는 앱을 크래시시키지 않으며, 이벤트가 도달하지 않으면
/// REST 폴링이 단독으로 동작한다.
class ArmiRealtimeService {
  /// Spring STOMP native WebSocket endpoint.
  ///
  /// 주의:
  /// - native WebSocket: wss://...
  /// - SockJS: https://...
  ///
  /// 현재 서버는 native WebSocket STOMP 기준으로 연결한다.
  static const String defaultSocketUrl = 'wss://k14a208.p.ssafy.io/ws';

  final StreamController<ArmiRealtimeEvent> _controller =
      StreamController<ArmiRealtimeEvent>.broadcast();

  StompClient? _client;
  bool _isConnected = false;

  StompUnsubscribe? _tabletSub;
  StompUnsubscribe? _sessionSub;
  StompUnsubscribe? _missionSub;

  int? _subscribedSessionId;
  int? _subscribedMissionId;

  /// 수신된 [ArmiRealtimeEvent]를 방출하는 브로드캐스트 스트림.
  Stream<ArmiRealtimeEvent> get events => _controller.stream;

  bool get isConnected => _isConnected;

  // ── 연결 ────────────────────────────────────────────────────────────────────

  /// STOMP 연결을 시작하고, 연결 성공 시 tablet 채널을 구독한다.
  ///
  /// [token]이 null이 아니면 STOMP connect 헤더에 Authorization을 추가한다.
  void connect({required String tabletId, String? token}) {
    if (_isConnected || _client != null) {
      debugPrint('[Realtime] already connected, skip');
      return;
    }

    final headers = <String, String>{
      'accept-version': '1.2',
      'heart-beat': '10000,10000',
      if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
    };

    _client = StompClient(
      config: StompConfig(
        url: defaultSocketUrl,
        stompConnectHeaders: headers,
        webSocketConnectHeaders: headers,
        onConnect: (frame) => _onConnected(frame, tabletId: tabletId),
        onDisconnect: (_) => _onDisconnected(),
        onWebSocketError: (error) =>
            debugPrint('[Realtime] WebSocket error: $error'),
        onStompError: (frame) =>
            debugPrint('[Realtime] STOMP error: ${frame.body}'),
        onUnhandledFrame: (frame) =>
            debugPrint('[Realtime] unhandled frame: ${frame.command}'),
        reconnectDelay: const Duration(seconds: 5),
        heartbeatOutgoing: const Duration(seconds: 10),
        heartbeatIncoming: const Duration(seconds: 10),
      ),
    );

    _client!.activate();
    debugPrint('[Realtime] activating native WebSocket to $defaultSocketUrl');
  }

  void _onConnected(StompFrame frame, {required String tabletId}) {
    _isConnected = true;
    debugPrint('[Realtime] connected');
    subscribeTablet(tabletId);
  }

  void _onDisconnected() {
    _isConnected = false;
    debugPrint('[Realtime] disconnected');
  }

  // ── 채널 구독 ────────────────────────────────────────────────────────────────

  /// `/topic/tablets/{tabletId}` — 태블릿 레벨 이벤트 구독
  void subscribeTablet(String tabletId) {
    if (_client == null || !_isConnected) return;

    _tabletSub?.call(unsubscribeHeaders: {});
    _tabletSub = _client!.subscribe(
      destination: '/topic/tablets/$tabletId',
      callback: (frame) => _dispatch(frame),
    );

    debugPrint('[Realtime] subscribed /topic/tablets/$tabletId');
  }

  /// `/topic/tablets/{tabletId}/sessions/{sessionId}` — 세션(대화) 이벤트 구독
  ///
  /// 이미 동일한 sessionId를 구독 중이면 중복 구독을 건너뛴다.
  void subscribeSession({required String tabletId, required int sessionId}) {
    if (_client == null || !_isConnected) return;
    if (_subscribedSessionId == sessionId) return;

    _sessionSub?.call(unsubscribeHeaders: {});
    _subscribedSessionId = sessionId;

    _sessionSub = _client!.subscribe(
      destination: '/topic/tablets/$tabletId/sessions/$sessionId',
      callback: (frame) => _dispatch(frame),
    );

    debugPrint(
      '[Realtime] subscribed /topic/tablets/$tabletId/sessions/$sessionId',
    );
  }

  /// `/topic/missions/{missionId}` — 미션 상태 이벤트 구독
  ///
  /// 이미 동일한 missionId를 구독 중이면 중복 구독을 건너뛴다.
  void subscribeMission(int missionId) {
    if (_client == null || !_isConnected) return;
    if (_subscribedMissionId == missionId) return;

    _missionSub?.call(unsubscribeHeaders: {});
    _subscribedMissionId = missionId;

    _missionSub = _client!.subscribe(
      destination: '/topic/missions/$missionId',
      callback: (frame) => _dispatch(frame),
    );

    debugPrint('[Realtime] subscribed /topic/missions/$missionId');
  }

  /// 세션 구독 해제 (미션 구독은 유지)
  void unsubscribeSession() {
    _sessionSub?.call(unsubscribeHeaders: {});
    _sessionSub = null;
    _subscribedSessionId = null;
    debugPrint('[Realtime] unsubscribed session');
  }

  /// 미션 구독 해제 (세션 구독은 유지)
  void unsubscribeMission() {
    _missionSub?.call(unsubscribeHeaders: {});
    _missionSub = null;
    _subscribedMissionId = null;
    debugPrint('[Realtime] unsubscribed mission');
  }

  // ── 이벤트 파싱 & 방출 ────────────────────────────────────────────────────────

  void _dispatch(StompFrame frame) {
    try {
      final body = frame.body;
      if (body == null || body.trim().isEmpty) return;

      final decoded = jsonDecode(body);
      if (decoded is! Map<String, dynamic>) {
        debugPrint('[Realtime] ignored non-object payload: $body');
        return;
      }

      final event = ArmiRealtimeEvent.fromJson(decoded);
      debugPrint('[Realtime] event received: $event');

      if (!_controller.isClosed) {
        _controller.add(event);
      }
    } catch (error, stackTrace) {
      debugPrint('[Realtime] dispatch error: $error');
      debugPrintStack(stackTrace: stackTrace);
    }
  }

  // ── 연결 해제 ────────────────────────────────────────────────────────────────

  /// 모든 구독을 해제하고 STOMP 연결을 종료한다.
  Future<void> disconnect() async {
    _tabletSub?.call(unsubscribeHeaders: {});
    _sessionSub?.call(unsubscribeHeaders: {});
    _missionSub?.call(unsubscribeHeaders: {});

    _tabletSub = null;
    _sessionSub = null;
    _missionSub = null;

    _subscribedSessionId = null;
    _subscribedMissionId = null;
    _isConnected = false;

    try {
      _client?.deactivate();
    } catch (error) {
      debugPrint('[Realtime] deactivate error: $error');
    }

    _client = null;
    debugPrint('[Realtime] disconnected and cleaned up');
  }

  /// [disconnect] 후 스트림 컨트롤러를 닫는다. 앱 전체 종료 시에만 호출한다.
  Future<void> dispose() async {
    await disconnect();
    await _controller.close();
  }
}