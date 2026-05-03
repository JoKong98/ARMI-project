package com.armi.project.domain.nursecall.dto.response;

import java.time.OffsetDateTime;

public record NurseCallStatusUpdateResponse(
	Long nurseCallId,
	String nurseCallStatus,
	Long resolvedBy,
	OffsetDateTime resolvedAt
) {
}
