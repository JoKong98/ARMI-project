package com.armi.project.common.websocket.destination;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class WebSocketDestinationsTest {

	@Test
	@DisplayName("tabletId로 tablet topic destination을 생성한다")
	void tablet_returnsTabletDestination() {
		String destination = WebSocketDestinations.tablet("TAB-01");

		assertThat(destination).isEqualTo("/topic/tablets/TAB-01");
	}

	@Test
	@DisplayName("tabletId and sessionId create tablet session topic destination")
	void tabletSession_returnsTabletSessionDestination() {
		String destination = WebSocketDestinations.tabletSession("TAB-001", 3001L);

		assertThat(destination).isEqualTo("/topic/tablets/TAB-001/sessions/3001");
	}

	@Test
	@DisplayName("missionId로 mission topic destination을 생성한다")
	void mission_returnsMissionDestination() {
		String destination = WebSocketDestinations.mission(1L);

		assertThat(destination).isEqualTo("/topic/missions/1");
	}

	@Test
	@DisplayName("staff nurse call topic destination을 생성한다")
	void staffNurseCalls_returnsStaffNurseCallsDestination() {
		String destination = WebSocketDestinations.staffNurseCalls();

		assertThat(destination).isEqualTo("/topic/staff/nurse-calls");
	}

	@Test
	@DisplayName("staff inquiry topic destination을 생성한다")
	void staffInquiries_returnsStaffInquiriesDestination() {
		String destination = WebSocketDestinations.staffInquiries();

		assertThat(destination).isEqualTo("/topic/staff/inquiries");
	}

	@Test
	@DisplayName("staff robot topic destination을 생성한다")
	void staffRobots_returnsStaffRobotsDestination() {
		String destination = WebSocketDestinations.staffRobots();

		assertThat(destination).isEqualTo("/topic/staff/robots");
	}

	@Test
	@DisplayName("tabletId와 nurseCallId로 tablet nurse call topic destination을 생성한다")
	void tabletNurseCall_returnsTabletNurseCallDestination() {
		String destination = WebSocketDestinations.tabletNurseCall("TAB-001", 5001L);

		assertThat(destination).isEqualTo("/topic/tablets/TAB-001/nurse-calls/5001");
	}

	@Test
	@DisplayName("tabletId가 null이면 예외가 발생한다")
	void tablet_withNullTabletId_throwsException() {
		assertThatThrownBy(() -> WebSocketDestinations.tablet(null))
			.isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("tabletId");
	}

	@Test
	@DisplayName("tabletId가 blank이면 예외가 발생한다")
	void tablet_withBlankTabletId_throwsException() {
		assertThatThrownBy(() -> WebSocketDestinations.tablet(" "))
			.isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("tabletId");
	}

	@Test
	@DisplayName("missionId가 null이면 예외가 발생한다")
	void mission_withNullMissionId_throwsException() {
		assertThatThrownBy(() -> WebSocketDestinations.mission(null))
			.isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("missionId");
	}

	@Test
	@DisplayName("tablet session destination rejects null sessionId")
	void tabletSession_withNullSessionId_throwsException() {
		assertThatThrownBy(() -> WebSocketDestinations.tabletSession("TAB-001", null))
			.isInstanceOf(IllegalArgumentException.class)
			.hasMessageContaining("sessionId");
	}
}
