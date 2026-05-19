package com.armi.project.controlpc.service;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.Set;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import com.armi.project.controlpc.config.ControlPcProperties;
import com.armi.project.domain.mission.entity.Intent;
import com.armi.project.domain.mission.entity.Mission;
import com.armi.project.domain.mission.entity.MissionStatus;
import com.armi.project.domain.mission.entity.TaskType;
import com.armi.project.domain.mission.repository.MissionRepository;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@Slf4j
public class RobotMissionTimeoutScheduler {

	private static final Set<Intent> ROBOT_OPERATION_INTENTS = Set.of(
		Intent.DELIVER_OBJECT,
		Intent.RETURN_OBJECT_TO_ORIGIN,
		Intent.RETURN_HOME
	);
	private static final Set<MissionStatus> FAILABLE_ROBOT_STATUSES =
		Set.of(MissionStatus.READY, MissionStatus.IN_PROGRESS);

	private final MissionRepository missionRepository;
	private final RobotMissionFailureCoordinator failureCoordinator;
	private final ControlPcProperties controlPcProperties;
	private final RobotMissionFailureLogGate logGate;

	@Scheduled(fixedDelayString = "${app.control-pc.mission-timeout-scan-delay-ms:20000}")
	public void failTimedOutRobotMissions() {
		OffsetDateTime now = OffsetDateTime.now();
		long timeoutMs = timeoutMs();
		OffsetDateTime threshold = now.minusNanos(timeoutMs * 1_000_000L);
		try {
			List<Mission> candidates = missionRepository.findTimedOutRobotMissionCandidates(
				threshold,
				TaskType.ROBOT_ACTION,
				ROBOT_OPERATION_INTENTS,
				FAILABLE_ROBOT_STATUSES
			);
			if (candidates.isEmpty()) {
				if (log.isDebugEnabled()) {
					log.debug(
						"ROBOT_MISSION_TIMEOUT_SCAN_NO_CANDIDATES. threshold={}, timeoutMs={}",
						threshold,
						timeoutMs
					);
				}
				return;
			}
			log.info(
				"ROBOT_MISSION_TIMEOUT_CANDIDATES_FOUND. count={}, threshold={}, timeoutMs={}",
				candidates.size(),
				threshold,
				timeoutMs
			);
			for (Mission candidate : candidates) {
				if (log.isDebugEnabled()) {
					log.debug(
						"ROBOT_MISSION_TIMEOUT_CANDIDATE_DETAIL. missionId={}, missionStatus={}, intent={}",
						candidate.getMissionId(),
						candidate.getMissionStatus(),
						candidate.getIntent()
					);
				}
				try {
					failureCoordinator.failTimedOutMission(candidate, now);
				} catch (RuntimeException e) {
					log.error("ROBOT_MISSION_TIMEOUT_PROCESS_FAILED. missionId={}", candidate.getMissionId(), e);
				}
			}
		} catch (RuntimeException e) {
			if (logGate.shouldLogSchedulerScanFailure(System.currentTimeMillis())) {
				log.error(
					"ROBOT_MISSION_TIMEOUT_SCAN_FAILED. threshold={}, timeoutMs={}",
					threshold,
					timeoutMs,
					e
				);
			}
		}
	}

	private long timeoutMs() {
		long configured = controlPcProperties.missionTimeoutMs();
		return configured > 0 ? configured : 120000L;
	}
}
