package com.armi.watch.data.network

import com.armi.watch.data.model.ApiResponse
import com.armi.watch.data.model.LoginRequest
import com.armi.watch.data.model.LoginResponse
import com.armi.watch.data.model.NurseCallListResponse
import com.armi.watch.data.model.NurseCallStatusUpdateRequest
import com.armi.watch.data.model.NurseCallStatusUpdateResponse
import com.armi.watch.data.model.WatchTokenRegisterRequest
import com.armi.watch.data.model.WatchTokenRegisterResponse
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

interface ArmiApiService {
    @POST("/api/v1/staff/auth/login")
    suspend fun login(
        @Body request: LoginRequest,
    ): ApiResponse<LoginResponse>

    @GET("/api/v1/staff/nurse-calls")
    suspend fun getNurseCalls(
        @Header("Authorization") authorization: String,
        @Query("status") status: String? = null,
        @Query("priority") priority: String? = null,
        @Query("patientId") patientId: Long? = null,
    ): ApiResponse<NurseCallListResponse>

    @PATCH("/api/v1/staff/nurse-calls/{nurseCallId}/status")
    suspend fun updateNurseCallStatus(
        @Header("Authorization") authorization: String,
        @Path("nurseCallId") nurseCallId: Long,
        @Body request: NurseCallStatusUpdateRequest,
    ): ApiResponse<NurseCallStatusUpdateResponse>

    @POST("/api/v1/staff/devices/watch-token")
    suspend fun registerWatchToken(
        @Header("Authorization") authorization: String,
        @Body request: WatchTokenRegisterRequest,
    ): ApiResponse<WatchTokenRegisterResponse>
}
