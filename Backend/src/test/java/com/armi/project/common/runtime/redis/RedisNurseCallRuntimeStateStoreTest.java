package com.armi.project.common.runtime.redis;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.time.OffsetDateTime;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.common.runtime.model.NurseCallRuntimeState;
import com.armi.project.common.runtime.model.UpdateNurseCallRuntimeStateCommand;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;
import com.armi.project.domain.nursecall.entity.NurseCallStatus;

class RedisNurseCallRuntimeStateStoreTest extends RedisRuntimeStateStoreTestSupport {

	@Test
	@DisplayName("nurse call runtime state update and find round-trip JSON")
	void updateAndFind_roundTrip() {
		RedisNurseCallRuntimeStateStore store = new RedisNurseCallRuntimeStateStore(redisTemplate, objectMapper);
		OffsetDateTime createdAt = OffsetDateTime.parse("2026-05-05T10:00:00+09:00");

		store.update(new UpdateNurseCallRuntimeStateCommand(
			9001L,
			5008L,
			101L,
			12L,
			NurseCallPriority.EMERGENCY,
			NurseCallStatus.PENDING,
			null,
			createdAt,
			null,
			createdAt
		));

		NurseCallRuntimeState state = store.findByNurseCallId(9001L).orElseThrow();

		assertThat(state.nurseCallId()).isEqualTo(9001L);
		assertThat(state.priority()).isEqualTo(NurseCallPriority.EMERGENCY);
		assertThat(state.nurseCallStatus()).isEqualTo(NurseCallStatus.PENDING);
		assertThat(state.createdAt()).isEqualTo(createdAt);
		assertThat(raw("nurse_call_state:9001")).contains("\"nurseCallId\":9001");
		assertThat(ttl("nurse_call_state:9001")).isNull();
	}

	@Test
	@DisplayName("nurse call runtime state returns empty when absent and overwrites previous value")
	void findMissingAndOverwrite() {
		RedisNurseCallRuntimeStateStore store = new RedisNurseCallRuntimeStateStore(redisTemplate, objectMapper);

		assertThat(store.findByNurseCallId(9001L)).isEmpty();

		store.update(command(NurseCallStatus.PENDING, null));
		store.update(command(NurseCallStatus.RESOLVED, 201L));

		NurseCallRuntimeState state = store.findByNurseCallId(9001L).orElseThrow();
		assertThat(state.nurseCallStatus()).isEqualTo(NurseCallStatus.RESOLVED);
		assertThat(state.resolvedBy()).isEqualTo(201L);
		assertThat(ttl("nurse_call_state:9001")).isEqualTo(Duration.ofMinutes(30));
	}

	private UpdateNurseCallRuntimeStateCommand command(NurseCallStatus status, Long resolvedBy) {
		OffsetDateTime now = OffsetDateTime.parse("2026-05-05T10:00:00+09:00");
		return new UpdateNurseCallRuntimeStateCommand(
			9001L,
			5008L,
			101L,
			12L,
			NurseCallPriority.NORMAL,
			status,
			resolvedBy,
			now,
			resolvedBy == null ? null : now,
			now
		);
	}
}
