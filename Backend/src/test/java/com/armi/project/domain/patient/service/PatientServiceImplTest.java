package com.armi.project.domain.patient.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.bedstation.exception.BedStationErrorCode;
import com.armi.project.domain.patient.entity.Patient;
import com.armi.project.domain.patient.entity.Sex;
import com.armi.project.domain.patient.exception.PatientErrorCode;
import com.armi.project.domain.patient.repository.PatientRepository;

@ExtendWith(MockitoExtension.class)
class PatientServiceImplTest {

	@Mock
	private PatientRepository patientRepository;

	@InjectMocks
	private PatientServiceImpl patientService;

	@Test
	@DisplayName("Voice registration changes an unregistered patient to registered")
	void completeVoiceRegistration_success() {
		Patient patient = Patient.create("patient", 70, Sex.MALE);
		setField(patient, "patientId", 1L);

		when(patientRepository.findById(1L)).thenReturn(Optional.of(patient));

		patientService.completeVoiceRegistration(1L);

		assertThat(patient.getVoiceRegistered()).isTrue();
	}

	@Test
	@DisplayName("Already registered patient raises VOICE_ALREADY_REGISTERED")
	void completeVoiceRegistration_alreadyRegistered() {
		Patient patient = Patient.create("patient", 70, Sex.MALE);
		patient.registerVoice();

		when(patientRepository.findById(1L)).thenReturn(Optional.of(patient));

		assertThatThrownBy(() -> patientService.completeVoiceRegistration(1L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(PatientErrorCode.VOICE_ALREADY_REGISTERED));
	}

	@Test
	@DisplayName("Missing patient raises PATIENT_MAPPING_NOT_FOUND")
	void completeVoiceRegistration_patientNotFound() {
		when(patientRepository.findById(999L)).thenReturn(Optional.empty());

		assertThatThrownBy(() -> patientService.completeVoiceRegistration(999L))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException)ex).getErrorCode())
				.isEqualTo(BedStationErrorCode.PATIENT_MAPPING_NOT_FOUND));
	}
}
