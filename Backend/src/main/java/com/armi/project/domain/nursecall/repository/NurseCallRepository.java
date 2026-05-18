package com.armi.project.domain.nursecall.repository;

import java.util.List;
import java.util.Optional;
import java.util.Set;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.armi.project.domain.nursecall.dto.response.NurseCallListItemContext;
import com.armi.project.domain.nursecall.entity.NurseCall;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;

public interface NurseCallRepository extends JpaRepository<NurseCall, Long> {

	boolean existsByPatientIdAndNurseCallStatusIn(Long patientId, Set<NurseCallStatus> statuses);

	boolean existsByPatientIdAndPriorityAndNurseCallStatusIn(
		Long patientId,
		NurseCallPriority priority,
		Set<NurseCallStatus> statuses
	);

	Optional<NurseCall> findTopByPatientIdAndNurseCallStatusInOrderByCreatedAtDesc(
		Long patientId,
		Set<NurseCallStatus> statuses
	);

	@Query("""
		SELECT new com.armi.project.domain.nursecall.dto.response.NurseCallListItemContext(
			n.nurseCallId,
			n.missionId,
			n.patientId,
			p.name,
			p.age,
			p.sex,
			b.bedStationId,
			b.roomCode,
			b.bedNumber,
			n.priority,
			n.nurseCallStatus,
			c.userText,
			n.createdAt,
			n.resolvedAt
		)
		FROM NurseCall n
		JOIN Patient p ON p.patientId = n.patientId
		LEFT JOIN BedStation b ON b.patientId = n.patientId
		LEFT JOIN Mission m ON m.missionId = n.missionId
		LEFT JOIN ChatMessage c ON c.requestId = m.requestId
		WHERE (:status IS NULL OR n.nurseCallStatus = :status)
			AND (:priority IS NULL OR n.priority = :priority)
			AND (:patientId IS NULL OR n.patientId = :patientId)
		ORDER BY n.createdAt DESC
		""")
	List<NurseCallListItemContext> findNurseCallList(
		@Param("status") NurseCallStatus status,
		@Param("priority") NurseCallPriority priority,
		@Param("patientId") Long patientId
	);

	@Query("""
		SELECT COUNT(n)
		FROM NurseCall n
		WHERE (:status IS NULL OR n.nurseCallStatus = :status)
			AND (:priority IS NULL OR n.priority = :priority)
		""")
	long countByStatusAndPriority(
		@Param("status") NurseCallStatus status,
		@Param("priority") NurseCallPriority priority
	);
}
