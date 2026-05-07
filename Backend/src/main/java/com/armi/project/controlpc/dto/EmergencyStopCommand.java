package com.armi.project.controlpc.dto;

public record EmergencyStopCommand(
	String missionId,
	String reason
) {
}
