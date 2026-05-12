package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
import android.util.Log

/**
 * 발화자 검증 서비스 (2단계: 모델 asset 관리 추가).
 *
 * - initialize(): patientId 설정 후 모델 복사를 백그라운드 스레드에서 시작. 즉시 true 반환.
 * - enrollStub / verifyStub: 1단계 stub 동작 유지 (프로파일 존재 여부 기반).
 * - getStatus(): 모델 복사 상태 포함.
 *
 * 다음 단계에서 추가할 것:
 * TODO: 실제 ONNX embedding extractor 생성 (ModelCopyState.READY 후)
 */
internal class NativeSpeakerVerificationService(private val context: Context) {

    enum class ModelCopyState { IDLE, COPYING, READY, FAILED }

    companion object {
        private const val TAG = "NativeSpeakerVerSvc"
    }

    private val store = VoiceProfileStore(context)
    private val modelManager = NativeModelAssetManager(context)

    private var initialized = false
    private var currentPatientId: String? = null

    @Volatile private var modelCopyState = ModelCopyState.IDLE
    @Volatile private var modelCopyError: String? = null

    // ── 초기화 / 상태 ──────────────────────────────────────────────

    /**
     * 서비스를 초기화한다.
     * 모델 복사를 백그라운드 스레드에서 비동기 시작하고 즉시 true를 반환한다.
     */
    fun initialize(patientId: String): Boolean {
        currentPatientId = patientId
        initialized = true
        Log.d(TAG, "initialize patientId=$patientId")

        if (modelCopyState == ModelCopyState.IDLE || modelCopyState == ModelCopyState.FAILED) {
            startModelCopyAsync()
        }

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
    fun getStatus(): Map<String, Any?> {
        val mode = if (modelCopyState == ModelCopyState.READY) {
            "native_model_ready_stub"
        } else {
            "native_stub"
        }
        val base: Map<String, Any?> = mapOf(
            "initialized" to initialized,
            "patientId" to currentPatientId,
            "hasProfile" to hasProfile(),
            "mode" to mode,
            "threshold" to 0.60,
            "modelCopyState" to modelCopyState.name.lowercase(),
            "modelCopyError" to modelCopyError,
        )
        return base + modelManager.getModelStatus()
    }

    // ── 등록 / 검증 (stub 유지) ────────────────────────────────────

    /**
     * Stub 등록: 더미 프로파일 파일을 저장한다.
     * 실제 임베딩 추출은 다음 단계에서 구현한다.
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
     * 실제 cosine similarity 계산은 다음 단계에서 구현한다.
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

    private fun startModelCopyAsync() {
        modelCopyState = ModelCopyState.COPYING
        modelCopyError = null
        Thread(Thread.currentThread().threadGroup, {
            try {
                modelManager.ensureModelCopied()
                modelCopyState = ModelCopyState.READY
            } catch (e: Exception) {
                modelCopyState = ModelCopyState.FAILED
                modelCopyError = e.message
                Log.e(TAG, "model copy async failed: $e")
            }
        }, "armi-model-copy").apply { isDaemon = true }.start()
    }

    private fun requirePatientId(): String =
        currentPatientId
            ?: throw IllegalStateException("patientId not set — call initialize() first")
}

/** 검증 결과 DTO */
data class NativeVerificationResult(
    val accepted: Boolean,
    val score: Double,
    val threshold: Double,
    val reason: String? = null,
)
