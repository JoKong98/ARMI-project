package com.armi.project.domain.patient.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.armi.project.domain.patient.dto.response.PatientListItemContext;
import com.armi.project.domain.patient.entity.Patient;
import com.armi.project.domain.patient.entity.PatientStatus;

public interface PatientRepository extends JpaRepository<Patient, Long> {

	@Query("""
		SELECT new com.armi.project.domain.patient.dto.response.PatientListItemContext(
			p.patientId,
			p.name,
			p.age,
			p.sex,
			p.patientStatus,
			b.bedStationId,
			b.roomCode,
			b.bedNumber
		)
		FROM Patient p
		LEFT JOIN BedStation b ON b.patientId = p.patientId
		WHERE p.patientStatus = :status
			AND (CAST(:name AS string) IS NULL OR LOWER(p.name) LIKE LOWER(CONCAT('%', CAST(:name AS string), '%')))
		ORDER BY b.roomCode ASC, b.bedNumber ASC, p.patientId ASC
		""")
	List<PatientListItemContext> findPatientList(
		@Param("status") PatientStatus status,
		@Param("name") String name
	);
}