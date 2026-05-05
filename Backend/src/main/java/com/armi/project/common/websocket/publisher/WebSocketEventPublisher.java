package com.armi.project.common.websocket.publisher;

import com.armi.project.common.websocket.dto.WebSocketEvent;

public interface WebSocketEventPublisher {

	boolean publish(String destination, WebSocketEvent<?> event);

	boolean publishToTablet(String tabletId, WebSocketEvent<?> event);

	boolean publishToMission(Long missionId, WebSocketEvent<?> event);

	boolean publishToStaffNurseCalls(WebSocketEvent<?> event);

	boolean publishToStaffInquiries(WebSocketEvent<?> event);
}
