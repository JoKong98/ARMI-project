package com.armi.project.domain.request.facade;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.request.converter.RequestStatusConverter;
import com.armi.project.domain.request.dto.response.RequestStatusResponse;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.service.RequestService;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class RequestStatusFacade {

	private final RequestService requestService;
	private final MissionRepository missionRepository;
	private final ChatMessageRepository chatMessageRepository;
	private final RequestStatusConverter requestStatusConverter;

	@Transactional(readOnly = true)
	public RequestStatusResponse getRequestStatus(Long requestId) {
		Request request = requestService.getRequest(requestId);
		Mission mission = missionRepository.findTopByRequestIdOrderByUpdatedAtDesc(requestId).orElse(null);
		ChatMessage latestMessage = chatMessageRepository.findTopByRequestIdOrderByCreatedAtDesc(requestId)
			.orElse(null);
		return requestStatusConverter.toResponse(request, mission, latestMessage);
	}
}
