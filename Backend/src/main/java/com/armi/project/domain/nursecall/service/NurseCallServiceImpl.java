package com.armi.project.domain.nursecall.service;

import java.util.Set;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class NurseCallServiceImpl implements NurseCallService {

	private static final Set<NurseCallStatus> ACTIVE_STATUSES = Set.of(
		NurseCallStatus.PENDING,
		NurseCallStatus.IN_PROGRESS
	);

	private final NurseCallRepository nurseCallRepository;

	@Override
	@Transactional(readOnly = true)
	public boolean hasActiveNurseCall(Long patientId) {
		return nurseCallRepository.existsByPatientIdAndNurseCallStatusIn(patientId, ACTIVE_STATUSES);
	}
}
