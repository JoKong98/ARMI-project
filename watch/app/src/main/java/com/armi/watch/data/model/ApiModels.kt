package com.armi.watch.data.model

data class ApiResponse<T>(
    val success: Boolean,
    val data: T?,
)

data class LoginRequest(
    val loginId: String,
    val password: String,
)

data class LoginResponse(
    val tokenType: String,
    val accessToken: String,
    val expiresIn: Long,
    val refreshToken: String?,
    val refreshExpiresIn: Long?,
    val staff: StaffDto,
)

data class StaffDto(
    val staffId: Long,
    val loginId: String,
    val name: String,
)

data class NurseCallListResponse(
    val summary: NurseCallSummary,
    val items: List<NurseCallItem>,
)

data class NurseCallSummary(
    val all: Long,
    val pending: Long,
    val inProgress: Long,
    val resolved: Long,
)

data class NurseCallItem(
    val nurseCallId: Long,
    val missionId: Long?,
    val patientId: Long,
    val patientName: String,
    val patientAge: Int?,
    val patientSex: String?,
    val bedStationId: Long?,
    val roomCode: String?,
    val bedNumber: String?,
    // TODO: Backend NurseCallListResponse currently doesn't expose requestText in the local DTO.
    val requestText: String?,
    val priority: String,
    val nurseCallStatus: String,
    val createdAt: String,
    val resolvedAt: String?,
)

data class NurseCallStatusUpdateRequest(
    val nurseCallStatus: String,
)

data class NurseCallStatusUpdateResponse(
    val nurseCallId: Long,
    val nurseCallStatus: String,
    val resolvedBy: Long?,
    val resolvedAt: String?,
)

data class WatchTokenRegisterRequest(
    val deviceType: String,
    val fcmToken: String,
)

data class WatchTokenRegisterResponse(
    val deviceType: String,
    val registered: Boolean,
)

data class ApiErrorResponse(
    val status: Int?,
    val code: String?,
    val message: String?,
    val path: String?,
    val timestamp: String?,
    val fieldErrors: List<ApiFieldError> = emptyList(),
)

data class ApiFieldError(
    val field: String,
    val reason: String,
)
