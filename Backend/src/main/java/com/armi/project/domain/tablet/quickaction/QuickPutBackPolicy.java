package com.armi.project.domain.tablet.quickaction;

public final class QuickPutBackPolicy {

	public static final String ACTION_CODE = "PUT_BACK";
	public static final int TIMEOUT_MS = 120_000;
	public static final int TIMEOUT_SEC = 120;
	public static final int MAX_RETRIES = 0;

	private QuickPutBackPolicy() {
	}

	public static String userText(QuickPutBackItemSpec itemSpec) {
		return ACTION_CODE + " " + itemSpec.itemCode().name();
	}

	public static String aiResponseText(QuickPutBackItemSpec itemSpec) {
		return userText(itemSpec) + " accepted.";
	}
}
