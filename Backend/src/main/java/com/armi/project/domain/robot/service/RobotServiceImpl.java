package com.armi.project.domain.robot.service;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.armi.project.domain.robot.dto.response.RobotHomeContext;
import com.armi.project.domain.robot.entity.RobotStatus;
import com.armi.project.domain.robot.repository.RobotRepository;

import lombok.RequiredArgsConstructor;

@Service
@RequiredArgsConstructor
public class RobotServiceImpl implements RobotService {

	private final RobotRepository robotRepository;

	@Override
	@Transactional(readOnly = true)
	public boolean isRobotAvailable(String robotId) {
		if (robotId == null) {
			return false;
		}
		return robotRepository.findById(robotId)
			.map(robot -> robot.getRobotStatus() == RobotStatus.ACTIVE)
			.orElse(false);
	}

	@Override
	@Transactional(readOnly = true)
	public RobotHomeContext getHomeContext(String robotId) {
		if (robotId == null) {
			return new RobotHomeContext(null, null, false);
		}

		return robotRepository.findById(robotId)
			.map(robot -> new RobotHomeContext(
				robot.getRobotId(),
				robot.getRobotStatus().name(),
				robot.getRobotStatus() == RobotStatus.ACTIVE
			))
			.orElse(new RobotHomeContext(robotId, null, false));
	}
}
