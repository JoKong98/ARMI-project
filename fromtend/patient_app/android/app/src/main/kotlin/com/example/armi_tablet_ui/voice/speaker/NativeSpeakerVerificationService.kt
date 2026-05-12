package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
import android.util.Log

/**
 * 발화자 검증 서비스 (1단계 stub).
 *
 * 실제 음성 임베딩 모델 없이 프로파일 존재 여부만으로 등록/검증을 수행한다.
 * 추후 ONNX 모델 연동 시 이 클래스의 구현을 교체한다.
 */
internal class NativeSpeakerVerificationService(context: Context) {

    companion object {
        private const val TAG = "NativeSpeakerVerSvc"
    }

    private val store = VoiceProfileStore(context)
    private var initialized = false
    private var currentPatientId: String? = null

    // ── 초기화 / 상태 ──────────────────────────────────────────────

    /**
     * 서비스를 초기화한다.
     * @return 항상 true (stub 단계에서는 실패 없음)
     */
    fun initialize(patientId: String): Boolean {
        currentPatientId = patientId
        initialized = true
        Log.d(TAG, "initialize patientId=$patientId")
        return true
    }

    fun isInitialized(): Boolean = initialized

    fun hasProfile(): Boolean {
        val id = currentPatientId ?: return false
        return store.hasProfile(id)
    }

    fun clearProfile() {
        val id = currentPatientId ?: run {
            Log.w(TAG, "clearProfile: no patientId set")
            return
        }
        store.deleteProfile(id)
        Log.d(TAG, "clearProfile patientId=$id")
    }

    /** 현재 상태 정보를 Map으로 반환한다 (Flutter 전달용). */
    fun getStatus(): Map<String, Any?> = mapOf(
        "initialized" to initialized,
        "patientId" to currentPatientId,
        "hasProfile" to hasProfile(),
        "mode" to "native_stub",
    )

    // ── 등록 / 검증 ───────────────────────────────────────────────

    /**
     * Stub 등록: 더미 프로파일 파일을 저장한다.
     * 실제 음성 데이터 없이 호출 성공 여부만 기록한다.
     */
    fun enrollStub(): NativeVerificationResult {
        val id = requirePatientId()
        store.saveStubProfile(id)
        Log.d(TAG, "enrollStub patientId=$id")
        return NativeVerificationResult(
            accepted = true,
            score = 1.0,
            threshold = 0.60,
            reason = "stub_enrolled",
        )
    }

    /**
     * Stub 검증: 프로파일이 있으면 accepted=true, 없으면 false.
     */
    fun verifyStub(): NativeVerificationResult {
        val id = requirePatientId()
        val has = store.hasProfile(id)
        Log.d(TAG, "verifyStub patientId=$id hasProfile=$has")
        return if (has) {
            NativeVerificationResult(
                accepted = true,
                score = 1.0,
                threshold = 0.60,
                reason = "stub_profile_exists",
            )
        } else {
            NativeVerificationResult(
                accepted = false,
                score = 0.0,
                threshold = 0.60,
                reason = "stub_no_profile",
            )
        }
    }

    // ── Private ────────────────────────────────────────────────────

    private fun requirePatientId(): String =
        currentPatientId ?: throw IllegalStateException("patientId not set — call initialize() first")
}

/** 검증 결과 DTO */
data class NativeVerificationResult(
    val accepted: Boolean,
    val score: Double,
    val threshold: Double,
    val reason: String? = null,
)
