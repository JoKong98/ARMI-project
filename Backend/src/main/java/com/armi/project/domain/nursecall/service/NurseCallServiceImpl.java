package com.armi.project.domain.nursecall.service;

import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.nursecall.dto.response.NurseCallListItemContext;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.armi.project.domain.nursecall.exception.NurseCallErrorCode;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class NurseCallServiceImpl implements NurseCallService {

	private final NurseCallRepository nurseCallRepository;

	@Override
	@Transactional
	public NurseCall createNurseCall(Long missionId, Long patientId, NurseCallPriority priority) {
		return nurseCallRepository.save(NurseCall.create(missionId, patientId, priority));
	}

	@Override
	@Transactional(readOnly = true)
	public NurseCall getNurseCall(Long nurseCallId) {
		return nurseCallRepository.findById(nurseCallId)
			.orElseThrow(() -> new BusinessException(NurseCallErrorCode.NOT_FOUND));
	}

	@Override
	@Transactional
	public NurseCall updateNurseCallStatus(Long nurseCallId, NurseCallStatus status, Long staffId) {
		NurseCall nurseCall = getNurseCall(nurseCallId);
		nurseCall.changeStatus(status, staffId);
		return nurseCall;
	}

	@Override
	@Transactional(readOnly = true)
	public List<NurseCallListItemContext> getNurseCallList(
		NurseCallStatus status,
		NurseCallPriority priority,
		Long patientId
	) {
		return nurseCallRepository.findNurseCallList(status, priority, patientId);
	}

	@Override
	@Transactional(readOnly = true)
	public long countNurseCalls(NurseCallStatus status, NurseCallPriority priority) {
		return nurseCallRepository.countByStatusAndPriority(status, priority);
	}

	@Override
	@Transactional(readOnly = true)
	public boolean hasActiveEmergencyNurseCall(Long patientId) {
		return nurseCallRepository.existsByPatientIdAndPriorityAndNurseCallStatusIn(
			patientId,
			NurseCallPriority.EMERGENCY,
			NurseCallActivePolicy.activeNurseCallStatuses()
		);
	}

	@Override
	@Deprecated
	@Transactional(readOnly = true)
	public boolean hasActiveNurseCall(Long patientId) {
		return nurseCallRepository.existsByPatientIdAndNurseCallStatusIn(
			patientId,
			NurseCallActivePolicy.activeNurseCallStatuses()
		);
	}

	@Override
	@Transactional(readOnly = true)
	public Optional<NurseCall> findLatestActiveNurseCall(Long patientId) {
		return nurseCallRepository.findTopByPatientIdAndNurseCallStatusInOrderByCreatedAtDesc(
			patientId,
			NurseCallActivePolicy.activeNurseCallStatuses()
		);
	}
}
