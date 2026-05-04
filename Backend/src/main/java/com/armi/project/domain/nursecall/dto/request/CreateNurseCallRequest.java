package com.armi.project.domain.nursecall.dto.request;

public record CreateNurseCallRequest(
	Long missionId,
	String priority,
	String requestText
) {
}
