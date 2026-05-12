package com.armi.project.domain.nursecall.dto.response;

import java.time.OffsetDateTime;

public record CreateNurseCallResponse(
	Long nurseCallId,
	Long missionId,
	Long requestId,
	Long sessionId,
	String nurseCallStatus,
	String priority,
	OffsetDateTime createdAt,
	boolean cancelEnabled
) {
}
