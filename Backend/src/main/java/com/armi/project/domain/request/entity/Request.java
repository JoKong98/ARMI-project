package com.armi.project.domain.request.entity;

import java.time.OffsetDateTime;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.common.exception.RequestErrorCode;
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
@Table(name = "requests")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Request {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "request_id")
	private Long requestId;

	@Column(name = "session_id", nullable = false)
	private Long sessionId;

	@Column(name = "patient_id", nullable = false)
	private Long patientId;

	@Enumerated(EnumType.STRING)
	@Column(name = "request_status", nullable = false, length = 20)
	private RequestStatus requestStatus;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	@Column(name = "updated_at", nullable = false)
	private OffsetDateTime updatedAt;

	private Request(Long sessionId, Long patientId) {
		this.sessionId = sessionId;
		this.patientId = patientId;
		this.requestStatus = RequestStatus.RECEIVED;
		this.createdAt = OffsetDateTime.now();
		this.updatedAt = OffsetDateTime.now();
	}

	public static Request create(Long sessionId, Long patientId) {
		return new Request(sessionId, patientId);
	}

	public void changeStatus(RequestStatus newStatus) {
		if (!this.requestStatus.canTransitionTo(newStatus)) {
			throw new BusinessException(RequestErrorCode.INVALID_STATUS_TRANSITION);
		}
		this.requestStatus = newStatus;
		this.updatedAt = OffsetDateTime.now();
	}
}
