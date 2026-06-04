package com.armi.project.domain.tablet.quickaction;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import com.armi.project.domain.tablet.dto.request.QuickPutBackItemCode;

class QuickPutBackItemSpecTest {

	@ParameterizedTest
	@CsvSource({
		"CELL_PHONE,cell_phone",
		"REMOTE_CONTROL,remote_control",
		"CUP,cup",
		"TISSUE,tissue",
		"COMB,comb",
		"DRINKS,drinks",
		"BOTTLES,bottles",
		"ORANGES,oranges"
	})
	void from_mapsItemCodeToTargetItem(QuickPutBackItemCode itemCode, String expectedTargetItem) {
		QuickPutBackItemSpec spec = QuickPutBackItemSpec.from(itemCode);

		assertThat(spec.itemCode()).isEqualTo(itemCode);
		assertThat(spec.targetItem()).isEqualTo(expectedTargetItem);
		assertThat(QuickPutBackPolicy.userText(spec)).isEqualTo("PUT_BACK " + itemCode.name());
		assertThat(QuickPutBackPolicy.aiResponseText(spec)).isEqualTo("PUT_BACK " + itemCode.name() + " accepted.");
	}
}
