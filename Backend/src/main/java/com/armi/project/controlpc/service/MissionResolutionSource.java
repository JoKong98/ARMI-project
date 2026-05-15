package com.armi.project.controlpc.service;

enum MissionResolutionSource {
	EVENT_MISSION_ID("direct"),
	CONTROL_REQUEST_MAP("map_hit"),
	BLANK_CONTROL_REQUEST_ID("blank_control_request_id"),
	STORE_UNAVAILABLE("store_unavailable"),
	MAP_MISS("map_miss");

	private final String logValue;

	MissionResolutionSource(String logValue) {
		this.logValue = logValue;
	}

	String logValue() {
		return logValue;
	}
}
