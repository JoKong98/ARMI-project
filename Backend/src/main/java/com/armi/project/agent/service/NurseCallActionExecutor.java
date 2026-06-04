package com.armi.project.agent.service;

import java.time.OffsetDateTime;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

import com.armi.project.agent.dto.response.AgentPlanResponse.ActionType;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanAction;
import com.armi.project.agent.dto.response.AgentPlanResponse.AgentPlanData;
import com.armi.project.agent.dto.response.AgentPlanResponse.NurseCallPayload;
import com.armi.project.agent.dto.response.AgentPlanResponse.PayloadRef;
import com.armi.project.agent.dto.response.AgentPlanResponse.Urgency;
import com.armi.project.agent.exception.AgentClientException;
import com.armi.project.agent.exception.AgentClientFailureType;
import com.armi.project.common.runtime.model.UpdateNurseCallRuntimeStateCommand;
import com.armi.project.common.runtime.store.NurseCallRuntimeStateStore;
import com.armi.project.common.websocket.enums.WebSocketEventType;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.service.BedStationService;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.service.MissionService;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.service.NurseCallService;
import com.armi.project.domain.session.entity.Session;
import com.armi.project.domain.session.service.SessionService;
import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.publisher.RealtimePublisher;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@Slf4j
public class NurseCallActionExecutor implements AgentPlanActionExecutor {

	private final NurseCallService nurseCallService;
	private final MissionService missionService;
	private final SessionService sessionService;
	private final BedStationService bedStationService;
	private final RealtimePublisher realtimePublisher;
	private final ObjectProvider<NurseCallRuntimeStateStore> nurseCallRuntimeStateStoreProvider;

	@Override
	public ActionType actionType() {
		return ActionType.TRIGGER_NURSE_CALL;
	}

	@Override
	public PayloadRef payloadRef() {
		return PayloadRef.nurseCallPayload;
	}

	@Override
	public AgentPlanActionExecutionResult execute(
		AgentPlanData data,
		AgentPlanAction action,
		AgentPlanActionExecutionContext context
	) {
		NurseCallPayload payload = validatePayload(data, action, context);
		if (nurseCallService.hasActiveEmergencyNurseCall(payload.patientId())) {
			return AgentPlanActionExecutionResult.failure(
				action.actionId(),
				action.actionType(),
				"ACTIVE_EMERGENCY_NURSE_CALL_CONFLICT",
				"Active emergency nurse call already exists."
			);
		}

		Long missionId = findLinkedMissionId(context);
		NurseCall nurseCall = nurseCallService.createNurseCall(
			missionId,
			payload.patientId(),
			toPriority(payload.urgency())
		);

		Session session = sessionService.getSession(payload.sessionId());
		BedStationHomeContext bedContext = bedStationService.getHomeContextByTabletId(session.getTabletId());

		updateNurseCallRuntimeState(nurseCall, bedContext.bedStationId());

		realtimePublisher.publishNurseCallEvent(new NurseCallEvent(
			WebSocketEventType.NURSE_CALL_CREATED.name(),
			session.getTabletId(),
			nurseCall.getNurseCallId(),
			missionId,
			payload.requestId(),
			session.getSessionId(),
			payload.patientId(),
			bedContext.bedStationId(),
			bedContext.roomCode(),
			nurseCall.getNurseCallStatus(),
			nurseCall.getPriority(),
			nurseCall.getCreatedAt(),
			nurseCall.getResolvedAt(),
			null,
			nurseCall.isCancelable(),
			"간호사 호출이 생성되었습니다."
		));

		Mission mission = missionService.getMission(missionId);
		missionService.changeStatus(mission, MissionStatus.COMPLETED);

		return AgentPlanActionExecutionResult.success(
			action.actionId(),
			action.actionType(),
			String.valueOf(nurseCall.getNurseCallId()),
			"TRIGGER_NURSE_CALL action executed."
		);
	}

	private void updateNurseCallRuntimeState(NurseCall nurseCall, Long bedStationId) {
		NurseCallRuntimeStateStore store = nurseCallRuntimeStateStoreProvider.getIfAvailable();
		if (store == null) {
			return;
		}
		safeRuntimeUpdate("nurse call action runtime update", () -> store.update(new UpdateNurseCallRuntimeStateCommand(
			nurseCall.getNurseCallId(),
			nurseCall.getMissionId(),
			nurseCall.getPatientId(),
			bedStationId,
			nurseCall.getPriority(),
			nurseCall.getNurseCallStatus(),
			nurseCall.getResolvedBy(),
			nurseCall.getCreatedAt(),
			nurseCall.getResolvedAt(),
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

	private NurseCallPayload validatePayload(
		AgentPlanData data,
		AgentPlanAction action,
		AgentPlanActionExecutionContext context
	) {
		if (action.payloadRef() != payloadRef() || data.payload().nurseCallPayload() == null) {
			throw invalidResponse("TRIGGER_NURSE_CALL action payload is invalid.");
		}
		NurseCallPayload payload = data.payload().nurseCallPayload();
		validateRequired(payload.requestId(), "nurseCallPayload.requestId");
		validateRequired(payload.sessionId(), "nurseCallPayload.sessionId");
		validateRequired(payload.patientId(), "nurseCallPayload.patientId");
		validateRequired(payload.taskType(), "nurseCallPayload.taskType");
		validateRequired(payload.intent(), "nurseCallPayload.intent");
		validateRequired(payload.urgency(), "nurseCallPayload.urgency");
		validateContext(context, payload);
		return payload;
	}

	private void validateContext(AgentPlanActionExecutionContext context, NurseCallPayload payload) {
		if (context == null || context.request() == null) {
			throw invalidResponse("TRIGGER_NURSE_CALL action context is missing.");
		}
		if (!payload.requestId().equals(context.request().getRequestId())
			|| !payload.sessionId().equals(context.request().getSessionId())
			|| !payload.patientId().equals(context.request().getPatientId())) {
			throw invalidResponse("TRIGGER_NURSE_CALL action context does not match payload.");
		}
	}

	private NurseCallPriority toPriority(Urgency urgency) {
		return switch (urgency) {
			case EMERGENCY -> NurseCallPriority.EMERGENCY;
			case HIGH -> NurseCallPriority.HIGH;
			case NORMAL -> NurseCallPriority.NORMAL;
		};
	}

	private Long findLinkedMissionId(AgentPlanActionExecutionContext context) {
		// TODO: Link dependent actions by actionId when Agent payload provides an explicit source action reference.
		String missionId = context.findLatestSuccessfulResult(ActionType.SAVE_REQUEST_MISSION)
			.map(AgentPlanActionExecutionResult::resultRefId)
			.orElseThrow(() -> invalidResponse("TRIGGER_NURSE_CALL action mission result does not exist."));
		try {
			return Long.valueOf(missionId);
		} catch (NumberFormatException ex) {
			throw invalidResponse("TRIGGER_NURSE_CALL action mission result is invalid.");
		}
	}

	private void validateRequired(Object value, String fieldName) {
		if (value == null || value instanceof String stringValue && stringValue.isBlank()) {
			throw invalidResponse("Agent Plan response is missing " + fieldName + ".");
		}
	}

	private AgentClientException invalidResponse(String message) {
		return new AgentClientException(AgentClientFailureType.INVALID_RESPONSE, message);
	}
}
