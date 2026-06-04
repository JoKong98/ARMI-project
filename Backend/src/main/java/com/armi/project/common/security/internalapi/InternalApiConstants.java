package com.armi.project.common.security.internalapi;

public final class InternalApiConstants {

	public static final String HEADER_NAME = "X-Internal-Token";
	public static final String ROLE_NAME = "INTERNAL_API";
	public static final String AGENT_TOOL_PATH_PATTERN = "/internal/api/v1/agent-tools/**";
	public static final String AGENT_MEMORY_PATH_PATTERN = "/internal/api/v1/agent/memories/**";
	public static final String SESSION_MEMORY_SYNC_PATH_PATTERN = "/internal/api/v1/sessions/**";

	private InternalApiConstants() {
	}
}
