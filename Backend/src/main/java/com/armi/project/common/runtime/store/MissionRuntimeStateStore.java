package com.armi.project.common.runtime.store;

import java.util.Optional;

import com.armi.project.common.runtime.model.MissionRuntimeState;
import com.armi.project.common.runtime.model.UpdateMissionRuntimeStateCommand;

public interface MissionRuntimeStateStore {

    Optional<MissionRuntimeState> findByMissionId(Long missionId);

    void update(UpdateMissionRuntimeStateCommand command);
}
