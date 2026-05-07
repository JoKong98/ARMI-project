package com.armi.project.common.runtime.redis;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.List;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.robotactionlog.entity.RobotTaskStatus;

class RedisMissionRuntimeStateStoreTest extends RedisRuntimeStateStoreTestSupport {

	@Test
	@DisplayName("mission runtime state update and find round-trip JSON")
	void updateAndFind_roundTrip() {
		RedisMissionRuntimeStateStore store = new RedisMissionRuntimeStateStore(redisTemplate, objectMapper);
		OffsetDateTime updatedAt = OffsetDateTime.parse("2026-05-05T10:00:00+09:00");

		store.update(new UpdateMissionRuntimeStateCommand(
			5008L,
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			"ROBOT-01",
			Intent.DELIVER_OBJECT,
			MissionStatus.IN_PROGRESS,
			"water",
			"moving",
			30,
			120,
			List.of("move", "pick"),
			RobotTaskStatus.EXECUTING,
			"running",
			null,
			1,
			null,
			updatedAt
		));

		MissionRuntimeState state = store.findByMissionId(5008L).orElseThrow();

		assertThat(state.missionId()).isEqualTo(5008L);
		assertThat(state.intent()).isEqualTo(Intent.DELIVER_OBJECT);
		assertThat(state.taskStatus()).isEqualTo(RobotTaskStatus.EXECUTING);
		assertThat(state.updatedAt()).isEqualTo(updatedAt);
		assertThat(raw("mission_state:5008")).contains("\"missionId\":5008");
		assertThat(ttl("mission_state:5008")).isNull();
	}

	@Test
	@DisplayName("mission runtime state returns empty when absent and overwrites previous value")
	void findMissingAndOverwrite() {
		RedisMissionRuntimeStateStore store = new RedisMissionRuntimeStateStore(redisTemplate, objectMapper);

		assertThat(store.findByMissionId(5008L)).isEmpty();

		store.update(command(MissionStatus.IN_PROGRESS, RobotTaskStatus.RECEIVED, "first"));
		store.update(command(MissionStatus.FAILED, RobotTaskStatus.FAILED, "second"));

		MissionRuntimeState state = store.findByMissionId(5008L).orElseThrow();
		assertThat(state.missionStatus()).isEqualTo(MissionStatus.FAILED);
		assertThat(state.taskStatus()).isEqualTo(RobotTaskStatus.FAILED);
		assertThat(state.message()).isEqualTo("second");
		assertThat(ttl("mission_state:5008")).isEqualTo(Duration.ofMinutes(30));
	}

	private UpdateMissionRuntimeStateCommand command(
		MissionStatus missionStatus,
		RobotTaskStatus taskStatus,
		String message
	) {
		return new UpdateMissionRuntimeStateCommand(
			5008L,
			7001L,
			3001L,
			101L,
			"TAB-05",
			12L,
			"ROBOT-01",
			Intent.DELIVER_OBJECT,
			missionStatus,
			"water",
			null,
			null,
			null,
			List.of(),
			taskStatus,
			message,
			null,
			0,
			null,
			OffsetDateTime.parse("2026-05-05T10:00:00+09:00")
		);
	}
}
