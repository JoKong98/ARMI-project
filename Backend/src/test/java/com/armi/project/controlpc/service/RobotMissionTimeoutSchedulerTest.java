package com.armi.project.controlpc.service;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Duration;
import java.time.OffsetDateTime;
import java.util.List;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.domain.mission.entity.InputType;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.repository.MissionRepository;

@ExtendWith(MockitoExtension.class)
class RobotMissionTimeoutSchedulerTest {

	@Mock
	private MissionRepository missionRepository;

	@Mock
	private RobotMissionFailureCoordinator failureCoordinator;

	@Mock
	private RobotMissionFailureLogGate logGate;

	@Test
	@DisplayName("설정된 timeout 이전 RobotActionLog 후보를 조회해 coordinator로 위임한다")
	void failTimedOutRobotMissions_delegatesCandidates() {
		Mission mission = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		when(missionRepository.findTimedOutRobotMissionCandidates(
			any(OffsetDateTime.class),
			any(),
			any(),
			any()
		)).thenReturn(List.of(mission));
		RobotMissionTimeoutScheduler scheduler = new RobotMissionTimeoutScheduler(
			missionRepository,
			failureCoordinator,
			new ControlPcProperties(null, Duration.ofSeconds(3), "ROB-001", 120000L,
				new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L)),
			logGate
		);

		scheduler.failTimedOutRobotMissions();

		ArgumentCaptor<OffsetDateTime> thresholdCaptor = ArgumentCaptor.forClass(OffsetDateTime.class);
		verify(missionRepository).findTimedOutRobotMissionCandidates(
			thresholdCaptor.capture(),
			org.mockito.ArgumentMatchers.eq(TaskType.ROBOT_ACTION),
			org.mockito.ArgumentMatchers.argThat(intents -> intents.contains(Intent.DELIVER_OBJECT)
				&& intents.contains(Intent.RETURN_HOME)),
			org.mockito.ArgumentMatchers.argThat(statuses -> statuses.contains(MissionStatus.READY)
				&& statuses.contains(MissionStatus.IN_PROGRESS))
		);
		verify(failureCoordinator).failTimedOutMission(org.mockito.ArgumentMatchers.eq(mission),
			any(OffsetDateTime.class));
	}

	@Test
	@DisplayName("후보별 처리 예외가 나도 다음 후보 처리를 계속한다")
	void failTimedOutRobotMissions_whenCandidateFails_continuesNextCandidate() {
		Mission first = Mission.create(7001L, 3001L, TaskType.ROBOT_ACTION, Intent.DELIVER_OBJECT, InputType.VOICE);
		Mission second = Mission.create(7002L, 3002L, TaskType.ROBOT_ACTION, Intent.RETURN_HOME, InputType.VOICE);
		when(missionRepository.findTimedOutRobotMissionCandidates(any(OffsetDateTime.class), any(), any(), any()))
			.thenReturn(List.of(first, second));
		doThrow(new IllegalStateException("boom")).when(failureCoordinator)
			.failTimedOutMission(org.mockito.ArgumentMatchers.eq(first), any(OffsetDateTime.class));

		scheduler().failTimedOutRobotMissions();

		verify(failureCoordinator).failTimedOutMission(org.mockito.ArgumentMatchers.eq(first), any(OffsetDateTime.class));
		verify(failureCoordinator).failTimedOutMission(org.mockito.ArgumentMatchers.eq(second), any(OffsetDateTime.class));
	}

	@Test
	@DisplayName("repository 조회 예외는 scan 실패 로그 gate를 거치고 scheduler 밖으로 전파되지 않는다")
	void failTimedOutRobotMissions_whenScanFails_usesScanFailureGate() {
		when(missionRepository.findTimedOutRobotMissionCandidates(any(OffsetDateTime.class), any(), any(), any()))
			.thenThrow(new IllegalStateException("db down"));
		when(logGate.shouldLogSchedulerScanFailure(org.mockito.ArgumentMatchers.anyLong())).thenReturn(true);

		scheduler().failTimedOutRobotMissions();

		verify(logGate).shouldLogSchedulerScanFailure(org.mockito.ArgumentMatchers.anyLong());
		verify(failureCoordinator, never()).failTimedOutMission(any(Mission.class), any(OffsetDateTime.class));
	}

	@Test
	@DisplayName("timeout 후보가 없으면 실패 처리를 위임하지 않는다")
	void failTimedOutRobotMissions_whenNoCandidates_skipsCoordinator() {
		when(missionRepository.findTimedOutRobotMissionCandidates(any(OffsetDateTime.class), any(), any(), any()))
			.thenReturn(List.of());

		scheduler().failTimedOutRobotMissions();

		verify(failureCoordinator, never()).failTimedOutMission(any(Mission.class), any(OffsetDateTime.class));
	}

	private RobotMissionTimeoutScheduler scheduler() {
		return new RobotMissionTimeoutScheduler(
			missionRepository,
			failureCoordinator,
			new ControlPcProperties(null, Duration.ofSeconds(3), "ROB-001", 120000L,
				new ControlPcProperties.Grpc(new ControlPcProperties.Auth(false, ""), 0L)),
			logGate
		);
	}
}
