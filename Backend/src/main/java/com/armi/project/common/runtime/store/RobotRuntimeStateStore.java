package com.armi.project.common.runtime.store;

import java.util.Optional;

import com.armi.project.common.runtime.model.RobotRuntimeState;
import com.armi.project.common.runtime.model.UpdateRobotRuntimeStateCommand;

public interface RobotRuntimeStateStore {

	Optional<RobotRuntimeState> findByRobotId(String robotId);

	void update(UpdateRobotRuntimeStateCommand command);
}
