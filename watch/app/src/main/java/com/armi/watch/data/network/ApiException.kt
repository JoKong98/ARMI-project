package com.armi.watch.data.network

import com.armi.watch.data.model.ApiErrorResponse
import com.google.gson.Gson
import java.io.IOException
import retrofit2.HttpException

class ApiException(
    val statusCode: Int? = null,
    val code: String? = null,
    override val message: String,
    val path: String? = null,
) : IOException(message)

fun Throwable.toUserMessage(): String {
    val exception = this as? ApiException
    return when (exception?.statusCode) {
        401 -> "로그인 정보가 만료되었습니다."
        403 -> "의료진 권한이 없습니다."
        404 -> "호출 정보를 찾을 수 없습니다."
        409 -> "이미 처리되었거나 변경할 수 없는 상태입니다."
        else -> when (this) {
            is ApiException -> message
            is IOException -> "서버에 연결할 수 없습니다."
            else -> "알 수 없는 오류가 발생했습니다."
        }
    }
}

fun Throwable.isUnauthorized(): Boolean {
    return (this as? ApiException)?.statusCode == 401
}

fun Throwable.isConflict(): Boolean {
    return (this as? ApiException)?.statusCode == 409
}

fun HttpException.toApiException(gson: Gson): ApiException {
    val parsed = runCatching {
        response()?.errorBody()?.charStream()?.use { reader ->
            gson.fromJson(reader, ApiErrorResponse::class.java)
        }
    }.getOrNull()

    return ApiException(
        statusCode = parsed?.status ?: code(),
        code = parsed?.code,
        message = parsed?.message ?: message(),
        path = parsed?.path,
    )
}
