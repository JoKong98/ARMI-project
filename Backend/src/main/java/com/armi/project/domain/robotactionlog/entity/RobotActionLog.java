package com.armi.project.domain.robotactionlog.entity;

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
@Table(name = "robot_action_logs")
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class RobotActionLog {

	@Id
	@GeneratedValue(strategy = GenerationType.IDENTITY)
	@Column(name = "robot_action_log_id")
	private Long robotActionLogId;

	@Column(name = "mission_id", nullable = false)
	private Long missionId;

	@Column(name = "robot_id", nullable = false, length = 20)
	private String robotId;

	@Enumerated(EnumType.STRING)
	@Column(name = "action_type", nullable = false, length = 50)
	private RobotActionType actionType;

	@Enumerated(EnumType.STRING)
	@Column(name = "result", length = 20)
	private RobotActionResult result;

	@Enumerated(EnumType.STRING)
	@Column(name = "task_status", length = 30)
	private RobotTaskStatus taskStatus;

	@Enumerated(EnumType.STRING)
	@Column(name = "error_code", length = 50)
	private RobotErrorCode errorCode;

	@Column(name = "error_details", columnDefinition = "TEXT")
	private String errorDetails;

	@Column(name = "message", columnDefinition = "TEXT")
	private String message;

	@Column(name = "retry_count")
	private Integer retryCount;

	@Column(name = "execution_time_ms")
	private Long executionTimeMs;

	@Column(name = "control_request_id", length = 64)
	private String controlRequestId;

	@Column(name = "created_at", nullable = false)
	private OffsetDateTime createdAt;

	private RobotActionLog(Long missionId, String robotId, RobotActionType actionType) {
		this.missionId = missionId;
		this.robotId = robotId;
		this.actionType = actionType;
		this.createdAt = OffsetDateTime.now();
	}

	public static RobotActionLog create(Long missionId, String robotId, RobotActionType actionType) {
		return new RobotActionLog(missionId, robotId, actionType);
	}

	public void recordResult(
		RobotActionResult result,
		RobotTaskStatus taskStatus,
		String message,
		Long executionTimeMs,
		Integer retryCount
	) {
		this.result = result;
		this.taskStatus = taskStatus;
		this.message = message;
		this.executionTimeMs = executionTimeMs;
		this.retryCount = retryCount;
	}

	public void recordError(RobotErrorCode errorCode, String errorDetails) {
		this.errorCode = errorCode;
		this.errorDetails = errorDetails;
	}

	public void assignControlRequestId(String controlRequestId) {
		this.controlRequestId = controlRequestId;
	}
}
