package com.armi.project.common.runtime.store;

import java.util.Optional;

import com.armi.project.common.runtime.model.NurseCallRuntimeState;
import com.armi.project.common.runtime.model.UpdateNurseCallRuntimeStateCommand;

public interface NurseCallRuntimeStateStore {

    Optional<NurseCallRuntimeState> findByNurseCallId(Long nurseCallId);

    void update(UpdateNurseCallRuntimeStateCommand command);
}
