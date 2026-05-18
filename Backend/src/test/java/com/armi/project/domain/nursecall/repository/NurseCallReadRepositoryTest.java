package com.armi.project.domain.nursecall.repository;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.util.ReflectionTestUtils.setField;

import java.time.OffsetDateTime;
import java.util.Optional;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.TestPropertySource;

import com.armi.project.domain.bedstation.entity.BedStation;
import com.armi.project.domain.bedstation.repository.BedStationRepository;
import com.armi.project.domain.chatmessage.entity.ChatMessage;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.dto.projection.NurseCallFcmPayloadProjection;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.patient.entity.Patient;
import com.armi.project.domain.patient.entity.Sex;
import com.armi.project.domain.patient.repository.PatientRepository;

@DataJpaTest
@TestPropertySource(properties = {
	"spring.flyway.enabled=false",
	"spring.jpa.hibernate.ddl-auto=create"
})
class NurseCallReadRepositoryTest {

	@Autowired
	private NurseCallReadRepository nurseCallReadRepository;

	@Autowired
	private NurseCallRepository nurseCallRepository;

	@Autowired
	private MissionRepository missionRepository;

	@Autowired
	private ChatMessageRepository chatMessageRepository;

	@Autowired
	private PatientRepository patientRepository;

	@Autowired
	private BedStationRepository bedStationRepository;

	@Test
	@DisplayName("nurseCallId 기준으로 워치 FCM payload projection을 조회한다")
	void findFcmPayloadByNurseCallIdReturnsProjection() {
		Patient patient = patientRepository.save(Patient.create("김수현", 72, Sex.FEMALE));
		BedStation bedStation = BedStation.create("501", "A");
		bedStation.assignPatient(patient.getPatientId());
		bedStationRepository.save(bedStation);

		Long requestId = 9001L;
		Mission mission = missionRepository.save(Mission.create(
			requestId,
			3001L,
			TaskType.INFO_REQUEST,
			Intent.CALL_NURSE,
			InputType.TEXT
		));
		chatMessageRepository.save(ChatMessage.create(
			requestId,
			3001L,
			patient.getPatientId(),
			"화장실 도움이 필요해요. 바로 와주세요."
		));
		NurseCall nurseCall = NurseCall.create(
			mission.getMissionId(),
			patient.getPatientId(),
			NurseCallPriority.EMERGENCY
		);
		OffsetDateTime createdAt = OffsetDateTime.parse("2026-05-17T14:05:00+09:00");
		setField(nurseCall, "createdAt", createdAt);
		nurseCallRepository.save(nurseCall);

		Optional<NurseCallFcmPayloadProjection> result =
			nurseCallReadRepository.findFcmPayloadByNurseCallId(nurseCall.getNurseCallId());

		assertThat(result).isPresent();
		NurseCallFcmPayloadProjection projection = result.orElseThrow();
		assertThat(projection.nurseCallId()).isEqualTo(nurseCall.getNurseCallId());
		assertThat(projection.missionId()).isEqualTo(mission.getMissionId());
		assertThat(projection.requestId()).isEqualTo(requestId);
		assertThat(projection.patientId()).isEqualTo(patient.getPatientId());
		assertThat(projection.patientName()).isEqualTo("김수현");
		assertThat(projection.roomCode()).isEqualTo("501");
		assertThat(projection.bedNumber()).isEqualTo("A");
		assertThat(projection.priority()).isEqualTo(NurseCallPriority.EMERGENCY);
		assertThat(projection.createdAt()).isEqualTo(createdAt);
		assertThat(projection.requestText()).isEqualTo("화장실 도움이 필요해요. 바로 와주세요.");
	}
}
