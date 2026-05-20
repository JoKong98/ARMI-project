package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
import android.util.Log
import kotlin.math.sqrt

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

        // ── 오디오 유효성 기준 상수 ───────────────────────────────────
        private const val REQUIRED_SAMPLE_RATE = 16000
        private const val MIN_SAMPLE_COUNT = 24000      // 1.5초 @ 16 kHz
        private const val MIN_DURATION_MS = 1500L
        private const val MIN_RMS = 0.005f

        // ── 임베딩 검증 임계값 ────────────────────────────────────────
        private const val THRESHOLD = 0.30

        /**
         * 사용 가능한 extractor를 선택하여 반환한다.
         *
         * sherpa-onnx-static-link AAR 이 libs/ 에 추가된 경우
         * [SherpaOnnxSpeakerEmbeddingExtractor] 를 우선 사용하고,
         * 클래스 로딩 실패 시 [StubSpeakerEmbeddingExtractor] 로 폴백한다.
         *
         * 실제 모델 초기화(initialize)는 모델 복사 완료 후
         * [startModelCopyAsync] 내부에서 수행한다.
         */
        private fun createExtractor(): NativeSpeakerEmbeddingExtractor {
            return try {
                SherpaOnnxSpeakerEmbeddingExtractor().also {
                    Log.d(TAG, "createExtractor: using SherpaOnnxSpeakerEmbeddingExtractor")
                }
            } catch (t: Throwable) {
                Log.w(TAG, "createExtractor: SherpaOnnxSpeakerEmbeddingExtractor unavailable (${t.message}), falling back to stub")
                StubSpeakerEmbeddingExtractor()
            }
        }
    }

    private val store = VoiceProfileStore(context)
    private val modelManager = NativeModelAssetManager(context)
    private val extractor: NativeSpeakerEmbeddingExtractor = createExtractor()

    /**
     * extractor 종류를 Flutter status Map 에 노출하기 위한 모드 문자열.
     * createExtractor() 결과에 따라 자동으로 결정된다.
     */
    private val extractorMode: String = when (extractor) {
        is StubSpeakerEmbeddingExtractor -> "stub"
        is SherpaOnnxSpeakerEmbeddingExtractor -> "real_sherpa"
        else -> "unknown"
    }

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

        // Stub extractor는 모델 경로 불필요 — 즉시 초기화.
        // 실제 extractor(SherpaOnnxSpeakerEmbeddingExtractor)는 모델 복사 완료 후
        // startModelCopyAsync 내부에서 실제 모델 경로로 초기화된다.
        if (extractor is StubSpeakerEmbeddingExtractor && !extractor.isInitialized()) {
            extractor.initialize("stub")
        }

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

    /** 실제 임베딩 기반 프로파일이 존재하는지 확인한다. stub 프로파일은 false 반환. */
    fun hasEmbeddingProfile(): Boolean {
        val id = currentPatientId ?: return false
        return store.hasEmbeddingProfile(id)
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
        val isRealExtractor = extractor is SherpaOnnxSpeakerEmbeddingExtractor
        val mode = when {
            isRealExtractor && extractor.isInitialized() -> "native_real_ready"
            isRealExtractor                              -> "native_real_pending"
            modelCopyState == ModelCopyState.READY       -> "native_model_ready_stub"
            else                                         -> "native_stub"
        }
        val embeddingDim: Int = when (extractor) {
            is StubSpeakerEmbeddingExtractor -> StubSpeakerEmbeddingExtractor.EMBEDDING_DIM
            is SherpaOnnxSpeakerEmbeddingExtractor -> SherpaOnnxSpeakerEmbeddingExtractor.EMBEDDING_DIM
            else -> -1
        }
        val base: Map<String, Any?> = mapOf(
            "initialized" to initialized,
            "patientId" to currentPatientId,
            "hasProfile" to hasProfile(),
            "mode" to mode,
            "threshold" to THRESHOLD,
            "modelCopyState" to modelCopyState.name.lowercase(),
            "modelCopyError" to modelCopyError,
            // ── extractor 메타데이터 ─────────────────────────────────
            "extractorMode" to extractorMode,
            "extractorInitialized" to extractor.isInitialized(),
            "embeddingDim" to embeddingDim,
            "realExtractorAvailable" to isRealExtractor,
            "realExtractorUnavailableReason" to if (isRealExtractor) null else "aar_not_added",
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
            threshold = THRESHOLD,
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
                threshold = THRESHOLD,
                reason = "stub_profile_exists",
            )
        } else {
            NativeVerificationResult(
                accepted = false,
                score = 0.0,
                threshold = THRESHOLD,
                reason = "stub_no_profile",
            )
        }
    }

    // ── 캡처 기반 Stub API ────────────────────────────────────────────

    /**
     * 캡처된 오디오 샘플을 유효성 검사한다.
     *
     * @return Pair(isValid, failReason) — 성공 시 (true, null), 실패 시 (false, reason)
     */
    fun validateCapturedAudio(
        samples: FloatArray,
        sampleRate: Int,
        durationMs: Long,
        rms: Float,
    ): Pair<Boolean, String?> {
        Log.d(TAG, "validate sampleRate=$sampleRate sampleCount=${samples.size} durationMs=$durationMs rms=${"%.4f".format(rms)}")
        return when {
            sampleRate != REQUIRED_SAMPLE_RATE -> Pair(false, "invalid_sample_rate")
            samples.isEmpty()                 -> Pair(false, "empty_samples")
            samples.size < MIN_SAMPLE_COUNT   -> Pair(false, "too_short")
            durationMs < MIN_DURATION_MS      -> Pair(false, "too_short")
            rms < MIN_RMS                     -> Pair(false, "too_quiet")
            else                              -> Pair(true, null)
        }
    }

    /**
     * 캡처된 오디오로 stub 등록을 수행한다.
     *
     * - 유효성 검사 통과 시 VoiceProfileStore에 캡처 메타데이터를 포함한 프로파일 저장.
     * - samples는 파일/서버에 저장하지 않는다.
     * - TODO: 다음 단계에서 ONNX embedding 추출로 교체.
     *
     * @return true = 등록 성공, false = 유효성 검사 실패 또는 저장 오류
     */
    fun enrollCapturedStub(
        patientId: String,
        samples: FloatArray,
        sampleRate: Int,
        durationMs: Long,
        rms: Float,
    ): Boolean {
        val (valid, reason) = validateCapturedAudio(samples, sampleRate, durationMs, rms)
        if (!valid) {
            Log.w(TAG, "enrollCapturedStub patientId=$patientId result=false reason=$reason")
            return false
        }
        val saved = store.saveStubProfile(
            patientId = patientId,
            sampleCount = samples.size,
            durationMs = durationMs,
            rms = rms,
        )
        Log.d(TAG, "enrollCapturedStub patientId=$patientId result=$saved sampleCount=${samples.size} rms=${"%.4f".format(rms)}")
        return saved
    }

    /**
     * 캡처된 오디오로 stub 검증을 수행한다.
     *
     * - 유효성 검사 실패 시 accepted=false, reason=<실패 이유>
     * - 프로파일 없음 시 accepted=false, reason="profile_missing"
     * - 프로파일 있음 시 accepted=true, score=1.0 (stub)
     * - TODO: 다음 단계에서 ONNX cosine similarity로 교체.
     */
    fun verifyCapturedStub(
        patientId: String,
        samples: FloatArray,
        sampleRate: Int,
        durationMs: Long,
        rms: Float,
    ): NativeVerificationResult {
        val (valid, reason) = validateCapturedAudio(samples, sampleRate, durationMs, rms)
        if (!valid) {
            Log.w(TAG, "verifyCapturedStub patientId=$patientId accepted=false reason=$reason")
            return NativeVerificationResult(
                accepted = false,
                score = 0.0,
                threshold = THRESHOLD,
                reason = reason,
            )
        }
        val has = store.hasProfile(patientId)
        val result = if (has) {
            NativeVerificationResult(
                accepted = true,
                score = 1.0,
                threshold = THRESHOLD,
                reason = "stub_capture_accepted",
            )
        } else {
            NativeVerificationResult(
                accepted = false,
                score = 0.0,
                threshold = THRESHOLD,
                reason = "profile_missing",
            )
        }
        Log.d(TAG, "verifyCapturedStub patientId=$patientId accepted=${result.accepted} score=${result.score} reason=${result.reason}")
        return result
    }

    // ── 실제 임베딩 기반 등록/검증 API ─────────────────────────────────────────

    /**
     * 캡처된 오디오에서 임베딩을 추출하여 프로파일로 저장한다.
     *
     * - 오디오 유효성 검사 → 임베딩 추출 → [VoiceProfileStore.saveEmbeddingProfile]
     * - TODO: 다음 단계에서 실제 ONNX extractor로 교체.
     *
     * @return true = 등록 성공, false = 유효성 실패 또는 저장 오류
     */
    fun enrollCaptured(
        patientId: String,
        samples: FloatArray,
        sampleRate: Int,
        durationMs: Long,
        rms: Float,
    ): Boolean {
        val (valid, reason) = validateCapturedAudio(samples, sampleRate, durationMs, rms)
        if (!valid) {
            Log.w(TAG, "enrollCaptured patientId=$patientId result=false reason=$reason")
            return false
        }
        val embedding = extractor.extractEmbedding(samples, sampleRate)
        if (embedding == null) {
            Log.w(TAG, "enrollCaptured patientId=$patientId extractEmbedding returned null")
            return false
        }
        val saved = store.saveEmbeddingProfile(
            patientId = patientId,
            embedding = embedding,
            sampleCount = samples.size,
            durationMs = durationMs,
            rms = rms,
        )
        Log.d(TAG, "enrollCaptured patientId=$patientId saved=$saved embeddingDim=${embedding.size}")
        return saved
    }

    /**
     * 캡처된 오디오에서 임베딩을 추출하고 저장된 프로파일과 cosine similarity를 비교한다.
     *
     * - 오디오 유효성 검사 → 저장된 임베딩 로드 → 쿼리 임베딩 추출 → cosine similarity
     * - threshold: [THRESHOLD] = 0.50
     * - TODO: 다음 단계에서 실제 ONNX extractor로 교체.
     */
    fun verifyCaptured(
        patientId: String,
        samples: FloatArray,
        sampleRate: Int,
        durationMs: Long,
        rms: Float,
    ): NativeVerificationResult {
        val (valid, reason) = validateCapturedAudio(samples, sampleRate, durationMs, rms)
        if (!valid) {
            Log.w(TAG, "verifyCaptured patientId=$patientId accepted=false reason=$reason")
            return NativeVerificationResult(
                accepted = false, score = 0.0, threshold = THRESHOLD, reason = reason,
            )
        }

        val storedEmbeddings = store.loadEmbeddings(patientId)
        if (storedEmbeddings.isEmpty()) {
            Log.w(TAG, "verifyCaptured patientId=$patientId no stored embedding")
            return NativeVerificationResult(
                accepted = false, score = 0.0, threshold = THRESHOLD, reason = "profile_missing",
            )
        }

        val queryEmbedding = extractor.extractEmbedding(samples, sampleRate)
        if (queryEmbedding == null) {
            Log.w(TAG, "verifyCaptured patientId=$patientId extractEmbedding returned null")
            return NativeVerificationResult(
                accepted = false, score = 0.0, threshold = THRESHOLD, reason = "embedding_failed",
            )
        }

        // 누적된 등록 임베딩과 비교한다.
        //  - centroid: 모든 등록 임베딩 평균 → 정규화 (세션이 쌓일수록 안정적)
        //  - bestIndividual: 세션별 최대 유사도 (발화 환경 편차 보완)
        //  최종 score = max(centroid, bestIndividual) → 추가 학습을 누적할수록 매칭 확률↑
        val dimMatched = storedEmbeddings.filter { it.size == queryEmbedding.size }
        if (dimMatched.isEmpty()) {
            Log.w(TAG, "verifyCaptured patientId=$patientId all stored embeddings dim-mismatch (model changed?) → re-enroll required")
            return NativeVerificationResult(
                accepted = false, score = 0.0, threshold = THRESHOLD, reason = "profile_dim_mismatch",
            )
        }
        val centroidEmbedding = centroid(dimMatched)
        val centroidScore = cosineSimilarity(centroidEmbedding, queryEmbedding)
        var bestIndividual = -1.0
        for (emb in dimMatched) {
            val s = cosineSimilarity(emb, queryEmbedding)
            if (s > bestIndividual) bestIndividual = s
        }
        val score = maxOf(centroidScore, bestIndividual)
        val accepted = score >= THRESHOLD
        val resultReason = if (accepted) "embedding_accepted" else "embedding_rejected"
        val scorePct = "${"%.1f".format(score * 100)}%"
        val centroidPct = "${"%.1f".format(centroidScore * 100)}%"
        val bestPct = "${"%.1f".format(bestIndividual * 100)}%"
        val thresholdPct = "${"%.1f".format(THRESHOLD * 100)}%"
        Log.d(TAG, "verifyCaptured patientId=$patientId enrolledCount=${dimMatched.size} centroid=$centroidPct best=$bestPct score=$scorePct threshold=$thresholdPct accepted=$accepted")
        return NativeVerificationResult(
            accepted = accepted,
            score = score,
            threshold = THRESHOLD,
            reason = resultReason,
        )
    }

    // ── Private ────────────────────────────────────────────────────

    /**
     * 두 벡터의 cosine similarity를 계산한다. 범위: -1.0 ~ 1.0.
     * 길이가 다르거나 비어있으면 0.0 반환.
     */
    private fun cosineSimilarity(a: FloatArray, b: FloatArray): Double {
        if (a.size != b.size || a.isEmpty()) return 0.0
        var dot = 0.0
        var normA = 0.0
        var normB = 0.0
        for (i in a.indices) {
            dot += a[i] * b[i]
            normA += a[i] * a[i]
            normB += b[i] * b[i]
        }
        val denom = sqrt(normA) * sqrt(normB)
        return if (denom < 1e-9) 0.0 else dot / denom
    }

    /**
     * 임베딩 리스트의 평균 벡터를 계산하고 L2 정규화하여 반환한다 (centroid).
     * 누적 등록된 다중 임베딩의 대표 벡터로 사용한다.
     * 입력이 비어있으면 빈 배열을 반환한다.
     */
    private fun centroid(embeddings: List<FloatArray>): FloatArray {
        if (embeddings.isEmpty()) return FloatArray(0)
        val dim = embeddings[0].size
        val mean = DoubleArray(dim)
        for (emb in embeddings) {
            for (i in 0 until dim) mean[i] += emb[i]
        }
        for (i in 0 until dim) mean[i] /= embeddings.size
        var norm = 0.0
        for (v in mean) norm += v * v
        norm = sqrt(norm)
        val out = FloatArray(dim)
        if (norm < 1e-9) {
            for (i in 0 until dim) out[i] = mean[i].toFloat()
        } else {
            for (i in 0 until dim) out[i] = (mean[i] / norm).toFloat()
        }
        return out
    }

    private fun startModelCopyAsync() {
        modelCopyState = ModelCopyState.COPYING
        modelCopyError = null
        Thread(Thread.currentThread().threadGroup, {
            try {
                modelManager.ensureModelCopied()
                modelCopyState = ModelCopyState.READY
                Log.d(TAG, "model copy done")

                // 실제 extractor인 경우 모델 복사 완료 후 여기서 초기화한다.
                // (Stub extractor는 initialize()에서 이미 초기화됨)
                if (extractor is SherpaOnnxSpeakerEmbeddingExtractor && !extractor.isInitialized()) {
                    val modelPath = modelManager.getModelFile().absolutePath
                    val ok = extractor.initialize(modelPath)
                    Log.d(TAG, "real extractor init result=$ok modelPath=$modelPath")
                }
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
