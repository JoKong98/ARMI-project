package com.armi.project.domain.patientinquiry.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListItemContext;
import com.armi.project.domain.patientinquiry.entity.InquiryCategory;
import com.armi.project.domain.patientinquiry.entity.InquiryStatus;
import com.armi.project.domain.patientinquiry.entity.PatientInquiry;

public interface PatientInquiryRepository extends JpaRepository<PatientInquiry, Long> {

	@Query("""
		SELECT new com.armi.project.domain.patientinquiry.dto.response.PatientInquiryListItemContext(
			i.patientInquiryId,
			i.missionId,
			i.patientId,
			p.name,
			p.age,
			p.sex,
			b.bedStationId,
			b.roomCode,
			b.bedNumber,
			i.content,
			i.memoText,
			i.category,
			i.inquiryStatus,
			i.createdAt,
			i.resolvedBy,
			i.resolvedAt
		)
		FROM PatientInquiry i
		JOIN Patient p ON p.patientId = i.patientId
		LEFT JOIN BedStation b ON b.patientId = i.patientId
		WHERE (:status IS NULL OR i.inquiryStatus = :status)
			AND (:category IS NULL OR i.category = :category)
			AND (:patientId IS NULL OR i.patientId = :patientId)
		ORDER BY i.createdAt DESC
		""")
	List<PatientInquiryListItemContext> findPatientInquiryList(
		@Param("status") InquiryStatus status,
		@Param("category") InquiryCategory category,
		@Param("patientId") Long patientId
	);
}
