package com.armi.project.controlpc.service;

record MissionPublishResult(
	boolean missionPublished,
	boolean tabletPublished,
	boolean success,
	boolean cleanupRequired,
	String reason
) {

	static MissionPublishResult of(
		boolean missionPublished,
		boolean tabletPublished,
		boolean cleanupRequired,
		String reason
	) {
		return new MissionPublishResult(
			missionPublished,
			tabletPublished,
			missionPublished && tabletPublished,
			cleanupRequired,
			reason
		);
	}
}
