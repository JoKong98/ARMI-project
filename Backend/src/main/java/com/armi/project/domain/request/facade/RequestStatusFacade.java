package com.armi.project.domain.request.facade;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.request.converter.RequestStatusConverter;
import com.armi.project.domain.request.dto.response.RequestStatusResponse;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.service.RequestService;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class RequestStatusFacade {

	private final RequestService requestService;
	private final MissionService missionService;
	private final ChatMessageService chatMessageService;
	private final RequestStatusConverter requestStatusConverter;

	@Transactional(readOnly = true)
	public RequestStatusResponse getRequestStatus(Long requestId) {
		Request request = requestService.getRequest(requestId);
		Mission mission = missionService.findLatestByRequestId(requestId).orElse(null);
		ChatMessage latestMessage = chatMessageService.findLatestByRequestId(requestId).orElse(null);
		return requestStatusConverter.toResponse(request, mission, latestMessage);
	}
}
