package com.armi.project.domain.tablet.facade;

import java.util.List;

import org.springframework.stereotype.Component;

import com.armi.project.agent.client.AgentHealthClient;
import com.armi.project.agent.client.AgentPlanClient;
import com.armi.project.agent.dto.request.AgentPlanRequest;
import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.agent.service.AgentPlanActionExecutionContext;
import com.armi.project.agent.service.AgentPlanActionService;
import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.RequestErrorCode;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.service.RequestService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.tablet.converter.TabletRequestConverter;
import com.armi.project.domain.tablet.dto.request.PatientRequestCreateRequest;
import com.armi.project.domain.tablet.dto.response.PatientRequestCreateResponse;
import com.armi.project.domain.tablet.exception.TabletErrorCode;
import com.armi.project.domain.tablet.service.TabletService;

import lombok.RequiredArgsConstructor;

@Component
@RequiredArgsConstructor
public class TabletRequestFacade {

	private final TabletService tabletService;
	private final BedStationService bedStationService;
	private final PatientService patientService;
	private final SessionService sessionService;
	private final RequestService requestService;
	private final MissionService missionService;
	private final ChatMessageService chatMessageService;
	private final TabletRequestConverter tabletRequestConverter;
	private final AgentHealthClient agentHealthClient;
	private final AgentPlanClient agentPlanClient;
	private final AgentPlanActionService agentPlanActionService;

	public PatientRequestCreateResponse createRequest(
		String tabletId,
		PatientRequestCreateRequest request,
		JwtAuthenticationPrincipal principal
	) {
		validateTabletAccess(tabletId, principal);

		tabletService.getActiveTablet(tabletId);

		BedStationHomeContext ctx = bedStationService.getHomeContextByTabletId(tabletId);

		patientService.validateAdmittedStatus(ctx.patientId());

		Session session = sessionService.getOrCreateSession(ctx.patientId(), tabletId, ctx.bedStationId());

		if (requestService.hasActiveRequestByPatient(ctx.patientId())) {
			throw new BusinessException(RequestErrorCode.REQUEST_ALREADY_IN_PROGRESS);
		}

		if (missionService.hasActiveMission(session.getSessionId())) {
			throw new BusinessException(RequestErrorCode.MISSION_ALREADY_IN_PROGRESS);
		}

		Request newRequest = requestService.createRequest(session.getSessionId(), ctx.patientId());

		ChatMessage chatMessage = chatMessageService.createUserMessage(
			newRequest.getRequestId(),
			session.getSessionId(),
			ctx.patientId(),
			request.utterance()
		);

		try {
			validateAgentReady();
			requestService.changeStatus(newRequest, RequestStatus.AI_PROCESSING);
			AgentPlanResponse response = agentPlanClient.call(
				createAgentPlanRequest(tabletId, request, ctx, session, newRequest)
			);
			agentPlanActionService.executeSaveRequestMission(
				response.data(),
				new AgentPlanActionExecutionContext(newRequest, request.inputType())
			);
		} catch (AgentClientException e) {
			requestService.failRequest(newRequest);
			throw e;
		}

		return tabletRequestConverter.toResponse(newRequest, session, chatMessage);
	}

	private void validateAgentReady() {
		if (!agentHealthClient.isAgentReady()) {
			throw new AgentClientException(
				AgentClientFailureType.AGENT_UNAVAILABLE,
				"Agent가 현재 요청을 처리할 수 없습니다."
			);
		}
	}

	private AgentPlanRequest createAgentPlanRequest(
		String tabletId,
		PatientRequestCreateRequest request,
		BedStationHomeContext ctx,
		Session session,
		Request newRequest
	) {
		return new AgentPlanRequest(
			newRequest.getRequestId(),
			"request-" + newRequest.getRequestId(),
			session.getSessionId(),
			tabletId,
			ctx.patientId(),
			request.inputType().name(),
			request.utterance(),
			request.quickActionCode(),
			false,
			false,
			null,
			List.of(),
			new AgentPlanRequest.AgentPlanMetadata(
				"ROOM-" + ctx.roomCode(),
				"BED-" + ctx.bedNumber(),
				ctx.robotId()
			)
		);
	}

	private void validateTabletAccess(String tabletId, JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tabletId() == null || !principal.tabletId().equals(tabletId)) {
			throw new BusinessException(TabletErrorCode.TABLET_ACCESS_DENIED);
		}
	}
}
