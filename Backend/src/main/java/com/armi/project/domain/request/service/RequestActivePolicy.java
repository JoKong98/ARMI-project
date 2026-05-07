package com.armi.project.domain.request.service;

import java.util.Set;

import com.armi.project.domain.request.entity.RequestStatus;

final class RequestActivePolicy {

	private static final Set<RequestStatus> ACTIVE_CONVERSATION_STATUSES = Set.of(
		RequestStatus.RECEIVED,
		RequestStatus.AI_PROCESSING
	);

	private RequestActivePolicy() {
	}

	static Set<RequestStatus> activeConversationStatuses() {
		return ACTIVE_CONVERSATION_STATUSES;
	}
}
