package com.armi.project.controlpc.store;

import java.util.Optional;

import com.armi.project.controlpc.dto.ControlRequestMapEntry;

public interface ControlRequestMapStore {

	void save(ControlRequestMapEntry entry);

	Optional<ControlRequestMapEntry> findByControlRequestId(String controlRequestId);
}
