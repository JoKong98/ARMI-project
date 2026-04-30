package com.armi.project.domain.robot.dto.response;

public record RobotHomeContext(
	String robotId,
	String robotStatus,
	boolean robotAvailable
) {
}
