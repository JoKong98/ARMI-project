package com.armi.project.domain.tablet.facade;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Component;

import com.armi.project.agent.client.AgentHealthClient;
import com.armi.project.agent.client.AgentPlanClient;
import com.armi.project.agent.dto.request.AgentPlanRequest;
import com.armi.project.agent.dto.response.AgentPlanResponse;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentState;
import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.agent.service.AgentPlanActionExecutionContext;
import com.armi.project.agent.service.AgentPlanActionExecutionResult;
import com.armi.project.agent.service.AgentPlanActionService;
import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.RequestErrorCode;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.controlpc.dto.EmergencyStopDispatchCommand;
import com.armi.project.controlpc.dto.RobotControlDispatchResult;
import com.armi.project.controlpc.service.RobotControlDispatchService;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.patient.service.PatientService;
import com.armi.project.domain.request.entity.Request;
import com.armi.project.domain.request.entity.RequestStatus;
import com.armi.project.domain.request.service.RequestService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.exception.SessionErrorCode;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.domain.tablet.converter.TabletRequestConverter;
import com.armi.project.domain.tablet.dto.request.PatientRequestCreateRequest;
import com.armi.project.domain.tablet.dto.response.EmergencyStopResponse;
import com.armi.project.domain.tablet.dto.response.PatientRequestCreateResponse;
import com.armi.project.domain.tablet.exception.TabletErrorCode;
import com.armi.project.domain.tablet.service.TabletService;
import com.armi.project.realtime.publisher.RealtimePublisher;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@Slf4j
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
	private final RobotControlDispatchService robotControlDispatchService;
	private final RealtimePublisher realtimePublisher;
	private final ObjectProvider<TabletRuntimeStateStore> tabletRuntimeStateStoreProvider;
	private final ObjectProvider<MissionRuntimeStateStore> missionRuntimeStateStoreProvider;

	public PatientRequestCreateResponse createRequest(
		String tabletId,
		PatientRequestCreateRequest request,
		JwtAuthenticationPrincipal principal
	) {
		validateTabletAccess(tabletId, principal);

		tabletService.getActiveTablet(tabletId);

		BedStationHomeContext ctx = bedStationService.getHomeContextByTabletId(tabletId);

		patientService.validateAdmittedStatus(ctx.patientId());

		Session session = resolveSession(ctx.patientId(), tabletId, ctx.bedStationId());

		if (requestService.hasActiveConversationRequest(session.getSessionId())) {
			throw new BusinessException(RequestErrorCode.ACTIVE_CONVERSATION_CONFLICT);
		}

		Request newRequest = requestService.createRequest(session.getSessionId(), ctx.patientId());
		updateTabletRuntimeState(tabletId, session, null, null, true, false, false);
		publishRealtimeSafely(() -> realtimePublisher.publishTabletRequestReceived(
			tabletId,
			newRequest.getRequestId(),
			session.getSessionId(),
			newRequest.getRequestStatus().name()
		));

		ChatMessage chatMessage;
		try {
			chatMessage = chatMessageService.createUserMessage(
				newRequest.getRequestId(),
				session.getSessionId(),
				ctx.patientId(),
				request.utterance()
			);
			publishRealtimeSafely(() -> realtimePublisher.publishTabletChatMessageCreated(
				tabletId,
				session.getSessionId(),
				chatMessage.getChatMessageId(),
				"USER",
				chatMessage.getUserText()
			));
			publishRealtimeSafely(() -> realtimePublisher.publishSessionChatMessage(
				tabletId,
				session.getSessionId(),
				chatMessage.getChatMessageId(),
				"USER",
				chatMessage.getUserText(),
				null,
				null,
				chatMessage.getCreatedAt()
			));
			validateAgentReady();
			requestService.changeStatus(newRequest, RequestStatus.AI_PROCESSING);
			AgentPlanResponse response = agentPlanClient.call(
				createAgentPlanRequest(tabletId, request, ctx, session, newRequest)
			);
			AgentPlanResponse.AgentPlanData data = response.data();
			publishRealtimeSafely(() -> realtimePublisher.publishTabletAiResponse(
				tabletId,
				newRequest.getRequestId(),
				session.getSessionId(),
				data.responseText()
			));
			ChatMessage respondedMessage = chatMessageService.respondToMessage(
				chatMessage,
				data.responseText(),
				data.intent(),
				data.taskType()
			);
			publishRealtimeSafely(() -> realtimePublisher.publishTabletChatMessageCreated(
				tabletId,
				session.getSessionId(),
				respondedMessage.getChatMessageId(),
				"AI",
				respondedMessage.getAiResponseText()
			));
			publishRealtimeSafely(() -> realtimePublisher.publishSessionChatMessage(
				tabletId,
				session.getSessionId(),
				respondedMessage.getChatMessageId(),
				"AI",
				respondedMessage.getAiResponseText(),
				data.intent().name(),
				null,
				respondedMessage.getRespondedAt()
			));
			if (Boolean.TRUE.equals(data.requiresConfirmation())) {
				publishRealtimeSafely(() -> realtimePublisher.publishTabletConfirmationRequired(
					tabletId,
					newRequest.getRequestId(),
					session.getSessionId(),
					respondedMessage.getChatMessageId(),
					data.confirmationQuestion(),
					data.intent().name()
				));
				publishRealtimeSafely(() -> realtimePublisher.publishSessionConfirmationRequired(
					tabletId,
					session.getSessionId(),
					"AI",
					data.confirmationQuestion(),
					data.intent().name(),
					null,
					true,
					respondedMessage.getRespondedAt()
				));
			}
			List<AgentPlanActionExecutionResult> actionResults = agentPlanActionService.execute(
				data,
				new AgentPlanActionExecutionContext(newRequest, request.inputType())
			);
			completeRequestAfterAgentPlan(newRequest, data);
			handleActionResults(tabletId, session, newRequest, data, actionResults);
		} catch (AgentClientException e) {
			requestService.failRequest(newRequest);
			publishRealtimeSafely(() -> realtimePublisher.publishTabletError(
				tabletId,
				newRequest.getRequestId(),
				session.getSessionId(),
				e.getMessage()
			));
			throw e;
		} catch (Exception e) {
			requestService.failRequest(newRequest);
			throw e;
		}

		return tabletRequestConverter.toResponse(newRequest, session, chatMessage);
	}

	private void completeRequestAfterAgentPlan(Request request, AgentPlanResponse.AgentPlanData data) {
		if (data.agentState() == AgentState.FALLBACK) {
			requestService.changeStatus(request, RequestStatus.FALLBACK);
			return;
		}
		if (data.agentState() == AgentState.POLICY_BLOCKED) {
			requestService.changeStatus(request, RequestStatus.POLICY_BLOCKED);
			return;
		}
		if (data.agentState() == AgentState.ERROR) {
			requestService.failRequest(request);
			return;
		}
		requestService.changeStatus(request, RequestStatus.COMPLETED);
	}

	public EmergencyStopResponse emergencyStop(String tabletId, JwtAuthenticationPrincipal principal) {
		validateTabletAccess(tabletId, principal);
		tabletService.getActiveTablet(tabletId);
		BedStationHomeContext context = bedStationService.getHomeContextByTabletId(tabletId);
		patientService.validateAdmittedStatus(context.patientId());
		Session session = sessionService.findActiveSession(tabletId).orElse(null);

		RobotControlDispatchResult result = robotControlDispatchService.emergencyStop(new EmergencyStopDispatchCommand(
			tabletId,
			context.robotId(),
			null,
			session == null ? null : session.getSessionId(),
			context.patientId(),
			context.bedStationId(),
			"태블릿 긴급정지 API 요청",
			null,
			null
		));
		if (!result.success()) {
			throwEmergencyStopException(result);
		}
		publishRealtimeSafely(() -> realtimePublisher.publishTabletSafetyStop(
			tabletId,
			result.missionId(),
			context.robotId(),
			RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
			result.message(),
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE
		));

		return new EmergencyStopResponse(
			result.missionId(),
			context.robotId(),
			"CANCELED",
			RobotControlDispatchService.SAFETY_STOP_TASK_STATUS,
			RobotControlDispatchService.EMERGENCY_STOP_ERROR_CODE,
			RobotControlDispatchService.EMERGENCY_STOP_FAIL_REASON,
			java.time.OffsetDateTime.now()
		);
	}

	private void validateAgentReady() {
		if (!agentHealthClient.isAgentReady()) {
			throw new AgentClientException(
				AgentClientFailureType.AGENT_UNAVAILABLE,
				"Agent가 현재 요청을 처리할 수 없습니다."
			);
		}
	}

	private void handleActionResults(
		String tabletId,
		Session session,
		Request request,
		AgentPlanResponse.AgentPlanData data,
		List<AgentPlanActionExecutionResult> actionResults
	) {
		if (actionResults == null) {
			return;
		}

		Long missionId = actionResults.stream()
			.filter(result -> result.success() && ActionType.SAVE_REQUEST_MISSION == result.actionType())
			.map(result -> parseLong(result.resultRefId()))
			.flatMap(Optional::stream)
			.findFirst()
			.orElse(null);

		Long nurseCallId = actionResults.stream()
			.filter(result -> result.success() && ActionType.TRIGGER_NURSE_CALL == result.actionType())
			.map(result -> parseLong(result.resultRefId()))
			.flatMap(Optional::stream)
			.findFirst()
			.orElse(null);

		boolean missionActive = false;
		if (missionId != null) {
			Mission mission = missionService.findMission(missionId).orElse(null);
			missionActive = mission != null && !mission.getMissionStatus().isTerminal();
			if (missionActive) {
				updateMissionRuntimeState(tabletId, session, request, missionId, data.intent(), mission.getMissionStatus());
				publishRealtimeSafely(() -> realtimePublisher.publishTabletMissionCreated(
					tabletId,
					missionId,
					request.getRequestId(),
					session.getSessionId(),
					data.taskType().name(),
					data.intent().name(),
					mission.getMissionStatus()
				));
			}
		}

		if (missionId != null || nurseCallId != null) {
			updateTabletRuntimeState(
				tabletId,
				session,
				missionActive ? missionId : null,
				nurseCallId,
				true,
				missionActive,
				nurseCallId != null
			);
		}
	}

	private Optional<Long> parseLong(String value) {
		if (value == null) {
			return Optional.empty();
		}
		try {
			return Optional.of(Long.parseLong(value));
		} catch (NumberFormatException e) {
			return Optional.empty();
		}
	}

	private void publishRealtimeSafely(Runnable publisher) {
		try {
			publisher.run();
		} catch (RuntimeException e) {
			log.warn("Realtime publish failed in tablet request flow.", e);
		}
	}

	private void updateTabletRuntimeState(
		String tabletId,
		Session session,
		Long missionId,
		Long nurseCallId,
		boolean hasActiveSession,
		boolean hasActiveMission,
		boolean hasActiveNurseCall
	) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("tablet request tablet runtime update", () -> store.update(new UpdateTabletRuntimeStateCommand(
			tabletId,
			session.getPatientId(),
			session.getBedStationId(),
			null,
			session.getSessionId(),
			missionId,
			nurseCallId,
			hasActiveSession,
			hasActiveMission,
			hasActiveNurseCall,
			OffsetDateTime.now()
		)));
	}

	private void updateMissionRuntimeState(
		String tabletId,
		Session session,
		Request request,
		Long missionId,
		com.armi.project.domain.mission.entity.Intent intent,
		MissionStatus missionStatus
	) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("tablet request mission runtime update", () -> store.update(new UpdateMissionRuntimeStateCommand(
			missionId,
			request.getRequestId(),
			session.getSessionId(),
			session.getPatientId(),
			tabletId,
			session.getBedStationId(),
			null,
			intent,
			missionStatus,
			null,
			null,
			null,
			null,
			null,
			null,
			null,
			null,
			null,
			null,
			OffsetDateTime.now()
		)));
	}

	private void safeRuntimeUpdate(String operation, Runnable update) {
		try {
			update.run();
		} catch (RuntimeException e) {
			log.warn("Redis runtime update 실패를 무시합니다. operation={}", operation, e);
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
			new AgentPlanRequest.AgentPlanMetadata(
				ctx.bedStationId(),
				ctx.roomCode(),
				ctx.bedNumber(),
				ctx.robotId(),
				OffsetDateTime.now()
			)
		);
	}

	private Session resolveSession(Long patientId, String tabletId, Long bedStationId) {
		try {
			return sessionService.getOrCreateSession(patientId, tabletId, bedStationId);
		} catch (DataIntegrityViolationException e) {
			return sessionService.findActiveSession(tabletId)
				.orElseThrow(() -> new BusinessException(SessionErrorCode.SESSION_NOT_FOUND));
		}
	}

	private void validateTabletAccess(String tabletId, JwtAuthenticationPrincipal principal) {
		if (principal == null || principal.tabletId() == null || !principal.tabletId().equals(tabletId)) {
			throw new BusinessException(TabletErrorCode.TABLET_ACCESS_DENIED);
		}
	}

	private void throwEmergencyStopException(RobotControlDispatchResult result) {
		if (RobotControlDispatchService.ACTIVE_MISSION_NOT_FOUND_ERROR_CODE.equals(result.errorCode())) {
			throw new BusinessException(RequestErrorCode.ACTIVE_MISSION_NOT_FOUND);
		}
		if (RobotControlDispatchService.ROBOT_ID_NOT_FOUND_ERROR_CODE.equals(result.errorCode())) {
			throw new BusinessException(RequestErrorCode.ROBOT_ID_NOT_FOUND);
		}
		throw new BusinessException(RequestErrorCode.CONTROL_PC_REQUEST_FAILED);
	}
}
