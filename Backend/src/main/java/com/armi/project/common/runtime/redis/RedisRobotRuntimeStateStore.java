package com.armi.project.common.runtime.redis;

import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.Optional;

import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.common.runtime.store.RobotRuntimeStateStore;
import com.fasterxml.jackson.databind.ObjectMapper;

@Component
@ConditionalOnBean(StringRedisTemplate.class)
public class RedisRobotRuntimeStateStore extends RedisRuntimeStateStoreSupport implements RobotRuntimeStateStore {

	private static final String KEY_PREFIX = "robot_status:";
	private static final Duration ROBOT_STATUS_TTL = Duration.ofMinutes(5);

	public RedisRobotRuntimeStateStore(StringRedisTemplate redisTemplate, ObjectMapper objectMapper) {
		super(redisTemplate, objectMapper);
	}

	@Override
	public Optional<RobotRuntimeState> findByRobotId(String robotId) {
		if (robotId == null || robotId.isBlank()) {
			return Optional.empty();
		}
		return Optional.ofNullable(read(key(robotId), RobotRuntimeState.class));
	}

	@Override
	public void update(UpdateRobotRuntimeStateCommand command) {
		write(key(command.robotId()), new RobotRuntimeState(
			command.robotId(),
			command.robotStatus(),
			command.currentMissionId(),
			command.lastTaskStatus(),
			command.lastErrorCode(),
			updatedAt(command.lastSeenAt())
		), ROBOT_STATUS_TTL);
	}

	private String key(String robotId) {
		return KEY_PREFIX + robotId;
	}

	private OffsetDateTime updatedAt(OffsetDateTime lastSeenAt) {
		return lastSeenAt == null ? OffsetDateTime.now() : lastSeenAt;
	}
}
