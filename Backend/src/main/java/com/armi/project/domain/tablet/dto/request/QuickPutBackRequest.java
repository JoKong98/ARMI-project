package com.armi.project.domain.tablet.dto.request;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotNull;

@Schema(
	name = "QuickPutBackRequest",
	description = "Quick button request for returning an item to its origin",
	example = """
		{
		  "itemCode": "CELL_PHONE",
		  "reason": "quick button"
		}
		"""
)
public record QuickPutBackRequest(
	@NotNull
	@Schema(description = "Quick button item code", example = "CELL_PHONE")
	QuickPutBackItemCode itemCode,

	@Schema(description = "Optional request reason for logging/audit", example = "quick button")
	String reason
) {
}
