package com.armi.project.domain.tablet.quickaction;

import java.util.EnumMap;
import java.util.Map;

import com.armi.project.domain.tablet.dto.request.QuickPutBackItemCode;

public record QuickPutBackItemSpec(
	QuickPutBackItemCode itemCode,
	String targetItem
) {

	private static final Map<QuickPutBackItemCode, QuickPutBackItemSpec> SPECS =
		new EnumMap<>(QuickPutBackItemCode.class);

	static {
		register(QuickPutBackItemCode.CELL_PHONE, "cell_phone");
		register(QuickPutBackItemCode.REMOTE_CONTROL, "remote_control");
		register(QuickPutBackItemCode.CUP, "cup");
		register(QuickPutBackItemCode.TISSUE, "tissue");
		register(QuickPutBackItemCode.COMB, "comb");
		register(QuickPutBackItemCode.DRINKS, "drinks");
		register(QuickPutBackItemCode.BOTTLES, "bottles");
		register(QuickPutBackItemCode.ORANGES, "oranges");
	}

	public static QuickPutBackItemSpec from(QuickPutBackItemCode itemCode) {
		QuickPutBackItemSpec spec = SPECS.get(itemCode);
		if (spec == null) {
			throw new IllegalArgumentException("Unsupported quick put-back itemCode: " + itemCode);
		}
		return spec;
	}

	private static void register(QuickPutBackItemCode itemCode, String targetItem) {
		SPECS.put(itemCode, new QuickPutBackItemSpec(itemCode, targetItem));
	}
}
