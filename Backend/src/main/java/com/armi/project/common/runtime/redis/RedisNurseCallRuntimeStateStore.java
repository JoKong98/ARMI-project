package com.armi.project.common.runtime.redis;

import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.Optional;

import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import com.armi.project.common.runtime.model.NurseCallRuntimeState;
import com.armi.project.common.runtime.model.UpdateNurseCallRuntimeStateCommand;
import com.armi.project.common.runtime.store.NurseCallRuntimeStateStore;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;
import com.fasterxml.jackson.databind.ObjectMapper;

@Component
@ConditionalOnBean(StringRedisTemplate.class)
public class RedisNurseCallRuntimeStateStore extends RedisRuntimeStateStoreSupport implements NurseCallRuntimeStateStore {

	private static final String KEY_PREFIX = "nurse_call_state:";
	private static final Duration TERMINAL_STATE_TTL = Duration.ofMinutes(30);

	public RedisNurseCallRuntimeStateStore(StringRedisTemplate redisTemplate, ObjectMapper objectMapper) {
		super(redisTemplate, objectMapper);
	}

	@Override
	public Optional<NurseCallRuntimeState> findByNurseCallId(Long nurseCallId) {
		if (nurseCallId == null) {
			return Optional.empty();
		}
		return Optional.ofNullable(read(key(nurseCallId), NurseCallRuntimeState.class));
	}

	@Override
	public void update(UpdateNurseCallRuntimeStateCommand command) {
		NurseCallRuntimeState state = new NurseCallRuntimeState(
			command.nurseCallId(),
			command.missionId(),
			command.patientId(),
			command.bedStationId(),
			command.priority(),
			command.nurseCallStatus(),
			command.resolvedBy(),
			command.createdAt(),
			command.resolvedAt(),
			updatedAt(command.updatedAt())
		);
		if (isTerminal(command.nurseCallStatus())) {
			write(key(command.nurseCallId()), state, TERMINAL_STATE_TTL);
			return;
		}
		write(key(command.nurseCallId()), state);
	}

	private boolean isTerminal(NurseCallStatus status) {
		return status == NurseCallStatus.RESOLVED || status == NurseCallStatus.CANCELED;
	}

	private String key(Long nurseCallId) {
		return KEY_PREFIX + nurseCallId;
	}

	private OffsetDateTime updatedAt(OffsetDateTime updatedAt) {
		return updatedAt == null ? OffsetDateTime.now() : updatedAt;
	}
}
