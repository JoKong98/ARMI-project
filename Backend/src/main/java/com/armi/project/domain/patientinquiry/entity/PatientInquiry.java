package com.armi.project.domain.patientinquiry.entity;

import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Entity
@Getter
@Table(name = "patient_inquiries")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class PatientInquiry {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "patient_inquiry_id")
	private Long patientInquiryId;

	@Column(name = "mission_id", nullable = false)
	private Long missionId;

	@Column(name = "patient_id", nullable = false)
	private Long patientId;

	@Column(name = "raw_text", nullable = false, columnDefinition = "TEXT")
	private String rawText;

	@Column(name = "content", nullable = false, columnDefinition = "TEXT")
	private String content;

	@Enumerated(EnumType.STRING)
	@Column(name = "category", nullable = false, length = 30)
	private InquiryCategory category;

	@Enumerated(EnumType.STRING)
	@Column(name = "inquiry_status", nullable = false, length = 20)
	private InquiryStatus inquiryStatus;

	@Column(name = "memo_text", columnDefinition = "TEXT")
	private String memoText;

	@Column(name = "resolved_by")
	private Long resolvedBy;

	@Column(name = "resolved_at")
	private OffsetDateTime resolvedAt;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	private PatientInquiry(
		Long missionId,
		Long patientId,
		String rawText,
		String content,
		InquiryCategory category
	) {
		this.missionId = missionId;
		this.patientId = patientId;
		this.rawText = rawText;
		this.content = content;
		this.category = category;
		this.inquiryStatus = InquiryStatus.PENDING;
		this.createdAt = OffsetDateTime.now();
	}

	public static PatientInquiry create(
		Long missionId,
		Long patientId,
		String rawText,
		String content,
		InquiryCategory category
	) {
		return new PatientInquiry(missionId, patientId, rawText, content, category);
	}

	public void check() {
		this.inquiryStatus = InquiryStatus.CHECKED;
	}

	public void resolve(Long staffId) {
		this.inquiryStatus = InquiryStatus.RESOLVED;
		this.resolvedBy = staffId;
		this.resolvedAt = OffsetDateTime.now();
	}

	public void updateMemo(String memoText) {
		this.memoText = memoText;
	}
}
