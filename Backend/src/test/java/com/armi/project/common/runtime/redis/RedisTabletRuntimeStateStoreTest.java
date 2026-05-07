package com.armi.project.common.runtime.redis;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;

class RedisTabletRuntimeStateStoreTest extends RedisRuntimeStateStoreTestSupport {

	@Test
	@DisplayName("tablet runtime state update and find round-trip JSON")
	void updateAndFind_roundTrip() {
		RedisTabletRuntimeStateStore store = new RedisTabletRuntimeStateStore(redisTemplate, objectMapper);
		OffsetDateTime updatedAt = OffsetDateTime.parse("2026-05-05T10:00:00+09:00");

		store.update(new UpdateTabletRuntimeStateCommand(
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			3001L,
			5008L,
			9001L,
			true,
			true,
			true,
			updatedAt
		));

		TabletRuntimeState state = store.findByTabletId("TAB-05").orElseThrow();

		assertThat(state.tabletId()).isEqualTo("TAB-05");
		assertThat(state.missionId()).isEqualTo(5008L);
		assertThat(state.hasActiveMission()).isTrue();
		assertThat(state.updatedAt()).isEqualTo(updatedAt);
		assertThat(raw("tablet_runtime:TAB-05")).contains("\"tabletId\":\"TAB-05\"");
		assertThat(ttl("tablet_runtime:TAB-05")).isNull();
	}

	@Test
	@DisplayName("tablet runtime state returns empty when absent and overwrites previous value")
	void findMissingAndOverwrite() {
		RedisTabletRuntimeStateStore store = new RedisTabletRuntimeStateStore(redisTemplate, objectMapper);

		assertThat(store.findByTabletId("TAB-05")).isEmpty();

		store.update(command(5008L, true));
		store.update(command(null, false));

		TabletRuntimeState state = store.findByTabletId("TAB-05").orElseThrow();
		assertThat(state.missionId()).isNull();
		assertThat(state.hasActiveMission()).isFalse();
		assertThat(ttl("tablet_runtime:TAB-05")).isNull();
	}

	private UpdateTabletRuntimeStateCommand command(Long missionId, boolean hasActiveMission) {
		return new UpdateTabletRuntimeStateCommand(
			"TAB-05",
			101L,
			12L,
			"ROBOT-01",
			3001L,
			missionId,
			null,
			true,
			hasActiveMission,
			false,
			OffsetDateTime.parse("2026-05-05T10:00:00+09:00")
		);
	}
}
