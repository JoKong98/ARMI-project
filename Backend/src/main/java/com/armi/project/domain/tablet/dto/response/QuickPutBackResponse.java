package com.armi.project.domain.tablet.dto.response;

import java.time.OffsetDateTime;

import com.armi.project.domain.tablet.dto.request.QuickPutBackItemCode;

import io.swagger.v3.oas.annotations.media.Schema;

@Schema(
	name = "QuickPutBackResponse",
	description = "Quick put-back command acceptance response",
	example = """
		{
		  "missionId": 103,
		  "requestId": 701,
		  "chatMessageId": 11001,
		  "robotId": "ROB-001",
		  "itemCode": "CELL_PHONE",
		  "targetItem": "cell_phone",
		  "missionStatus": "IN_PROGRESS",
		  "taskStatus": "RECEIVED",
		  "controlRequestId": "ctrl-2f8a9c7e",
		  "acceptedAt": "2026-05-18T21:30:00+09:00"
		}
		"""
)
public record QuickPutBackResponse(
	@Schema(description = "Created mission ID", example = "103")
	Long missionId,

	@Schema(description = "Created request ID", example = "701")
	Long requestId,

	@Schema(description = "Created chat message ID", example = "11001")
	Long chatMessageId,

	@Schema(description = "Target robot ID used as Control PC selected robot ID", example = "ROB-001")
	String robotId,

	@Schema(description = "Requested quick button item code", example = "CELL_PHONE")
	QuickPutBackItemCode itemCode,

	@Schema(description = "Control PC target_item value", example = "cell_phone")
	String targetItem,

	@Schema(description = "Backend mission status", example = "IN_PROGRESS")
	String missionStatus,

	@Schema(description = "Control PC task status", example = "RECEIVED")
	String taskStatus,

	@Schema(description = "Control PC SubmitTask correlation ID", example = "ctrl-2f8a9c7e")
	String controlRequestId,

	@Schema(description = "Command accepted timestamp", example = "2026-05-18T21:30:00+09:00")
	OffsetDateTime acceptedAt
) {
}
