package com.armi.project.agent.dto.response;

import java.util.List;
import java.util.Locale;
import java.util.Map;

import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.TaskType;
import com.fasterxml.jackson.annotation.JsonCreator;

public record AgentPlanResponse(
	boolean success,
	AgentPlanData data,
	AgentPlanError error
) {

	public record AgentPlanData(
		Long requestId,
		String traceId,
		Long sessionId,
		Long patientId,
		AgentState agentState,
		TaskType taskType,
		Intent intent,
		Double intentConfidence,
		Urgency urgency,
		String problemDefinition,
		Boolean replaceActiveRobotMission,
		Boolean requiresConfirmation,
		String confirmationQuestion,
		String responseText,
		List<AgentPlanAction> actionPlan,
		AgentPlanPayload payload,
		AgentPlanLoopMeta loopMeta,
		AgentPlanError error
	) {
	}

	public record AgentPlanAction(
		String actionId,
		ActionType actionType,
		ActionCategory actionCategory,
		ExecutionMode executionMode,
		PayloadRef payloadRef,
		Boolean required,
		Integer timeoutMs,
		RetryPolicy retryPolicy,
		String idempotencyKey,
		Boolean auditLogRequired
	) {
	}

	public record RetryPolicy(
		Boolean retryable,
		Integer maxRetry
	) {
	}

	public record AgentPlanPayload(
		RobotTaskPayload robotTaskPayload,
		RequestRecordPayload requestRecordPayload,
		StaffPayload staffPayload,
		NurseCallPayload nurseCallPayload,
		SystemControlPayload systemControlPayload
	) {
		public Object getByRef(PayloadRef payloadRef) {
			return switch (payloadRef) {
				case robotTaskPayload -> robotTaskPayload;
				case requestRecordPayload -> requestRecordPayload;
				case staffPayload -> staffPayload;
				case nurseCallPayload -> nurseCallPayload;
				case systemControlPayload -> systemControlPayload;
			};
		}
	}

	public record RobotTaskPayload(
		TaskType taskType,
		Intent intent,
		String targetObject,
		String targetLocationHint,
		String handoverTargetLocation,
		Urgency urgency,
		Long patientId,
		Long sessionId,
		Long requestId,
		Map<String, Object> metadata
	) {
	}

	public record RequestRecordPayload(
		TaskType taskType,
		Intent intent,
		String missionType,
		String originalUtterance,
		String normalizedTargetObject,
		Urgency urgency,
		Long patientId,
		Long sessionId,
		Long requestId,
		Map<String, Object> metadata
	) {
	}

	public record StaffPayload(
		TaskType taskType,
		Intent intent,
		String messageType,
		String category,
		String rawText,
		String content,
		String bodyPart,
		Urgency urgency,
		String originalUtterance,
		String targetRole,
		Long patientId,
		Long sessionId,
		Long requestId,
		Map<String, Object> metadata
	) {
	}

	public record NurseCallPayload(
		TaskType taskType,
		Intent intent,
		String callType,
		String reason,
		Urgency urgency,
		String originalUtterance,
		Long patientId,
		Long sessionId,
		Long requestId,
		Map<String, Object> metadata
	) {
	}

	public record SystemControlPayload(
		TaskType taskType,
		Intent intent,
		String controlType,
		String reason,
		Urgency urgency,
		String originalUtterance,
		Long patientId,
		Long sessionId,
		Long requestId,
		Map<String, Object> metadata
	) {
	}

	public record AgentPlanLoopMeta(
		Integer loopCount,
		List<String> usedTools,
		String finalReason,
		Long elapsedMs
	) {
	}

	public record AgentPlanError(
		String code,
		String message
	) {
	}

	public enum AgentState {
		SUCCESS,
		FALLBACK,
		POLICY_BLOCKED,
		ERROR,
		PARTIAL_SUCCESS
	}

	public enum Urgency {
		NORMAL,
		HIGH,
		EMERGENCY;

		@JsonCreator
		public static Urgency fromJson(String value) {
			if (value == null) {
				return null;
			}
			if ("LOW".equalsIgnoreCase(value)) {
				return NORMAL;
			}
			return Urgency.valueOf(value.toUpperCase(Locale.ROOT));
		}
	}

	public enum ActionType {
		SAVE_REQUEST_MISSION,
		INVOKE_CONTROL_PC,
		SAVE_STAFF_MESSAGE,
		TRIGGER_NURSE_CALL
	}

	public enum ActionCategory {
		COMMAND,
		SAVE,
		EVENT
	}

	public enum ExecutionMode {
		SYNC,
		ASYNC
	}

	public enum PayloadRef {
		robotTaskPayload,
		requestRecordPayload,
		staffPayload,
		nurseCallPayload,
		systemControlPayload
	}
}
