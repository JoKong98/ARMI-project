package com.armi.project.realtime.publisher;

import com.armi.project.realtime.event.InquiryEvent;
import com.armi.project.realtime.event.MissionEvent;
import com.armi.project.realtime.event.NurseCallEvent;
import com.armi.project.realtime.event.TabletEvent;

public interface RealtimePublisher {

	void publishToTablet(String tabletId, TabletEvent event);

	void publishToMission(Long missionId, MissionEvent event);

	void publishNurseCallEvent(NurseCallEvent event);

	void publishInquiryEvent(InquiryEvent event);
}
