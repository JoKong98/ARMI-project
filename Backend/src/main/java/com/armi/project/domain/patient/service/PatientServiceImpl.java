package com.armi.project.domain.patient.service;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.patient.dto.response.PatientHomeContext;
import com.armi.project.domain.patient.dto.response.PatientListItemContext;
import com.armi.project.domain.patient.entity.Patient;
import com.armi.project.domain.patient.entity.PatientStatus;
import com.armi.project.domain.patient.exception.PatientErrorCode;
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
			.orElseThrow(() -> new BusinessException(PatientErrorCode.PATIENT_NOT_FOUND));

		return new PatientHomeContext(
			patient.getPatientId(),
			patient.getName(),
			patient.getVoiceRegistered()
		);
	}

	@Override
	@Transactional(readOnly = true)
	public void validateAdmittedStatus(Long patientId) {
		Patient patient = patientRepository.findById(patientId)
			.orElseThrow(() -> new BusinessException(PatientErrorCode.PATIENT_NOT_FOUND));

		if (patient.getPatientStatus() != PatientStatus.ADMITTED) {
			throw new BusinessException(PatientErrorCode.PATIENT_NOT_ADMITTED);
		}
	}

	@Override
	@Transactional
	public void completeVoiceRegistration(Long patientId) {
		Patient patient = patientRepository.findById(patientId)
			.orElseThrow(() -> new BusinessException(PatientErrorCode.PATIENT_NOT_FOUND));

		if (Boolean.TRUE.equals(patient.getVoiceRegistered())) {
			throw new BusinessException(PatientErrorCode.VOICE_ALREADY_REGISTERED);
		}

		patient.registerVoice();
	}

	@Override
	@Transactional(readOnly = true)
	public void validatePatientExists(Long patientId) {
		if (!patientRepository.existsById(patientId)) {
			throw new BusinessException(PatientErrorCode.PATIENT_NOT_FOUND);
		}
	}

	@Override
	@Transactional(readOnly = true)
	public List<PatientListItemContext> getPatientList(String name) {
		return patientRepository.findPatientList(PatientStatus.ADMITTED, name);
	}
}
