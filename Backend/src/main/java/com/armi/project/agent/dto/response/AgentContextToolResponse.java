package com.armi.project.agent.dto.response;

import java.time.OffsetDateTime;
import java.util.List;

public record AgentContextToolResponse(
	boolean success,
	AgentContextToolData data,
	AgentContextToolError error
) {

	public static AgentContextToolResponse success(AgentContextToolData data) {
		return new AgentContextToolResponse(true, data, null);
	}

	public record AgentContextToolData(
		Long requestId,
		Long sessionId,
		String tabletId,
		Long patientId,
		List<ConversationMessage> conversationHistory,
		ActiveMissionContext activeMission,
		ActiveNurseCallContext activeNurseCall,
		TabletRuntimeContext tabletRuntime
	) {
	}

	public record ConversationMessage(
		String speaker,
		String text,
		OffsetDateTime createdAt
	) {
	}

	public record ActiveMissionContext(
		boolean hasActiveMission,
		Long missionId,
		String taskType,
		String intent,
		String missionStatus,
		String requestedTarget
	) {

		public static ActiveMissionContext empty() {
			return new ActiveMissionContext(false, null, null, null, null, null);
		}
	}

	public record ActiveNurseCallContext(
		boolean hasActiveNurseCall,
		Long nurseCallId,
		String nurseCallStatus,
		String priority
	) {

		public static ActiveNurseCallContext empty() {
			return new ActiveNurseCallContext(false, null, null, null);
		}
	}

	public record TabletRuntimeContext(
		boolean hasActiveSession,
		boolean hasActiveMission,
		boolean hasActiveNurseCall,
		String robotId,
		Long bedStationId,
		OffsetDateTime updatedAt
	) {

		public static TabletRuntimeContext empty() {
			return new TabletRuntimeContext(false, false, false, null, null, null);
		}
	}

	public record AgentContextToolError(
		String code,
		String message
	) {
	}
}
