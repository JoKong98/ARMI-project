package com.armi.project.domain.mission.entity;

import java.time.OffsetDateTime;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.mission.exception.MissionErrorCode;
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
@Table(name = "missions")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Mission {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "mission_id")
	private Long missionId;

	@Column(name = "request_id", nullable = false)
	private Long requestId;

	@Column(name = "session_id", nullable = false)
	private Long sessionId;

	@Enumerated(EnumType.STRING)
	@Column(name = "task_type", nullable = false, length = 30)
	private TaskType taskType;

	@Enumerated(EnumType.STRING)
	@Column(name = "intent", nullable = false, length = 50)
	private Intent intent;

	@Enumerated(EnumType.STRING)
	@Column(name = "input_type", nullable = false, length = 20)
	private InputType inputType;

	@Enumerated(EnumType.STRING)
	@Column(name = "mission_status", nullable = false, length = 20)
	private MissionStatus missionStatus;

	@Column(name = "fail_reason", length = 255)
	private String failReason;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	@Column(name = "updated_at", nullable = false)
	private OffsetDateTime updatedAt;

	private Mission(Long requestId, Long sessionId, TaskType taskType, Intent intent, InputType inputType) {
		this.requestId = requestId;
		this.sessionId = sessionId;
		this.taskType = taskType;
		this.intent = intent;
		this.inputType = inputType;
		this.missionStatus = MissionStatus.RECEIVED;
		this.createdAt = OffsetDateTime.now();
		this.updatedAt = OffsetDateTime.now();
	}

	public static Mission create(
		Long requestId,
		Long sessionId,
		TaskType taskType,
		Intent intent,
		InputType inputType
	) {
		return new Mission(requestId, sessionId, taskType, intent, inputType);
	}

	public void changeStatus(MissionStatus newStatus) {
		if (!this.missionStatus.canTransitionTo(newStatus)) {
			throw new BusinessException(MissionErrorCode.INVALID_STATUS_TRANSITION);
		}
		this.missionStatus = newStatus;
		this.updatedAt = OffsetDateTime.now();
	}

	public void fail(String reason) {
		if (!this.missionStatus.canTransitionTo(MissionStatus.FAILED)) {
			throw new BusinessException(MissionErrorCode.INVALID_STATUS_TRANSITION);
		}
		this.missionStatus = MissionStatus.FAILED;
		this.failReason = reason;
		this.updatedAt = OffsetDateTime.now();
	}

	public void cancel(String failReason) {
		if (!this.missionStatus.canTransitionTo(MissionStatus.CANCELED)) {
			throw new BusinessException(MissionErrorCode.INVALID_STATUS_TRANSITION);
		}
		this.missionStatus = MissionStatus.CANCELED;
		this.failReason = failReason;
		this.updatedAt = OffsetDateTime.now();
	}
}
