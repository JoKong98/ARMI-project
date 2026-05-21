package com.armi.project.domain.nursecall.fcm;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.OffsetDateTime;
import java.util.Map;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import com.armi.project.domain.nursecall.dto.projection.NurseCallFcmPayloadProjection;
import com.armi.project.domain.nursecall.entity.NurseCallPriority;

class NurseCallFcmPayloadBuilderTest {

	private final NurseCallFcmPayloadBuilder builder = new NurseCallFcmPayloadBuilder();

	@Test
	@DisplayName("projection을 type 없는 FCM data payload로 변환한다")
	void buildReturnsDataPayloadWithoutType() {
		NurseCallFcmPayloadProjection projection = createProjection("화장실 도움이 필요해요");

		Map<String, String> payload = builder.build(projection);

		assertThat(payload)
			.containsEntry("nurseCallId", "9001")
			.containsEntry("priority", "EMERGENCY")
			.containsEntry("patientName", "김수현")
			.containsEntry("roomCode", "501")
			.containsEntry("bedNumber", "A")
			.containsEntry("requestText", "화장실 도움이 필요해요")
			.containsEntry("createdAt", "2026-05-17T14:05:00+09:00");
		assertThat(payload).doesNotContainKey("type");
		assertThat(payload.keySet()).containsExactlyInAnyOrder(
			"nurseCallId",
			"priority",
			"patientName",
			"roomCode",
			"bedNumber",
			"requestText",
			"createdAt"
		);
		assertThat(payload.values()).allSatisfy(value -> assertThat(value).isInstanceOf(String.class));
	}

	@Test
	@DisplayName("requestText가 null이면 기본 문구를 사용한다")
	void buildUsesDefaultRequestTextWhenNull() {
		Map<String, String> payload = builder.build(createProjection(null));

		assertThat(payload.get("requestText")).isEqualTo(NurseCallFcmPayloadBuilder.DEFAULT_REQUEST_TEXT);
	}

	@Test
	@DisplayName("requestText가 blank이면 기본 문구를 사용한다")
	void buildUsesDefaultRequestTextWhenBlank() {
		Map<String, String> payload = builder.build(createProjection("   "));

		assertThat(payload.get("requestText")).isEqualTo(NurseCallFcmPayloadBuilder.DEFAULT_REQUEST_TEXT);
	}

	private NurseCallFcmPayloadProjection createProjection(String requestText) {
		return new NurseCallFcmPayloadProjection(
			9001L,
			8001L,
			7001L,
			6001L,
			"김수현",
			"501",
			"A",
			NurseCallPriority.EMERGENCY,
			OffsetDateTime.parse("2026-05-17T14:05:00+09:00"),
			requestText
		);
	}
}
