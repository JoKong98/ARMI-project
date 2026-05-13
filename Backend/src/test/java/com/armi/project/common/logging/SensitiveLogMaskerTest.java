package com.armi.project.common.logging;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class SensitiveLogMaskerTest {

	private final SensitiveLogMasker masker = new SensitiveLogMasker();

	@Test
	@DisplayName("secret-like keys and tokens are masked")
	void mask_sensitiveValues() {
		String masked = masker.mask("""
			{
			  "Authorization": "Bearer abc.def.ghi",
			  "X-Internal-Token": "internal-secret",
			  "refreshToken": "refresh-secret",
			  "password": "plain-password",
			  "passwordHash": "hash",
			  "apiKey": "api-key",
			  "dbUrl": "jdbc:postgresql://user:pass@postgres:5432/armi",
			  "redis": "redis://:secret@redis:6379"
			}
			""");

		assertThat(masked).contains("***MASKED***");
		assertThat(masked).doesNotContain("internal-secret");
		assertThat(masked).doesNotContain("refresh-secret");
		assertThat(masked).doesNotContain("plain-password");
		assertThat(masked).doesNotContain("api-key");
		assertThat(masked).doesNotContain("user:pass@postgres");
		assertThat(masked).doesNotContain(":secret@redis");
	}
}
