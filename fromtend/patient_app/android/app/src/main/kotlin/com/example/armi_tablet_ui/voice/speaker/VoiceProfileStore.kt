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

    /** 지정 환자의 프로파일이 존재하는지 확인한다. */
    fun hasProfile(patientId: String): Boolean {
        val exists = getProfileFile(patientId).exists()
        Log.d(TAG, "hasProfile patientId=$patientId exists=$exists")
        return exists
    }

    /**
     * 더미 stub 프로파일을 저장한다.
     * 실제 임베딩 모델 연동 전까지 사용하는 플레이스홀더.
     */
    fun saveStubProfile(patientId: String) {
        val dir = getProfilesDir()
        if (!dir.exists()) dir.mkdirs()

        val json = JSONObject().apply {
            put("patientId", patientId)
            put("mode", "native_stub")
            put("modelName", "pending_speaker_embedding_model")
            put("threshold", 0.60)
            put("embeddingDim", 0)
            put("enrollmentSampleCount", 0)
            put("createdAt", System.currentTimeMillis())
        }

        val file = getProfileFile(patientId)
        file.writeText(json.toString())
        Log.d(TAG, "saveStubProfile patientId=$patientId path=${file.absolutePath}")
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
