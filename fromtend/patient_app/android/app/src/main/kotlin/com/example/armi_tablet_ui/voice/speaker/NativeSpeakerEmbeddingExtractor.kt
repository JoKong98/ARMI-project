package com.example.armi_tablet_ui.voice.speaker

import android.util.Log
import kotlin.math.sqrt

/**
 * Speaker embedding 추출기 인터페이스.
 *
 * 현 단계: [StubSpeakerEmbeddingExtractor] (빌드 안정성 우선).
 * 다음 단계: 실제 ONNX 모델 기반 구현체로 교체한다.
 */
internal interface NativeSpeakerEmbeddingExtractor {
    /** 모델을 초기화한다. 성공 시 true를 반환한다. */
    fun initialize(modelPath: String): Boolean
    fun isInitialized(): Boolean

    /**
     * 오디오 샘플에서 임베딩 벡터를 추출한다.
     * @return 정규화된 Float32 임베딩 (크기 = embeddingDim), 실패 시 null
     */
    fun extractEmbedding(samples: FloatArray, sampleRate: Int): FloatArray?

    fun release()
}

/**
 * Stub 구현체 — 항상 동일한 단위 벡터를 반환한다.
 *
 * 어떤 오디오에 대해서도 동일한 벡터를 반환하므로
 * cosine_similarity(enroll_stub, verify_stub) = 1.0.
 *
 * 실제 ONNX 모델 API가 확인되면 이 클래스를 교체한다.
 */
internal class StubSpeakerEmbeddingExtractor : NativeSpeakerEmbeddingExtractor {

    companion object {
        private const val TAG = "StubEmbeddingExtractor"

        /** d-vector 전형적 차원 (192). */
        const val EMBEDDING_DIM = 192

        /** 모든 원소가 1/√dim 인 L2 단위 벡터. lazy로 한 번만 계산한다. */
        private val UNIT_VECTOR: FloatArray by lazy {
            val norm = sqrt(EMBEDDING_DIM.toFloat())
            FloatArray(EMBEDDING_DIM) { 1.0f / norm }
        }
    }

    @Volatile private var initialized = false

    override fun initialize(modelPath: String): Boolean {
        initialized = true
        Log.d(TAG, "initialize (stub) modelPath=$modelPath")
        return true
    }

    override fun isInitialized(): Boolean = initialized

    /**
     * Stub: 입력과 무관하게 항상 동일한 단위 벡터 복사본을 반환한다.
     * cosine similarity = 1.0 (등록/검증 벡터 동일).
     */
    override fun extractEmbedding(samples: FloatArray, sampleRate: Int): FloatArray {
        Log.d(TAG, "extractEmbedding (stub) samples=${samples.size} sampleRate=$sampleRate")
        return UNIT_VECTOR.copyOf()
    }

    override fun release() {
        initialized = false
        Log.d(TAG, "release (stub)")
    }
}
