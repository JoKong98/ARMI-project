package com.armi.project.domain.nursecall.dto.response;

import java.time.OffsetDateTime;
import java.util.List;

public record NurseCallListResponse(
	NurseCallSummaryResponse summary,
	List<NurseCallItemResponse> items
) {

	public record NurseCallSummaryResponse(
		long all,
		long pending,
		long inProgress,
		long resolved
	) {
	}

	public record NurseCallItemResponse(
		Long nurseCallId,
		Long missionId,
		Long patientId,
		String patientName,
		Integer patientAge,
		String patientSex,
		Long bedStationId,
		String roomCode,
		String bedNumber,
		String priority,
		String nurseCallStatus,
		OffsetDateTime createdAt,
		OffsetDateTime resolvedAt
	) {
	}
}
