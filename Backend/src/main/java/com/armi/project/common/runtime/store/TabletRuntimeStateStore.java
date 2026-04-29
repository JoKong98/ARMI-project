package com.armi.project.common.runtime.store;

import java.util.Optional;

import com.armi.project.common.runtime.model.TabletRuntimeState;
import com.armi.project.common.runtime.model.UpdateTabletRuntimeStateCommand;

public interface TabletRuntimeStateStore {

    Optional<TabletRuntimeState> findByTabletId(String tabletId);

    void update(UpdateTabletRuntimeStateCommand command);
}
