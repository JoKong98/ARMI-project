package com.armi.project.agent.dto.request;

public record AgentContextToolRequest(
	Long requestId,
	Long sessionId,
	String tabletId,
	Long patientId,
	Integer contextWindowSize,
	Boolean includeConversationHistory,
	Boolean includeActiveMission,
	Boolean includeActiveNurseCall,
	Boolean includeTabletRuntime
) {
}
