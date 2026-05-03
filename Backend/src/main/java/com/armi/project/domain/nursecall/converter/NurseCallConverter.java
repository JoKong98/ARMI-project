package com.armi.project.domain.nursecall.converter;

import org.springframework.stereotype.Component;

import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.nursecall.dto.response.CreateNurseCallResponse;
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
}
