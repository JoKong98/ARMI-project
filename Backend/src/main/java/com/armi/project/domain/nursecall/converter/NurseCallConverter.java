package com.armi.project.domain.nursecall.converter;

import java.util.List;

import org.springframework.stereotype.Component;

import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.nursecall.dto.response.NurseCallListItemContext;
import com.armi.project.domain.nursecall.dto.response.NurseCallListResponse;
import com.armi.project.domain.nursecall.dto.response.NurseCallListResponse.NurseCallItemResponse;
import com.armi.project.domain.nursecall.dto.response.NurseCallListResponse.NurseCallSummaryResponse;
import com.armi.project.domain.nursecall.dto.response.CreateNurseCallResponse;
import com.armi.project.domain.nursecall.dto.response.NurseCallStatusUpdateResponse;
import com.armi.project.domain.nursecall.entity.NurseCall;

@Component
public class NurseCallConverter {

	public CreateNurseCallResponse toCreateResponse(NurseCall nurseCall, Mission mission) {
		return new CreateNurseCallResponse(
			nurseCall.getNurseCallId(),
			nurseCall.getMissionId(),
			mission.getRequestId(),
			mission.getSessionId(),
			nurseCall.getNurseCallStatus().name(),
			nurseCall.getPriority().name(),
			nurseCall.getCreatedAt(),
			nurseCall.isCancelable()
		);
	}

	public NurseCallListResponse toListResponse(
		List<NurseCallListItemContext> contexts,
		long all,
		long pending,
		long inProgress,
		long resolved
	) {
		List<NurseCallItemResponse> items = contexts.stream()
			.map(this::toItemResponse)
			.toList();

		return new NurseCallListResponse(
			new NurseCallSummaryResponse(all, pending, inProgress, resolved),
			items
		);
	}

	private NurseCallItemResponse toItemResponse(NurseCallListItemContext context) {
		String fallbackText = "간호사 호출 요청";
		String text = context.requestText() != null && !context.requestText().isBlank() 
			? context.requestText() 
			: fallbackText;

		return new NurseCallItemResponse(
			context.nurseCallId(),
			context.missionId(),
			context.patientId(),
			context.patientName(),
			context.patientAge(),
			context.patientSex() != null ? context.patientSex().name() : null,
			context.bedStationId(),
			context.roomCode(),
			context.bedNumber(),
			context.priority().name(),
			context.nurseCallStatus().name(),
			text,
			context.createdAt(),
			context.resolvedAt()
		);
	}

	public NurseCallStatusUpdateResponse toStatusUpdateResponse(NurseCall nurseCall) {
		return new NurseCallStatusUpdateResponse(
			nurseCall.getNurseCallId(),
			nurseCall.getNurseCallStatus().name(),
			nurseCall.getResolvedBy(),
			nurseCall.getResolvedAt()
		);
	}
}
