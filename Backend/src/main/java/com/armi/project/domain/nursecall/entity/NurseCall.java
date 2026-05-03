package com.armi.project.domain.nursecall.entity;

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
@Table(name = "nurse_calls")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class NurseCall {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "nurse_call_id")
	private Long nurseCallId;

	@Column(name = "mission_id", nullable = false)
	private Long missionId;

	@Column(name = "patient_id", nullable = false)
	private Long patientId;

	@Enumerated(EnumType.STRING)
	@Column(name = "priority", nullable = false, length = 20)
	private NurseCallPriority priority;

	@Enumerated(EnumType.STRING)
	@Column(name = "nurse_call_status", nullable = false, length = 20)
	private NurseCallStatus nurseCallStatus;

	@Column(name = "resolved_by")
	private Long resolvedBy;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	@Column(name = "resolved_at")
	private OffsetDateTime resolvedAt;

	private NurseCall(Long missionId, Long patientId, NurseCallPriority priority) {
		this.missionId = missionId;
		this.patientId = patientId;
		this.priority = priority;
		this.nurseCallStatus = NurseCallStatus.PENDING;
		this.createdAt = OffsetDateTime.now();
	}

	public static NurseCall create(Long missionId, Long patientId, NurseCallPriority priority) {
		return new NurseCall(missionId, patientId, priority);
	}

	public void resolve(Long staffId) {
		this.nurseCallStatus = NurseCallStatus.RESOLVED;
		this.resolvedBy = staffId;
		this.resolvedAt = OffsetDateTime.now();
	}

	public void cancel() {
		this.nurseCallStatus = NurseCallStatus.CANCELED;
	}

	public boolean isCancelable() {
		return this.nurseCallStatus == NurseCallStatus.PENDING;
	}
}
