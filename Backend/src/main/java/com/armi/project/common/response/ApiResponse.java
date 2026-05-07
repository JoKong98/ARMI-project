package com.armi.project.common.response;

import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Getter
@NoArgsConstructor(access = AccessLevel.PRIVATE)
public class ApiResponse<T> {

	private boolean success;
	private T data;

	private ApiResponse(boolean success, T data) {
		this.success = success;
		this.data = data;
	}

	public static <T> ApiResponse<T> success(T data) {
		return new ApiResponse<>(true, data);
	}

	public static <T> ApiResponse<T> success() {
		return new ApiResponse<>(true, null);
	}
}
