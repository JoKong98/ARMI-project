package com.armi.project.common.security.websocket;

import lombok.Getter;
import lombok.RequiredArgsConstructor;

@Getter
@RequiredArgsConstructor
public enum WebSocketErrorCode {

	WS_UNAUTHORIZED("인증 정보가 없거나 유효하지 않습니다."),
	MISSION_CHANNEL_FORBIDDEN("해당 Mission 채널에 접근할 수 없습니다."),
	MISSION_CHANNEL_NOT_FOUND("해당 Mission 채널을 찾을 수 없습니다."),
	WS_INTERNAL_ERROR("웹소켓 서버 내부 오류가 발생했습니다.");

	private final String message;
}
