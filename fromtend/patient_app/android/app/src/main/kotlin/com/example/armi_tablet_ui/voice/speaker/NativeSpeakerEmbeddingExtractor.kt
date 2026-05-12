package com.example.armi_tablet_ui.voice.speaker

import android.util.Log
import com.k2fsa.sherpa.onnx.SpeakerEmbeddingExtractor
import com.k2fsa.sherpa.onnx.SpeakerEmbeddingExtractorConfig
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

/**
 * sherpa-onnx Kotlin/JNI API 기반 실제 임베딩 추출기.
 *
 * 의존성: android/app/libs/sherpa-onnx-static-link-onnxruntime-1.13.1.aar
 *   - com.k2fsa.sherpa.onnx.SpeakerEmbeddingExtractor (JNI → libsherpa-onnx-jni.so)
 *   - onnxruntime 정적 링크 → Flutter 플러그인의 libonnxruntime.so 와 충돌 없음
 *
 * 모델: 3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx
 *   (NativeModelAssetManager 가 flutter_assets/models/ → filesDir/native_models/speaker/ 로 복사)
 *
 * 사용 전 반드시 [initialize]를 호출한다.
 * [NativeSpeakerVerificationService.createExtractor] 에서 인스턴스화된다.
 */
internal class SherpaOnnxSpeakerEmbeddingExtractor : NativeSpeakerEmbeddingExtractor {

    companion object {
        private const val TAG = "SherpaOnnxExtractor"

        /** 3D-Speaker ERes2Net 모델의 임베딩 차원 (런타임에서 extractor.dim() 으로 재확인). */
        const val EMBEDDING_DIM = 192
    }

    @Volatile private var initialized = false
    private var extractor: SpeakerEmbeddingExtractor? = null

    /**
     * sherpa-onnx JNI 세션을 초기화한다.
     *
     * @param modelPath NativeModelAssetManager.getModelFile().absolutePath
     * @return 성공 시 true, 실패(예외 포함) 시 false
     */
    override fun initialize(modelPath: String): Boolean {
        Log.d(TAG, "initialize start — modelPath=$modelPath")
        return try {
            val config = SpeakerEmbeddingExtractorConfig(
                model = modelPath,
                numThreads = 2,
                debug = false,
                provider = "cpu",
            )
            extractor = SpeakerEmbeddingExtractor(assetManager = null, config = config)
            initialized = true
            Log.d(TAG, "initialize done — dim=${extractor?.dim()}")
            true
        } catch (e: Exception) {
            Log.e(TAG, "initialize failed: ${e.message}", e)
            extractor = null
            initialized = false
            false
        }
    }

    override fun isInitialized(): Boolean = initialized

    /**
     * 오디오 샘플에서 d-vector 임베딩을 추출한다.
     *
     * sherpa-onnx API 흐름:
     *   createStream → acceptWaveform → inputFinished → isReady → compute
     *
     * @return Float32 임베딩 벡터 (dim = extractor.dim()), 실패 또는 미초기화 시 null
     */
    override fun extractEmbedding(samples: FloatArray, sampleRate: Int): FloatArray? {
        val ext = extractor
        if (!initialized || ext == null) {
            Log.w(TAG, "extractEmbedding: not initialized — returning null")
            return null
        }
        return try {
            val stream = ext.createStream()
            try {
                stream.acceptWaveform(samples = samples, sampleRate = sampleRate)
                stream.inputFinished()
                if (!ext.isReady(stream)) {
                    Log.w(TAG, "extractEmbedding: stream not ready (audio too short?)")
                    return null
                }
                val embedding = ext.compute(stream)
                Log.d(TAG, "extractEmbedding done — dim=${embedding.size}")
                embedding
            } finally {
                stream.release()
            }
        } catch (e: Exception) {
            Log.e(TAG, "extractEmbedding failed: ${e.message}", e)
            null
        }
    }

    override fun release() {
        try {
            extractor?.release()
        } catch (e: Exception) {
            Log.w(TAG, "release error: ${e.message}")
        } finally {
            extractor = null
            initialized = false
            Log.d(TAG, "release done")
        }
    }
}
