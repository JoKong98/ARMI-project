package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
import android.util.Log
import org.json.JSONObject
import java.io.File

/**
 * 발화자 등록 프로파일을 로컬 파일시스템에 저장/조회/삭제한다.
 *
 * 저장 경로: context.filesDir/voice_profiles/patient_{patientId}.json
 * 현 단계(stub)에서는 실제 음성 임베딩 없이 존재 여부만 관리한다.
 */
internal class VoiceProfileStore(private val context: Context) {

    companion object {
        private const val TAG = "VoiceProfileStore"
        private const val PROFILES_DIR = "voice_profiles"
    }

    /** 지정 환자의 프로파일이 존재하는지 확인한다. (stub 포함) */
    fun hasProfile(patientId: String): Boolean {
        val exists = getProfileFile(patientId).exists()
        Log.d(TAG, "hasProfile patientId=$patientId exists=$exists")
        return exists
    }

    /**
     * 실제 임베딩 기반 프로파일이 존재하는지 확인한다.
     *
     * stub 프로파일(mode="native_capture_stub")은 false를 반환한다.
     * 파일이 없거나 파싱 실패 시 false 반환.
     */
    fun hasEmbeddingProfile(patientId: String): Boolean {
        val file = getProfileFile(patientId)
        if (!file.exists()) return false
        return try {
            val json = JSONObject(file.readText())
            val hasEmbedding = json.optString("mode") == "native_embedding" && json.has("embedding")
            Log.d(TAG, "hasEmbeddingProfile patientId=$patientId result=$hasEmbedding")
            hasEmbedding
        } catch (e: Exception) {
            Log.e(TAG, "hasEmbeddingProfile parse error patientId=$patientId: $e")
            false
        }
    }

    /**
     * 더미 stub 프로파일을 저장한다.
     * 실제 임베딩 모델 연동 전까지 사용하는 플레이스홀더.
     *
     * @param sampleCount 녹음 샘플 수 (0 = 정보 없음)
     * @param durationMs  녹음 길이 ms (0 = 정보 없음)
     * @param rms         RMS 에너지 (0 = 정보 없음)
     */
    fun saveStubProfile(
        patientId: String,
        sampleCount: Int = 0,
        durationMs: Long = 0L,
        rms: Float = 0f,
    ): Boolean {
        return try {
            val dir = getProfilesDir()
            if (!dir.exists()) dir.mkdirs()

            val json = JSONObject().apply {
                put("patientId", patientId)
                put("mode", "native_capture_stub")
                put("modelName", "pending_speaker_embedding_model")
                put("threshold", 0.60)
                put("embeddingDim", 0)
                put("enrollmentSampleCount", 1)
                put("sampleCount", sampleCount)
                put("durationMs", durationMs)
                put("rms", rms.toDouble())
                put("createdAt", System.currentTimeMillis())
            }

            val file = getProfileFile(patientId)
            file.writeText(json.toString())
            Log.d(TAG, "saveStubProfile patientId=$patientId sampleCount=$sampleCount durationMs=$durationMs rms=${"%.4f".format(rms)} path=${file.absolutePath}")
            true
        } catch (e: Exception) {
            Log.e(TAG, "saveStubProfile failed patientId=$patientId error=$e")
            false
        }
    }

    /**
     * 실제 임베딩 프로파일을 저장한다.
     *
     * 임베딩은 JSON 배열로 직렬화하여 프로파일 파일에 함께 저장한다.
     * 기존 stub 프로파일이 있으면 덮어쓴다.
     */
    fun saveEmbeddingProfile(
        patientId: String,
        embedding: FloatArray,
        sampleCount: Int = 0,
        durationMs: Long = 0L,
        rms: Float = 0f,
    ): Boolean {
        return try {
            val dir = getProfilesDir()
            if (!dir.exists()) dir.mkdirs()

            val embArray = org.json.JSONArray()
            for (v in embedding) embArray.put(v.toDouble())

            val json = JSONObject().apply {
                put("patientId", patientId)
                put("mode", "native_embedding")
                put("embeddingDim", embedding.size)
                put("embedding", embArray)
                put("threshold", 0.60)
                put("sampleCount", sampleCount)
                put("durationMs", durationMs)
                put("rms", rms.toDouble())
                put("createdAt", System.currentTimeMillis())
            }

            val file = getProfileFile(patientId)
            file.writeText(json.toString())
            Log.d(TAG, "saveEmbeddingProfile patientId=$patientId embeddingDim=${embedding.size} path=${file.absolutePath}")
            true
        } catch (e: Exception) {
            Log.e(TAG, "saveEmbeddingProfile failed patientId=$patientId error=$e")
            false
        }
    }

    /**
     * 저장된 임베딩 벡터를 로드한다.
     * @return 임베딩 FloatArray, 프로파일 없거나 파싱 실패 시 null
     */
    fun loadEmbedding(patientId: String): FloatArray? {
        val file = getProfileFile(patientId)
        if (!file.exists()) {
            Log.d(TAG, "loadEmbedding patientId=$patientId not found")
            return null
        }
        return try {
            val json = JSONObject(file.readText())
            val embArray = json.optJSONArray("embedding") ?: run {
                Log.w(TAG, "loadEmbedding patientId=$patientId no embedding array (stub profile?)")
                return null
            }
            FloatArray(embArray.length()) { embArray.getDouble(it).toFloat() }
        } catch (e: Exception) {
            Log.e(TAG, "loadEmbedding failed patientId=$patientId error=$e")
            null
        }
    }

    /**
     * 프로파일 메타데이터(임베딩 제외)를 반환한다.
     * @return 메타데이터 Map, 프로파일 없거나 파싱 실패 시 null
     */
    fun getProfileMetadata(patientId: String): Map<String, Any?>? {
        val file = getProfileFile(patientId)
        if (!file.exists()) return null
        return try {
            val json = JSONObject(file.readText())
            mapOf(
                "mode" to json.optString("mode"),
                "embeddingDim" to json.optInt("embeddingDim"),
                "sampleCount" to json.optInt("sampleCount"),
                "durationMs" to json.optLong("durationMs"),
                "rms" to json.optDouble("rms"),
                "threshold" to json.optDouble("threshold"),
                "createdAt" to json.optLong("createdAt"),
            )
        } catch (e: Exception) {
            Log.e(TAG, "getProfileMetadata failed patientId=$patientId error=$e")
            null
        }
    }

    /** 지정 환자의 프로파일 파일을 삭제한다. */
    fun deleteProfile(patientId: String) {
        val file = getProfileFile(patientId)
        if (file.exists()) {
            file.delete()
            Log.d(TAG, "deleteProfile patientId=$patientId deleted")
        } else {
            Log.d(TAG, "deleteProfile patientId=$patientId not found (no-op)")
        }
    }

    // ── Private ────────────────────────────────────────────────────

    internal fun getProfileFile(patientId: String): File =
        File(getProfilesDir(), "patient_$patientId.json")

    internal fun getProfilesDir(): File =
        File(context.filesDir, PROFILES_DIR)
}
