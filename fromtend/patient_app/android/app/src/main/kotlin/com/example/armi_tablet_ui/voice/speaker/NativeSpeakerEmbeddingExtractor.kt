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

/**
 * [TODO 스켈레톤] sherpa-onnx 기반 실제 임베딩 추출기.
 *
 * ─── 현재 구현 불가 이유 ───────────────────────────────────────────────────
 * `sherpa_onnx` Flutter 패키지(v1.13.1)는 Dart FFI 전용 아키텍처다.
 *   • APK에 libsherpa-onnx-c-api.so / libonnxruntime.so 가 포함되어 있지만
 *     이 .so 파일들은 Dart 런타임에서만 로드된다 (SherpaOnnxBindings.init 참조).
 *   • Kotlin에서 C 함수를 직접 호출하려면 별도의 JNI 브리지
 *     (CMakeLists.txt + C wrapper + System.loadLibrary)가 필요하다.
 *   • sherpa_onnx_android_* 플러그인 패키지에는 jniLibs/ 만 존재하고
 *     Java/Kotlin 소스가 전혀 없으므로 Kotlin에서 직접 호출 불가.
 *
 * ─── 실제 구현을 위해 필요한 것 중 하나 ───────────────────────────────────
 *   A안: sherpa-onnx 공식 Android AAR 의존성 추가
 *        (예: implementation("com.github.k2-fsa:sherpa-onnx:$version@aar"))
 *   B안: ai.onnxruntime:onnxruntime-android 추가 후 직접 ONNX 세션 생성
 *        (예: implementation("ai.onnxruntime:onnxruntime-android:$version"))
 *   C안: CMakeLists.txt 작성 + libsherpa-onnx-c-api.so JNI 래퍼 직접 구현
 *
 * 위 의존성 중 하나가 추가되면 이 클래스에 실제 로직을 구현한다.
 * ─────────────────────────────────────────────────────────────────────────
 *
 * 현재 상태: initialize() 는 항상 false, extractEmbedding() 은 항상 null 반환.
 * [NativeSpeakerVerificationService.createExtractor] 에서 이 클래스는
 * 선택되지 않으며, [StubSpeakerEmbeddingExtractor] 가 항상 사용된다.
 */
internal class SherpaOnnxSpeakerEmbeddingExtractor : NativeSpeakerEmbeddingExtractor {

    companion object {
        private const val TAG = "SherpaOnnxExtractor"
        // TODO: 실제 구현 시 ONNX 모델 출력 차원을 확인하여 설정한다.
        const val EMBEDDING_DIM = 192
    }

    @Volatile private var initialized = false

    override fun initialize(modelPath: String): Boolean {
        // TODO: A안/B안/C안 중 하나 선택 후 ONNX 세션 초기화 로직 구현.
        Log.w(TAG, "initialize: real extractor not yet implemented — dependency missing")
        return false
    }

    override fun isInitialized(): Boolean = initialized

    override fun extractEmbedding(samples: FloatArray, sampleRate: Int): FloatArray? {
        // TODO: ONNX 세션으로 임베딩을 추출하고 L2 정규화 후 반환.
        Log.w(TAG, "extractEmbedding: not implemented — returning null")
        return null
    }

    override fun release() {
        initialized = false
        Log.d(TAG, "release (no-op — not implemented)")
    }
}
