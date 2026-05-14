package com.armi.project.common.runtime.redis;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.RobotRuntimeStatus;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

class RedisRobotRuntimeStateStoreTest extends RedisRuntimeStateStoreTestSupport {

	@Test
	@DisplayName("robot runtime state update and find round-trip JSON")
	void updateAndFind_roundTrip() {
		RedisRobotRuntimeStateStore store = new RedisRobotRuntimeStateStore(redisTemplate, objectMapper);
		OffsetDateTime lastSeenAt = OffsetDateTime.parse("2026-05-05T10:00:00+09:00");

		store.update(new UpdateRobotRuntimeStateCommand(
			"ROBOT-01",
			RobotRuntimeStatus.EXECUTING,
			5008L,
			RobotTaskStatus.EXECUTING,
			null,
			lastSeenAt
		));

		RobotRuntimeState state = store.findByRobotId("ROBOT-01").orElseThrow();

		assertThat(state.robotId()).isEqualTo("ROBOT-01");
		assertThat(state.robotStatus()).isEqualTo(RobotRuntimeStatus.EXECUTING);
		assertThat(state.currentMissionId()).isEqualTo(5008L);
		assertThat(state.lastSeenAt()).isEqualTo(lastSeenAt);
		assertThat(raw("robot_status:ROBOT-01")).contains("\"robotId\":\"ROBOT-01\"");
		assertThat(ttl("robot_status:ROBOT-01")).isEqualTo(Duration.ofMinutes(5));
	}

	@Test
	@DisplayName("robot runtime state returns empty when absent and overwrites previous value")
	void findMissingAndOverwrite() {
		RedisRobotRuntimeStateStore store = new RedisRobotRuntimeStateStore(redisTemplate, objectMapper);

		assertThat(store.findByRobotId("ROBOT-01")).isEmpty();

		store.update(command(RobotRuntimeStatus.EXECUTING, 5008L));
		store.update(command(RobotRuntimeStatus.IDLE, null));

		RobotRuntimeState state = store.findByRobotId("ROBOT-01").orElseThrow();
		assertThat(state.robotStatus()).isEqualTo(RobotRuntimeStatus.IDLE);
		assertThat(state.currentMissionId()).isNull();
		assertThat(ttl("robot_status:ROBOT-01")).isEqualTo(Duration.ofMinutes(5));
	}

	@Test
	@DisplayName("OFFLINE robot runtime state is stored without the normal heartbeat TTL")
	void update_offlineState_hasNoHeartbeatTtl() {
		RedisRobotRuntimeStateStore store = new RedisRobotRuntimeStateStore(redisTemplate, objectMapper);

		store.update(command(RobotRuntimeStatus.OFFLINE, 5008L));

		RobotRuntimeState state = store.findByRobotId("ROBOT-01").orElseThrow();
		assertThat(state.robotStatus()).isEqualTo(RobotRuntimeStatus.OFFLINE);
		assertThat(ttl("robot_status:ROBOT-01")).isNull();
	}

	private UpdateRobotRuntimeStateCommand command(RobotRuntimeStatus status, Long missionId) {
		return new UpdateRobotRuntimeStateCommand(
			"ROBOT-01",
			status,
			missionId,
			RobotTaskStatus.RECEIVED,
			null,
			OffsetDateTime.parse("2026-05-05T10:00:00+09:00")
		);
	}
}
