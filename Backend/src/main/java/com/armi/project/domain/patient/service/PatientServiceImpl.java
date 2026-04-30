package com.armi.project.domain.patient.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.bedstation.exception.BedStationErrorCode;
import com.armi.project.domain.patient.dto.response.PatientHomeContext;
import com.armi.project.domain.patient.entity.Patient;
import com.armi.project.domain.patient.repository.PatientRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class PatientServiceImpl implements PatientService {

	private final PatientRepository patientRepository;

	@Override
	@Transactional(readOnly = true)
	public PatientHomeContext getHomeContext(Long patientId) {
		Patient patient = patientRepository.findById(patientId)
			.orElseThrow(() -> new BusinessException(BedStationErrorCode.PATIENT_MAPPING_NOT_FOUND));

		return new PatientHomeContext(
			patient.getPatientId(),
			patient.getName(),
			patient.getVoiceRegistered()
		);
	}
}
