package com.armi.project.controlpc.dto;

public record ControlHealthResult(
	boolean ready,
	String message
) {
}
