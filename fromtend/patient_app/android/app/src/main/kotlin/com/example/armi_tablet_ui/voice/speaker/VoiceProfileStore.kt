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
            if (json.optString("mode") != "native_embedding") {
                Log.d(TAG, "hasEmbeddingProfile patientId=$patientId result=false (mode mismatch)")
                return false
            }
            // 신규 포맷("embeddings" 리스트) 또는 레거시("embedding" 단일) 모두 인정
            val multiCount = json.optJSONArray("embeddings")?.length() ?: 0
            val hasLegacySingle = json.has("embedding")
            val result = multiCount > 0 || hasLegacySingle
            Log.d(TAG, "hasEmbeddingProfile patientId=$patientId result=$result enrolledCount=$multiCount legacySingle=$hasLegacySingle")
            result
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
     * 실제 임베딩 프로파일을 저장한다 — 기존 임베딩에 새 임베딩을 누적(append)한다.
     *
     * - 신규 포맷 "embeddings"(임베딩 리스트)에 추가한다. 추가 학습할수록 누적된다.
     * - 레거시 단일 "embedding" 프로파일이 있으면 리스트로 마이그레이션 후 추가한다
     *   (기존 등록을 잃지 않음).
     * - 차원이 다른 기존 임베딩(모델 교체 등)은 자동으로 버리고 새로 시작한다.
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

            // 기존 임베딩 로드 → 차원 일치하는 것만 유지 → 새 임베딩 append (진짜 누적)
            val existing = loadEmbeddings(patientId).filter { it.size == embedding.size }
            val all = ArrayList<FloatArray>(existing.size + 1)
            all.addAll(existing)
            all.add(embedding)

            val embeddingsArray = org.json.JSONArray()
            for (emb in all) {
                val one = org.json.JSONArray()
                for (v in emb) one.put(v.toDouble())
                embeddingsArray.put(one)
            }

            val json = JSONObject().apply {
                put("patientId", patientId)
                put("mode", "native_embedding")
                put("embeddingDim", embedding.size)
                put("embeddings", embeddingsArray)
                put("enrollmentCount", all.size)
                put("threshold", 0.60)
                put("sampleCount", sampleCount)
                put("durationMs", durationMs)
                put("rms", rms.toDouble())
                put("createdAt", System.currentTimeMillis())
            }

            val file = getProfileFile(patientId)
            file.writeText(json.toString())
            Log.d(TAG, "saveEmbeddingProfile patientId=$patientId appended (prev=${existing.size} → total=${all.size}) embeddingDim=${embedding.size} path=${file.absolutePath}")
            true
        } catch (e: Exception) {
            Log.e(TAG, "saveEmbeddingProfile failed patientId=$patientId error=$e")
            false
        }
    }

    /**
     * 저장된 모든 등록 임베딩 벡터를 로드한다 (다중 세션 누적).
     *
     * - 신규 포맷: "embeddings" = [[...], [...], ...] (세션별 임베딩 리스트)
     * - 레거시 포맷: "embedding" = [...] (단일) → 길이 1 리스트로 변환
     * @return 임베딩 리스트, 프로파일 없거나 파싱 실패 시 빈 리스트
     */
    fun loadEmbeddings(patientId: String): List<FloatArray> {
        val file = getProfileFile(patientId)
        if (!file.exists()) {
            Log.d(TAG, "loadEmbeddings patientId=$patientId not found")
            return emptyList()
        }
        return try {
            val json = JSONObject(file.readText())
            val multi = json.optJSONArray("embeddings")
            if (multi != null && multi.length() > 0) {
                val list = ArrayList<FloatArray>(multi.length())
                for (i in 0 until multi.length()) {
                    val arr = multi.getJSONArray(i)
                    list.add(FloatArray(arr.length()) { arr.getDouble(it).toFloat() })
                }
                Log.d(TAG, "loadEmbeddings patientId=$patientId count=${list.size} (multi)")
                list
            } else {
                val single = json.optJSONArray("embedding")
                if (single == null) {
                    Log.w(TAG, "loadEmbeddings patientId=$patientId no embedding(s) (stub profile?)")
                    emptyList()
                } else {
                    val emb = FloatArray(single.length()) { single.getDouble(it).toFloat() }
                    Log.d(TAG, "loadEmbeddings patientId=$patientId count=1 (legacy single → 다음 등록 시 누적 마이그레이션)")
                    listOf(emb)
                }
            }
        } catch (e: Exception) {
            Log.e(TAG, "loadEmbeddings failed patientId=$patientId error=$e")
            emptyList()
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
