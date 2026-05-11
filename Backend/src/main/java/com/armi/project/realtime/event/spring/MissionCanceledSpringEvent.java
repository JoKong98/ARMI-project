package com.armi.project.realtime.event.spring;

import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.event.TabletEvent;

public record MissionCanceledSpringEvent(Long missionId, String tabletId, MissionEvent missionEvent, TabletEvent tabletEvent) {
}
