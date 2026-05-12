package com.armi.project.controlpc.dto;

public record ControlSubmitResult(
	boolean accepted,
	String controlRequestId,
	String taskStatus,
	String message,
	String errorCode
) {
}
