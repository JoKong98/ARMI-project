package com.armi.watch.data

import android.content.Context
import android.util.Log
import com.armi.watch.data.model.ApiResponse
import com.armi.watch.data.model.LoginRequest
import com.armi.watch.data.model.LoginResponse
import com.armi.watch.data.model.NurseCallListResponse
import com.armi.watch.data.model.NurseCallStatusUpdateRequest
import com.armi.watch.data.model.NurseCallStatusUpdateResponse
import com.armi.watch.data.model.WatchTokenRegisterRequest
import com.armi.watch.data.network.ApiException
import com.armi.watch.data.network.ArmiApiConfig
import com.armi.watch.data.network.ArmiApiService
import com.armi.watch.data.network.toApiException
import com.google.gson.Gson
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.io.IOException
import java.util.concurrent.TimeUnit

class ArmiRepository private constructor(
    context: Context,
    private val apiService: ArmiApiService,
    private val gson: Gson,
) {
    private val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    suspend fun login(loginId: String, password: String): LoginResponse = withContext(Dispatchers.IO) {
        Log.d(TAG_AUTH, "login requested for $loginId")
        val response = executeApiCall {
            apiService.login(LoginRequest(loginId = loginId, password = password))
        }

        saveToken(response.tokenType, response.accessToken)
        saveStaffId(response.staff.staffId)
        Log.d(TAG_AUTH, "login succeeded for ${response.staff.loginId}")
        response
    }

    suspend fun getPendingCalls(): NurseCallListResponse = getNurseCalls(status = "PENDING")

    suspend fun getInProgressCalls(): NurseCallListResponse = getNurseCalls(status = "IN_PROGRESS")

    suspend fun updateCallStatus(
        nurseCallId: Long,
        status: String,
    ): NurseCallStatusUpdateResponse = withContext(Dispatchers.IO) {
        Log.d(TAG_CALL, "updating nurseCallId=$nurseCallId to $status")
        executeApiCall {
            apiService.updateNurseCallStatus(
                authorization = authorizationHeader(),
                nurseCallId = nurseCallId,
                request = NurseCallStatusUpdateRequest(nurseCallStatus = status),
            )
        }
    }

    suspend fun registerWatchFcmToken(token: String) = withContext(Dispatchers.IO) {
        Log.d(TAG_PUSH, "FCM token ready for registration: length=${token.length}")
        if (!hasSavedToken()) {
            Log.d(TAG_PUSH, "Skipping token registration because staff access token is missing")
            return@withContext
        }
        if (isSameRegisteredWatchToken(token)) {
            Log.d(TAG_PUSH, "Skipping token registration because token is unchanged for current staff")
            return@withContext
        }

        executeApiCall {
            apiService.registerWatchToken(
                authorization = authorizationHeader(),
                request = WatchTokenRegisterRequest(
                    deviceType = DEVICE_TYPE_GALAXY_WATCH,
                    fcmToken = token,
                ),
            )
        }
        saveRegisteredWatchToken(token)
        Log.d(TAG_PUSH, "FCM token registered successfully")
    }

    fun hasSavedToken(): Boolean = accessToken().isNotBlank()

    fun clearSession() {
        prefs.edit()
            .remove(KEY_TOKEN_TYPE)
            .remove(KEY_ACCESS_TOKEN)
            .remove(KEY_STAFF_ID)
            .apply()
        Log.d(TAG_AUTH, "saved session cleared")
    }

    private suspend fun getNurseCalls(status: String): NurseCallListResponse = withContext(Dispatchers.IO) {
        Log.d(TAG_CALL, "loading nurse calls for status=$status")
        executeApiCall {
            apiService.getNurseCalls(
                authorization = authorizationHeader(),
                status = status,
            )
        }
    }

    private fun authorizationHeader(): String {
        val token = accessToken()
        if (token.isBlank()) {
            throw ApiException(statusCode = 401, message = "로그인 정보가 만료되었습니다.")
        }
        val tokenType = prefs.getString(KEY_TOKEN_TYPE, "Bearer").orEmpty().ifBlank { "Bearer" }
        return "$tokenType $token"
    }

    private fun accessToken(): String {
        return prefs.getString(KEY_ACCESS_TOKEN, "").orEmpty()
    }

    private fun saveToken(tokenType: String, accessToken: String) {
        prefs.edit()
            .putString(KEY_TOKEN_TYPE, tokenType)
            .putString(KEY_ACCESS_TOKEN, accessToken)
            .apply()
    }

    private fun saveStaffId(staffId: Long) {
        prefs.edit()
            .putLong(KEY_STAFF_ID, staffId)
            .apply()
    }

    private fun currentStaffId(): Long? {
        return if (prefs.contains(KEY_STAFF_ID)) {
            prefs.getLong(KEY_STAFF_ID, -1L).takeIf { it > 0L }
        } else {
            null
        }
    }

    private fun isSameRegisteredWatchToken(token: String): Boolean {
        val currentStaffId = currentStaffId() ?: return false
        val registeredToken = prefs.getString(KEY_LAST_REGISTERED_WATCH_TOKEN, null)
        val registeredStaffId = if (prefs.contains(KEY_LAST_REGISTERED_WATCH_STAFF_ID)) {
            prefs.getLong(KEY_LAST_REGISTERED_WATCH_STAFF_ID, -1L).takeIf { it > 0L }
        } else {
            null
        }

        return registeredToken == token && registeredStaffId == currentStaffId
    }

    private fun saveRegisteredWatchToken(token: String) {
        val currentStaffId = currentStaffId() ?: return
        prefs.edit()
            .putString(KEY_LAST_REGISTERED_WATCH_TOKEN, token)
            .putLong(KEY_LAST_REGISTERED_WATCH_STAFF_ID, currentStaffId)
            .apply()
    }

    private suspend fun <T> executeApiCall(block: suspend () -> ApiResponse<T>): T {
        return try {
            val response = block()
            if (!response.success) {
                throw ApiException(message = "서버 요청이 실패했습니다.")
            }

            response.data ?: throw ApiException(message = "서버 응답이 비어 있습니다.")
        } catch (exception: HttpException) {
            throw exception.toApiException(gson)
        } catch (exception: IOException) {
            if (exception is ApiException) {
                throw exception
            }
            throw ApiException(message = "서버에 연결할 수 없습니다.")
        }
    }

    companion object {
        private const val PREFS_NAME = "armi_watch_prefs"
        private const val KEY_TOKEN_TYPE = "token_type"
        private const val KEY_ACCESS_TOKEN = "access_token"
        private const val KEY_STAFF_ID = "staff_id"
        private const val KEY_LAST_REGISTERED_WATCH_TOKEN = "last_registered_watch_token"
        private const val KEY_LAST_REGISTERED_WATCH_STAFF_ID = "last_registered_watch_staff_id"
        private const val TAG_API = "ARMI_WATCH_API"
        private const val TAG_AUTH = "ARMI_WATCH_AUTH"
        private const val TAG_CALL = "ARMI_WATCH_CALL"
        private const val TAG_PUSH = "ARMI_WATCH_PUSH"
        private const val DEVICE_TYPE_GALAXY_WATCH = "GALAXY_WATCH"

        fun create(context: Context): ArmiRepository {
            val gson = Gson()
            val loggingInterceptor = HttpLoggingInterceptor { message ->
                Log.d(TAG_API, message)
            }.apply {
                level = HttpLoggingInterceptor.Level.BODY
            }

            val client = OkHttpClient.Builder()
                .connectTimeout(15, TimeUnit.SECONDS)
                .readTimeout(15, TimeUnit.SECONDS)
                .writeTimeout(15, TimeUnit.SECONDS)
                .addInterceptor(loggingInterceptor)
                .build()

            val retrofit = Retrofit.Builder()
                .baseUrl(ArmiApiConfig.BASE_URL)
                .client(client)
                .addConverterFactory(GsonConverterFactory.create(gson))
                .build()

            return ArmiRepository(
                context = context.applicationContext,
                apiService = retrofit.create(ArmiApiService::class.java),
                gson = gson,
            )
        }
    }
}
