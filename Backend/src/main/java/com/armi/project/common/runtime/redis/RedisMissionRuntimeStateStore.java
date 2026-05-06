package com.armi.project.common.runtime.redis;

import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.Optional;

import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.common.runtime.store.MissionRuntimeStateStore;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.fasterxml.jackson.databind.ObjectMapper;

@Component
@ConditionalOnBean(StringRedisTemplate.class)
public class RedisMissionRuntimeStateStore extends RedisRuntimeStateStoreSupport implements MissionRuntimeStateStore {

	private static final String KEY_PREFIX = "mission_state:";
	private static final Duration TERMINAL_STATE_TTL = Duration.ofMinutes(30);

	public RedisMissionRuntimeStateStore(StringRedisTemplate redisTemplate, ObjectMapper objectMapper) {
		super(redisTemplate, objectMapper);
	}

	@Override
	public Optional<MissionRuntimeState> findByMissionId(Long missionId) {
		if (missionId == null) {
			return Optional.empty();
		}
		return Optional.ofNullable(read(key(missionId), MissionRuntimeState.class));
	}

	@Override
	public void update(UpdateMissionRuntimeStateCommand command) {
		MissionRuntimeState state = new MissionRuntimeState(
			command.missionId(),
			command.requestId(),
			command.sessionId(),
			command.patientId(),
			command.tabletId(),
			command.bedStationId(),
			command.robotId(),
			command.intent(),
			command.missionStatus(),
			command.requestedTarget(),
			command.currentStep(),
			command.progressPercent(),
			command.etaSeconds(),
			command.stepList(),
			command.taskStatus(),
			command.message(),
			command.errorCode(),
			command.retryCount(),
			command.failReason(),
			updatedAt(command.updatedAt())
		);
		if (isTerminal(command.missionStatus())) {
			write(key(command.missionId()), state, TERMINAL_STATE_TTL);
			return;
		}
		write(key(command.missionId()), state);
	}

	private boolean isTerminal(MissionStatus status) {
		return status == MissionStatus.COMPLETED
			|| status == MissionStatus.FAILED
			|| status == MissionStatus.CANCELED
			|| status == MissionStatus.FALLBACK
			|| status == MissionStatus.POLICY_BLOCKED;
	}

	private String key(Long missionId) {
		return KEY_PREFIX + missionId;
	}

	private OffsetDateTime updatedAt(OffsetDateTime updatedAt) {
		return updatedAt == null ? OffsetDateTime.now() : updatedAt;
	}
}
