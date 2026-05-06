package com.armi.project.common.runtime.redis;

import java.time.OffsetDateTime;
import java.util.Optional;

import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;
import com.armi.project.common.runtime.store.TabletRuntimeStateStore;
import com.fasterxml.jackson.databind.ObjectMapper;

@Component
@ConditionalOnBean(StringRedisTemplate.class)
public class RedisTabletRuntimeStateStore extends RedisRuntimeStateStoreSupport implements TabletRuntimeStateStore {

	private static final String KEY_PREFIX = "tablet_runtime:";

	public RedisTabletRuntimeStateStore(StringRedisTemplate redisTemplate, ObjectMapper objectMapper) {
		super(redisTemplate, objectMapper);
	}

	@Override
	public Optional<TabletRuntimeState> findByTabletId(String tabletId) {
		if (tabletId == null || tabletId.isBlank()) {
			return Optional.empty();
		}
		return Optional.ofNullable(read(key(tabletId), TabletRuntimeState.class));
	}

	@Override
	public void update(UpdateTabletRuntimeStateCommand command) {
		write(key(command.tabletId()), new TabletRuntimeState(
			command.tabletId(),
			command.patientId(),
			command.bedStationId(),
			command.robotId(),
			command.sessionId(),
			command.missionId(),
			command.nurseCallId(),
			command.hasActiveSession(),
			command.hasActiveMission(),
			command.hasActiveNurseCall(),
			updatedAt(command.updatedAt())
		));
	}

	private String key(String tabletId) {
		return KEY_PREFIX + tabletId;
	}

	private OffsetDateTime updatedAt(OffsetDateTime updatedAt) {
		return updatedAt == null ? OffsetDateTime.now() : updatedAt;
	}
}
