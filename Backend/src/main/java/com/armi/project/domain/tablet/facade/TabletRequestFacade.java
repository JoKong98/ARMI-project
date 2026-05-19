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
import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.armi.project.common.security.jwt.JwtAuthenticationPrincipal;
import com.armi.project.controlpc.dto.EmergencyStopDispatchCommand;
import com.armi.project.controlpc.dto.RobotControlDispatchResult;
import com.armi.project.controlpc.dto.RobotTaskDispatchCommand;
import com.armi.project.controlpc.policy.RobotAvailabilityPolicy;
import com.armi.project.controlpc.service.RobotControlDispatchService;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.service.ChatMessageService;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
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
import com.armi.project.domain.tablet.dto.request.QuickPutBackRequest;
import com.armi.project.domain.tablet.dto.request.ReturnHomeRequest;
import com.armi.project.domain.tablet.dto.response.EmergencyStopResponse;
import com.armi.project.domain.tablet.dto.response.PatientRequestCreateResponse;
import com.armi.project.domain.tablet.dto.response.QuickPutBackResponse;
import com.armi.project.domain.tablet.dto.response.ReturnHomeResponse;
import com.armi.project.domain.tablet.exception.TabletErrorCode;
import com.armi.project.domain.tablet.quickaction.QuickPutBackItemSpec;
import com.armi.project.domain.tablet.quickaction.QuickPutBackPolicy;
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
	private final ObjectProvider<RobotRuntimeStateStore> robotRuntimeStateStoreProvider;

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

	public ReturnHomeResponse returnHome(
		String tabletId,
		ReturnHomeRequest request,
		JwtAuthenticationPrincipal principal
	) {
		validateTabletAccess(tabletId, principal);
		log.info(
			"RETURN_HOME_BUTTON_REQUEST_RECEIVED. tabletId={}, requesterType={}, reason={}",
			tabletId,
			principal.tokenType(),
			request == null ? null : request.reason()
		);
		tabletService.getActiveTablet(tabletId);
		BedStationHomeContext context = bedStationService.getHomeContextByTabletId(tabletId);
		patientService.validateAdmittedStatus(context.patientId());
		if (isBlank(context.robotId())) {
			throw new BusinessException(RequestErrorCode.ROBOT_ID_NOT_FOUND);
		}
		validateReturnHomeRuntime(context.robotId());

		Session session = resolveSession(context.patientId(), tabletId, context.bedStationId());
		Request newRequest = requestService.createRequest(session.getSessionId(), context.patientId());
		Mission mission = missionService.createMission(
			newRequest.getRequestId(),
			session.getSessionId(),
			TaskType.ROBOT_ACTION,
			Intent.RETURN_HOME,
			InputType.QUICK_BUTTON
		);
		Mission readyMission = missionService.markReady(mission.getMissionId());
		log.info(
			"RETURN_HOME_MISSION_CREATED. tabletId={}, requestId={}, missionId={}, robotId={}, inputType={}",
			tabletId,
			newRequest.getRequestId(),
			readyMission.getMissionId(),
			context.robotId(),
			InputType.QUICK_BUTTON
		);
		updateReturnHomeMissionRuntimeState(tabletId, session, newRequest, readyMission, context.robotId());
		updateTabletRuntimeState(tabletId, session, readyMission.getMissionId(), null, true, true, false, context.robotId());

		RobotControlDispatchResult result = robotControlDispatchService.dispatchRobotTask(new RobotTaskDispatchCommand(
			readyMission.getMissionId(),
			context.robotId(),
			newRequest.getRequestId(),
			session.getSessionId(),
			context.patientId(),
			tabletId,
			context.bedStationId(),
			Intent.RETURN_HOME,
			null,
			null,
			RobotControlDispatchService.RETURN_HOME_TIMEOUT_SEC * 1000,
			RobotControlDispatchService.RETURN_HOME_MAX_RETRIES
		));
		if (!result.success()) {
			requestService.failRequest(newRequest);
			log.warn(
				"RETURN_HOME_SUBMIT_TASK_REJECTED. tabletId={}, requestId={}, missionId={}, robotId={}, errorCode={}, message={}",
				tabletId,
				newRequest.getRequestId(),
				readyMission.getMissionId(),
				context.robotId(),
				result.errorCode(),
				result.message()
			);
			throwReturnHomeException(result);
		}
		requestService.changeStatus(newRequest, RequestStatus.COMPLETED);
		publishRealtimeSafely(() -> realtimePublisher.publishTabletMissionCreated(
			tabletId,
			readyMission.getMissionId(),
			newRequest.getRequestId(),
			session.getSessionId(),
			TaskType.ROBOT_ACTION.name(),
			Intent.RETURN_HOME.name(),
			MissionStatus.IN_PROGRESS
		));
		log.info(
			"RETURN_HOME_SUBMIT_TASK_SENT. tabletId={}, requestId={}, missionId={}, robotId={}, controlRequestId={}, taskType={}, timeoutSec={}, maxRetries={}, planOnly={}, planMode={}",
			tabletId,
			newRequest.getRequestId(),
			readyMission.getMissionId(),
			context.robotId(),
			result.controlRequestId(),
			Intent.RETURN_HOME,
			RobotControlDispatchService.RETURN_HOME_TIMEOUT_SEC,
			RobotControlDispatchService.RETURN_HOME_MAX_RETRIES,
			false,
			RobotControlDispatchService.RETURN_HOME_PLAN_MODE
		);
		return new ReturnHomeResponse(
			readyMission.getMissionId(),
			newRequest.getRequestId(),
			context.robotId(),
			MissionStatus.IN_PROGRESS.name(),
			result.taskStatus(),
			result.controlRequestId(),
			OffsetDateTime.now()
		);
	}

	public QuickPutBackResponse putBackQuickItem(
		String tabletId,
		QuickPutBackRequest request,
		JwtAuthenticationPrincipal principal
	) {
		validateTabletAccess(tabletId, principal);
		QuickPutBackItemSpec itemSpec = QuickPutBackItemSpec.from(request.itemCode());
		String reason = sanitizeReason(request.reason());
		log.info(
			"QUICK_PUT_BACK_REQUEST_RECEIVED. tabletId={}, requesterType={}, itemCode={}, targetItem={}, reason={}",
			tabletId,
			principal.tokenType(),
			itemSpec.itemCode(),
			itemSpec.targetItem(),
			reason
		);

		tabletService.getActiveTablet(tabletId);
		BedStationHomeContext context = bedStationService.getHomeContextByTabletId(tabletId);
		patientService.validateAdmittedStatus(context.patientId());
		if (isBlank(context.robotId())) {
			throw new BusinessException(RequestErrorCode.ROBOT_ID_NOT_FOUND);
		}
		validateQuickPutBackRuntime(context.robotId());

		Session session = resolveSession(context.patientId(), tabletId, context.bedStationId());
		Request newRequest = requestService.createRequest(session.getSessionId(), context.patientId());
		ChatMessage chatMessage = chatMessageService.createUserMessage(
			newRequest.getRequestId(),
			session.getSessionId(),
			context.patientId(),
			QuickPutBackPolicy.userText(itemSpec)
		);
		publishRealtimeSafely(() -> realtimePublisher.publishTabletRequestReceived(
			tabletId,
			newRequest.getRequestId(),
			session.getSessionId(),
			newRequest.getRequestStatus().name()
		));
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
		Mission mission = missionService.createMission(
			newRequest.getRequestId(),
			session.getSessionId(),
			TaskType.ROBOT_ACTION,
			Intent.RETURN_OBJECT_TO_ORIGIN,
			InputType.QUICK_BUTTON
		);
		Mission readyMission = missionService.markReady(mission.getMissionId());
		log.info(
			"QUICK_PUT_BACK_MISSION_CREATED. tabletId={}, requestId={}, chatMessageId={}, missionId={}, robotId={}, itemCode={}, targetItem={}",
			tabletId,
			newRequest.getRequestId(),
			chatMessage.getChatMessageId(),
			readyMission.getMissionId(),
			context.robotId(),
			itemSpec.itemCode(),
			itemSpec.targetItem()
		);
		updateQuickPutBackMissionRuntimeState(tabletId, session, newRequest, readyMission, context.robotId(), itemSpec);
		updateTabletRuntimeState(tabletId, session, readyMission.getMissionId(), null, true, true, false,
			context.robotId());

		RobotControlDispatchResult result = robotControlDispatchService.dispatchRobotTask(new RobotTaskDispatchCommand(
			readyMission.getMissionId(),
			context.robotId(),
			newRequest.getRequestId(),
			session.getSessionId(),
			context.patientId(),
			tabletId,
			context.bedStationId(),
			Intent.RETURN_OBJECT_TO_ORIGIN,
			itemSpec.targetItem(),
			null,
			QuickPutBackPolicy.TIMEOUT_MS,
			QuickPutBackPolicy.MAX_RETRIES
		));
		if (!result.success()) {
			requestService.failRequest(newRequest);
			log.warn(
				"QUICK_PUT_BACK_SUBMIT_TASK_REJECTED. tabletId={}, requestId={}, missionId={}, robotId={}, itemCode={}, targetItem={}, errorCode={}, message={}",
				tabletId,
				newRequest.getRequestId(),
				readyMission.getMissionId(),
				context.robotId(),
				itemSpec.itemCode(),
				itemSpec.targetItem(),
				result.errorCode(),
				result.message()
			);
			throwQuickPutBackException(result);
		}
		requestService.changeStatus(newRequest, RequestStatus.COMPLETED);
		publishRealtimeSafely(() -> realtimePublisher.publishTabletAiResponse(
			tabletId,
			newRequest.getRequestId(),
			session.getSessionId(),
			QuickPutBackPolicy.aiResponseText(itemSpec)
		));
		publishRealtimeSafely(() -> realtimePublisher.publishTabletMissionCreated(
			tabletId,
			readyMission.getMissionId(),
			newRequest.getRequestId(),
			session.getSessionId(),
			TaskType.ROBOT_ACTION.name(),
			Intent.RETURN_OBJECT_TO_ORIGIN.name(),
			MissionStatus.IN_PROGRESS
		));
		log.info(
			"QUICK_PUT_BACK_SUBMIT_TASK_SENT. tabletId={}, requestId={}, missionId={}, robotId={}, controlRequestId={}, itemCode={}, targetItem={}, taskType={}, timeoutSec={}, maxRetries={}, planOnly={}",
			tabletId,
			newRequest.getRequestId(),
			readyMission.getMissionId(),
			context.robotId(),
			result.controlRequestId(),
			itemSpec.itemCode(),
			itemSpec.targetItem(),
			Intent.RETURN_OBJECT_TO_ORIGIN,
			QuickPutBackPolicy.TIMEOUT_SEC,
			QuickPutBackPolicy.MAX_RETRIES,
			false
		);
		return new QuickPutBackResponse(
			readyMission.getMissionId(),
			newRequest.getRequestId(),
			chatMessage.getChatMessageId(),
			context.robotId(),
			itemSpec.itemCode(),
			itemSpec.targetItem(),
			MissionStatus.IN_PROGRESS.name(),
			result.taskStatus(),
			result.controlRequestId(),
			OffsetDateTime.now()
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
		updateTabletRuntimeState(
			tabletId,
			session,
			missionId,
			nurseCallId,
			hasActiveSession,
			hasActiveMission,
			hasActiveNurseCall,
			null
		);
	}

	private void updateTabletRuntimeState(
		String tabletId,
		Session session,
		Long missionId,
		Long nurseCallId,
		boolean hasActiveSession,
		boolean hasActiveMission,
		boolean hasActiveNurseCall,
		String robotId
	) {
		TabletRuntimeStateStore store = tabletRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("tablet request tablet runtime update", () -> store.update(new UpdateTabletRuntimeStateCommand(
			tabletId,
			session.getPatientId(),
			session.getBedStationId(),
			robotId,
			session.getSessionId(),
			missionId,
			nurseCallId,
			hasActiveSession,
			hasActiveMission,
			hasActiveNurseCall,
			OffsetDateTime.now()
		)));
	}

	private void updateReturnHomeMissionRuntimeState(
		String tabletId,
		Session session,
		Request request,
		Mission mission,
		String robotId
	) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("return home mission runtime update", () -> store.update(new UpdateMissionRuntimeStateCommand(
			mission.getMissionId(),
			request.getRequestId(),
			session.getSessionId(),
			session.getPatientId(),
			tabletId,
			session.getBedStationId(),
			robotId,
			Intent.RETURN_HOME,
			mission.getMissionStatus(),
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

	private void updateQuickPutBackMissionRuntimeState(
		String tabletId,
		Session session,
		Request request,
		Mission mission,
		String robotId,
		QuickPutBackItemSpec itemSpec
	) {
		MissionRuntimeStateStore store = missionRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("quick put-back mission runtime update", () -> store.update(new UpdateMissionRuntimeStateCommand(
			mission.getMissionId(),
			request.getRequestId(),
			session.getSessionId(),
			session.getPatientId(),
			tabletId,
			session.getBedStationId(),
			robotId,
			Intent.RETURN_OBJECT_TO_ORIGIN,
			mission.getMissionStatus(),
			itemSpec.targetItem(),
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

	private void validateReturnHomeRuntime(String robotId) {
		RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			throw new BusinessException(RequestErrorCode.CONTROL_PC_REQUEST_FAILED);
		}
		RobotRuntimeState state = store.findByRobotId(robotId).orElse(null);
		if (state == null || state.robotStatus() == null) {
			throw new BusinessException(RequestErrorCode.CONTROL_PC_REQUEST_FAILED);
		}
		RobotRuntimeStatus robotStatus = state.robotStatus();
		if (RobotAvailabilityPolicy.isReturnHomeAlreadyInProgress(robotStatus)
			|| RobotAvailabilityPolicy.isRobotBusyForReturnHome(robotStatus)) {
			throw new BusinessException(RequestErrorCode.MISSION_ALREADY_IN_PROGRESS);
		}
		if (!RobotAvailabilityPolicy.canExecuteReturnHome(robotStatus)) {
			throw new BusinessException(RequestErrorCode.CONTROL_PC_REQUEST_FAILED);
		}
	}

	private void validateQuickPutBackRuntime(String robotId) {
		RobotRuntimeStateStore store = robotRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			throw new BusinessException(RequestErrorCode.CONTROL_PC_REQUEST_FAILED);
		}
		RobotRuntimeState state = store.findByRobotId(robotId).orElse(null);
		if (state == null || state.robotStatus() == null) {
			throw new BusinessException(RequestErrorCode.CONTROL_PC_REQUEST_FAILED);
		}
		if (!RobotAvailabilityPolicy.isRobotAvailableForDelivery(state.robotStatus())) {
			throw new BusinessException(RequestErrorCode.ACTIVE_DELIVERY_MISSION_CONFLICT);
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

	private void throwReturnHomeException(RobotControlDispatchResult result) {
		if (RobotControlDispatchService.ROBOT_ID_NOT_FOUND_ERROR_CODE.equals(result.errorCode())) {
			throw new BusinessException(RequestErrorCode.ROBOT_ID_NOT_FOUND);
		}
		if (RobotControlDispatchService.ROBOT_BUSY_ERROR_CODE.equals(result.errorCode())
			|| RobotControlDispatchService.RETURN_HOME_ALREADY_IN_PROGRESS_ERROR_CODE.equals(result.errorCode())) {
			throw new BusinessException(RequestErrorCode.MISSION_ALREADY_IN_PROGRESS);
		}
		throw new BusinessException(RequestErrorCode.CONTROL_PC_REQUEST_FAILED);
	}

	private void throwQuickPutBackException(RobotControlDispatchResult result) {
		if (RobotControlDispatchService.ROBOT_ID_NOT_FOUND_ERROR_CODE.equals(result.errorCode())) {
			throw new BusinessException(RequestErrorCode.ROBOT_ID_NOT_FOUND);
		}
		if (RobotControlDispatchService.ROBOT_NOT_READY_ERROR_CODE.equals(result.errorCode())
			|| RobotControlDispatchService.ROBOT_BUSY_ERROR_CODE.equals(result.errorCode())) {
			throw new BusinessException(RequestErrorCode.ACTIVE_DELIVERY_MISSION_CONFLICT);
		}
		throw new BusinessException(RequestErrorCode.CONTROL_PC_REQUEST_FAILED);
	}

	private String sanitizeReason(String reason) {
		if (reason == null) {
			return null;
		}
		String trimmed = reason.trim();
		if (trimmed.length() <= 80) {
			return trimmed;
		}
		return trimmed.substring(0, 80);
	}

	private boolean isBlank(String value) {
		return value == null || value.isBlank();
	}
}
