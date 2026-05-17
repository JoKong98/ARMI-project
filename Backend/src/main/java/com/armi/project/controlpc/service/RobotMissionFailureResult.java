package com.armi.project.controlpc.service;

public record RobotMissionFailureResult(
	Long missionId,
	boolean transitionApplied,
	boolean alreadyTerminal,
	boolean dbFailed,
	SideEffectResults sideEffectResults
) {

	public static RobotMissionFailureResult noTarget() {
		return new RobotMissionFailureResult(null, false, false, false, SideEffectResults.skipped());
	}

	public static RobotMissionFailureResult alreadyTerminal(Long missionId) {
		return new RobotMissionFailureResult(missionId, false, true, false, SideEffectResults.skipped());
	}

	public static RobotMissionFailureResult noOp(Long missionId) {
		return new RobotMissionFailureResult(missionId, false, false, false, SideEffectResults.skipped());
	}

	public record SideEffectResults(
		boolean missionRuntimeUpdated,
		boolean tabletRuntimeCleaned,
		boolean robotRuntimeUpdated,
		boolean missionWebSocketPublished,
		boolean tabletWebSocketPublished,
		boolean staffRobotWebSocketPublished
	) {

		static SideEffectResults skipped() {
			return new SideEffectResults(false, false, false, false, false, false);
		}
	}
}
