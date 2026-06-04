package com.armi.project.common.logging;

import java.util.List;
import java.util.regex.Pattern;

import org.springframework.stereotype.Component;

@Component
public class SensitiveLogMasker {

	private static final String MASK = "***MASKED***";
	private static final List<Pattern> QUOTED_KEY_VALUE_PATTERNS = List.of(
		Pattern.compile("(?i)(\"?(authorization|x-internal-token|jwt|refreshToken|password|passwordHash|apiKey|api_key|redisPassword|redis_password|envSecret|env_secret|token)\"?\\s*[:=]\\s*\")([^\"]*)(\")"),
		Pattern.compile("(?i)('?(authorization|x-internal-token|jwt|refreshToken|password|passwordHash|apiKey|api_key|redisPassword|redis_password|envSecret|env_secret|token)'?\\s*[:=]\\s*')([^']*)(')")
	);
	private static final List<Pattern> UNQUOTED_KEY_VALUE_PATTERNS = List.of(
		Pattern.compile("(?i)(\\b(authorization|x-internal-token|jwt|refreshToken|password|passwordHash|apiKey|api_key|redisPassword|redis_password|envSecret|env_secret|token)\\b\\s*[:=]\\s*)(?![\"'])([^,}\\s]+)")
	);
	private static final Pattern BEARER_PATTERN = Pattern.compile("(?i)Bearer\\s+[A-Za-z0-9._~+/-]+=*");
	private static final Pattern JWT_PATTERN = Pattern.compile("\\beyJ[A-Za-z0-9_-]+\\.[A-Za-z0-9_-]+\\.[A-Za-z0-9_-]+\\b");
	private static final Pattern JDBC_URL_PATTERN = Pattern.compile("jdbc:postgresql://[^\\s\",}]+");
	private static final Pattern REDIS_URL_PATTERN = Pattern.compile("redis://[^\\s\",}]+");

	public String mask(Object value) {
		if (value == null) {
			return null;
		}
		return mask(String.valueOf(value));
	}

	public String mask(String value) {
		if (value == null || value.isBlank()) {
			return value;
		}

		String masked = value;
		for (Pattern pattern : QUOTED_KEY_VALUE_PATTERNS) {
			masked = pattern.matcher(masked).replaceAll("$1" + MASK + "$4");
		}
		for (Pattern pattern : UNQUOTED_KEY_VALUE_PATTERNS) {
			masked = pattern.matcher(masked).replaceAll("$1" + MASK);
		}
		masked = BEARER_PATTERN.matcher(masked).replaceAll("Bearer " + MASK);
		masked = JWT_PATTERN.matcher(masked).replaceAll(MASK);
		masked = JDBC_URL_PATTERN.matcher(masked).replaceAll("jdbc:postgresql://" + MASK);
		masked = REDIS_URL_PATTERN.matcher(masked).replaceAll("redis://" + MASK);
		return masked;
	}
}
