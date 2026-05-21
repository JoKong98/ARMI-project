package com.armi.project.domain.nursecall.service;

import java.util.Set;

import com.armi.project.domain.nursecall.entity.NurseCallStatus;

final class NurseCallActivePolicy {

	private static final Set<NurseCallStatus> ACTIVE_NURSE_CALL_STATUSES = Set.of(
		NurseCallStatus.PENDING,
		NurseCallStatus.IN_PROGRESS
	);

	private NurseCallActivePolicy() {
	}

	static Set<NurseCallStatus> activeNurseCallStatuses() {
		return ACTIVE_NURSE_CALL_STATUSES;
	}
}
