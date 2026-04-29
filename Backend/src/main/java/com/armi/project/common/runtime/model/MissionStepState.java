package com.armi.project.common.runtime.model;

public record MissionStepState(
	String name,
	String status,
	Integer order,
	String message
) {
}
