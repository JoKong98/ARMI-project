package com.armi.project.common.security.websocket;

import java.security.Principal;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.simp.stomp.StompCommand;
import org.springframework.messaging.simp.stomp.StompHeaderAccessor;
import org.springframework.messaging.support.ChannelInterceptor;
import org.springframework.messaging.support.MessageHeaderAccessor;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.stereotype.Component;

import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.mission.repository.MissionRepository;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class MissionSubscriptionChannelInterceptor implements ChannelInterceptor {

	private static final Pattern MISSION_TOPIC_PATTERN = Pattern.compile("^/topic/missions/(\\d+)$");
	private final MissionRepository missionRepository;

	@Override
	public Message<?> preSend(Message<?> message, MessageChannel channel) {
		StompHeaderAccessor accessor = MessageHeaderAccessor.getAccessor(message, StompHeaderAccessor.class);
		
		if (!isSubscribeRequest(accessor)) {
			return message;
		}

		String destination = accessor.getDestination();
		if (destination == null) {
			return message;
		}

		Long missionId = extractMissionId(destination);
		if (missionId == null) {
			return message; // Not a mission subscription destination
		}

		JwtAuthenticationPrincipal principal = extractPrincipal(accessor.getUser());
		if (principal == null || principal.tabletId() == null) {
			throw new WebSocketSubscriptionException(WebSocketErrorCode.WS_UNAUTHORIZED);
		}

		verifySubscriptionPermission(principal.tabletId(), missionId);

		return message;
	}

	private boolean isSubscribeRequest(StompHeaderAccessor accessor) {
		return accessor != null && StompCommand.SUBSCRIBE.equals(accessor.getCommand());
	}

	private Long extractMissionId(String destination) {
		Matcher matcher = MISSION_TOPIC_PATTERN.matcher(destination);
		if (matcher.matches()) {
			return Long.valueOf(matcher.group(1));
		}
		return null;
	}

	private void verifySubscriptionPermission(String currentTabletId, Long missionId) {
		String missionTabletId = missionRepository.findSessionTabletIdByMissionId(missionId)
			.orElseThrow(() -> new WebSocketSubscriptionException(WebSocketErrorCode.MISSION_CHANNEL_NOT_FOUND));

		if (!currentTabletId.equals(missionTabletId)) {
			throw new WebSocketSubscriptionException(WebSocketErrorCode.MISSION_CHANNEL_FORBIDDEN);
		}
	}

	private JwtAuthenticationPrincipal extractPrincipal(Principal user) {
		if (user instanceof UsernamePasswordAuthenticationToken authentication
			&& authentication.getPrincipal() instanceof JwtAuthenticationPrincipal principal) {
			return principal;
		}
		return null;
	}
}
