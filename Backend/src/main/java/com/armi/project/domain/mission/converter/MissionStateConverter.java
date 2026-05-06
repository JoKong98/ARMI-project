package com.armi.project.domain.mission.converter;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Component;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.domain.mission.dto.response.CancelMissionResponse;
import com.armi.project.domain.mission.dto.response.MissionStateResponse;
import com.armi.project.domain.mission.dto.response.MissionStateResponse.MissionStepResponse;
import com.armi.project.domain.mission.entity.Mission;

@Component
public class MissionStateConverter {

	public MissionStateResponse toResponse(
		Mission mission,
		MissionRuntimeState runtimeState,
		boolean robotAvailable,
		boolean nurseCallEnabled,
		boolean emergencyStopEnabled
	) {
		return new MissionStateResponse(
			mission.getMissionId(),
			mission.getRequestId(),
			mission.getSessionId(),
			runtimeState.patientId(),
			runtimeState.tabletId(),
			runtimeState.bedStationId(),
			runtimeState.robotId(),
			mission.getTaskType().name(),
			mission.getIntent().name(),
			mission.getMissionStatus().name(),
			runtimeState.taskStatus() == null ? null : runtimeState.taskStatus().name(),
			runtimeState.requestedTarget(),
			runtimeState.currentStep(),
			runtimeState.progressPercent(),
			runtimeState.etaSeconds(),
			toStepResponses(runtimeState.stepList()),
			runtimeState.message(),
			mission.getFailReason(),
			runtimeState.errorCode(),
			runtimeState.retryCount(),
			robotAvailable,
			nurseCallEnabled,
			emergencyStopEnabled
		);
	}

	public CancelMissionResponse toCancelResponse(
		Mission mission,
		String tabletId,
		String previousStatus,
		OffsetDateTime canceledAt
	) {
		return new CancelMissionResponse(
			mission.getMissionId(),
			mission.getRequestId(),
			mission.getSessionId(),
			tabletId,
			previousStatus,
			mission.getMissionStatus().name(),
			canceledAt
		);
	}

	private List<MissionStepResponse> toStepResponses(List<?> stepList) {
		if (stepList == null) {
			return List.of();
		}
		return stepList.stream()
			.map(this::toStepResponse)
			.toList();
	}

	private MissionStepResponse toStepResponse(Object step) {
		if (step instanceof MissionStepResponse response) {
			return response;
		}
		if (step instanceof Map<?, ?> values) {
			return new MissionStepResponse(
				toStringValue(values.get("code")),
				toStringValue(values.get("label")),
				toBooleanValue(values.get("done")),
				toBooleanValue(values.get("active"))
			);
		}
		return new MissionStepResponse(toStringValue(step), toStringValue(step), false, false);
	}

	private String toStringValue(Object value) {
		return value == null ? null : value.toString();
	}

	private boolean toBooleanValue(Object value) {
		if (value instanceof Boolean booleanValue) {
			return booleanValue;
		}
		return value != null && Boolean.parseBoolean(value.toString());
	}
}
