package com.armi.project.common.websocket.config;

import com.armi.project.common.security.refresh.StaffRefreshTokenStore;
import com.armi.project.common.security.jwt.JwtProvider;
import com.armi.project.domain.bedstation.repository.BedStationRepository;
import com.armi.project.domain.chatmessage.repository.ChatMessageRepository;
import com.armi.project.domain.mission.repository.MissionRepository;
import com.armi.project.domain.nursecall.repository.NurseCallReadRepository;
import com.armi.project.domain.nursecall.repository.NurseCallRepository;
import com.armi.project.domain.patient.repository.PatientRepository;
import com.armi.project.domain.patientinquiry.repository.PatientInquiryRepository;
import com.armi.project.domain.prohibiteditem.repository.ProhibitedItemRepository;
import com.armi.project.domain.request.repository.RequestRepository;
import com.armi.project.domain.robot.repository.RobotRepository;
import com.armi.project.domain.robotactionlog.repository.RobotActionLogRepository;
import com.armi.project.domain.session.repository.SessionRepository;
import com.armi.project.domain.tablet.repository.TabletRepository;
import com.armi.project.domain.patientmemory.repository.PatientMemoryRepository;
import com.armi.project.domain.staff.repository.StaffDeviceTokenRepository;
import com.armi.project.domain.staff.repository.StaffRepository;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.messaging.simp.stomp.StompHeaders;
import org.springframework.messaging.simp.stomp.StompSession;
import org.springframework.messaging.simp.stomp.StompSessionHandlerAdapter;
import org.springframework.messaging.converter.MappingJackson2MessageConverter;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.messaging.WebSocketStompClient;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class WebSocketConnectionTest {

	@LocalServerPort
	private int port;

	@Autowired
	private JwtProvider jwtProvider;

	@Autowired
	@Qualifier("webSocketHeartbeatScheduler")
	private TaskScheduler webSocketHeartbeatScheduler;

	@MockitoBean
	TabletRepository tabletRepository;

	@MockitoBean
	BedStationRepository bedStationRepository;

	@MockitoBean
	MissionRepository missionRepository;

	@MockitoBean
	NurseCallRepository nurseCallRepository;

	@MockitoBean
	NurseCallReadRepository nurseCallReadRepository;

	@MockitoBean
	PatientRepository patientRepository;

	@MockitoBean
	RobotRepository robotRepository;

	@MockitoBean
	RobotActionLogRepository robotActionLogRepository;

	@MockitoBean
	SessionRepository sessionRepository;

	@MockitoBean
	ChatMessageRepository chatMessageRepository;

	@MockitoBean
	PatientInquiryRepository patientInquiryRepository;

	@MockitoBean
	RequestRepository requestRepository;

	@MockitoBean
	ProhibitedItemRepository prohibitedItemRepository;

	@MockitoBean
	StaffRepository staffRepository;

	@MockitoBean
	StaffDeviceTokenRepository staffDeviceTokenRepository;

	@MockitoBean
	PatientMemoryRepository patientMemoryRepository;

	@MockitoBean
	StaffRefreshTokenStore staffRefreshTokenStore;

	@Test
	@DisplayName("TABLET JWT를 포함하면 /ws STOMP CONNECT가 성공한다")
	void connect_withTabletToken_success() throws Exception {
		String accessToken = jwtProvider.issueTabletToken("TAB-001", 1L, 10L);

		StompSession session = connect("Bearer " + accessToken);

		assertThat(session.isConnected()).isTrue();
		session.disconnect();
	}

	@Test
	@DisplayName("STAFF JWT로 /ws STOMP CONNECT가 성공한다")
	void connect_withStaffToken_success() throws Exception {
		String accessToken = jwtProvider.issueStaffToken(1L, "staff01", "NURSE");

		StompSession session = connect("Bearer " + accessToken);

		assertThat(session.isConnected()).isTrue();
		session.disconnect();
	}

	@Test
	@DisplayName("WebSocket heartbeat scheduler bean이 등록된다")
	void heartbeatSchedulerBean_loaded() {
		assertThat(webSocketHeartbeatScheduler).isNotNull();
	}

	@Test
	@DisplayName("Authorization header가 없으면 /ws STOMP CONNECT가 거부된다")
	void connect_withoutToken_rejected() {
		assertThatThrownBy(() -> connect(null))
			.isInstanceOf(Exception.class);
	}

	@Test
	@DisplayName("invalid token이면 /ws STOMP CONNECT가 거부된다")
	void connect_withInvalidToken_rejected() {
		assertThatThrownBy(() -> connect("Bearer invalid-token"))
			.isInstanceOf(Exception.class);
	}

	private StompSession connect(String authorizationHeader) throws Exception {
		WebSocketStompClient stompClient = new WebSocketStompClient(new StandardWebSocketClient());
		stompClient.setMessageConverter(new MappingJackson2MessageConverter());

		String url = "ws://localhost:" + port + "/ws";
		StompHeaders headers = new StompHeaders();
		if (authorizationHeader != null) {
			headers.add("Authorization", authorizationHeader);
		}
		return stompClient.connectAsync(url, new WebSocketHttpHeaders(), headers, new StompSessionHandlerAdapter() {
		}).get(5, TimeUnit.SECONDS);
	}
}
