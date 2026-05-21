package com.armi.project.domain.nursecall.repository;

import java.util.Optional;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

import com.armi.project.domain.nursecall.dto.projection.NurseCallFcmPayloadProjection;
import com.armi.project.domain.nursecall.entity.NurseCall;

public interface NurseCallReadRepository extends Repository<NurseCall, Long> {

	@Query("""
		SELECT new com.armi.project.domain.nursecall.dto.projection.NurseCallFcmPayloadProjection(
			n.nurseCallId,
			n.missionId,
			m.requestId,
			n.patientId,
			p.name,
			b.roomCode,
			b.bedNumber,
			n.priority,
			n.createdAt,
			c.userText
		)
		FROM NurseCall n
		JOIN Mission m ON m.missionId = n.missionId
		JOIN Patient p ON p.patientId = n.patientId
		LEFT JOIN BedStation b ON b.patientId = n.patientId
		LEFT JOIN ChatMessage c ON c.requestId = m.requestId
		WHERE n.nurseCallId = :nurseCallId
		""")
	Optional<NurseCallFcmPayloadProjection> findFcmPayloadByNurseCallId(
		@Param("nurseCallId") Long nurseCallId
	);
}
