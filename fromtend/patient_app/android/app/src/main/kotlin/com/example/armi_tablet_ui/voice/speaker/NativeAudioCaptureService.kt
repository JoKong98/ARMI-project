package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.util.Log
import androidx.core.content.ContextCompat
import kotlin.math.sqrt

/**
 * Android AudioRecord 기반 16kHz mono PCM 오디오 캡처 서비스.
 *
 * - startCapture(): 권한 확인 → AudioRecord 생성 → 백그라운드 read loop 시작
 * - stopCapture(): read loop 종료 → 샘플 반환 (메타데이터만; raw audio 저장 안 함)
 * - VOICE_RECOGNITION 소스 우선, 실패 시 MIC fallback
 * - FloatArray 변환: shortValue / 32768.0f
 * - RMS: sqrt(Σ(s²) / n)
 */
internal class NativeAudioCaptureService(private val context: Context) {

    companion object {
        private const val TAG = "NativeAudioCapture"
        const val SAMPLE_RATE = 16000
        private const val CHANNEL_CONFIG = AudioFormat.CHANNEL_IN_MONO
        private const val AUDIO_FORMAT = AudioFormat.ENCODING_PCM_16BIT
    }

    @Volatile private var capturing = false
    @Volatile private var bufferedSampleCount = 0   // getStatus() 용 (lock-free 근사)

    private var captureThread: Thread? = null
    private val bufferLock = Any()
    private val buffer = ArrayList<Float>(SAMPLE_RATE * 30)  // 최대 30초 분 사전 확보
    private var audioRecord: AudioRecord? = null
    private var captureStartMs = 0L

    // 마지막 캡처 결과 (Bridge의 enrollCaptured/verifyCaptured에서 참조)
    private val resultLock = Any()
    private var lastResult: NativeAudioCaptureResult? = null

    // ── Public API ────────────────────────────────────────────────

    /**
     * 캡처를 시작한다.
     * @return true: 시작 성공 / false: 권한 없음 또는 AudioRecord 초기화 실패
     */
    fun startCapture(): Boolean {
        if (!hasPermission()) {
            Log.e(TAG, "error=RECORD_AUDIO permission not granted")
            return false
        }
        if (capturing) {
            Log.w(TAG, "already capturing — ignoring startCapture")
            return false
        }

        val minBufSize = AudioRecord.getMinBufferSize(SAMPLE_RATE, CHANNEL_CONFIG, AUDIO_FORMAT)
        if (minBufSize <= 0) {
            Log.e(TAG, "error=getMinBufferSize failed($minBufSize)")
            return false
        }
        // read 단위는 100ms 치 또는 minBufSize 중 큰 쪽 (short 단위)
        val readChunkBytes = maxOf(minBufSize, SAMPLE_RATE / 10 * 2)

        val recorder = tryCreateAudioRecord(readChunkBytes)
        if (recorder == null || recorder.state != AudioRecord.STATE_INITIALIZED) {
            Log.e(TAG, "error=AudioRecord init failed")
            recorder?.release()
            return false
        }

        audioRecord = recorder
        synchronized(bufferLock) {
            buffer.clear()
        }
        bufferedSampleCount = 0
        captureStartMs = System.currentTimeMillis()
        // 새 캡처 시작 시 이전 결과 초기화
        synchronized(resultLock) { lastResult = null }
        capturing = true

        val readBuf = ShortArray(readChunkBytes / 2)
        captureThread = Thread(Thread.currentThread().threadGroup, {
            Log.d(TAG, "readLoop started")
            recorder.startRecording()
            while (capturing) {
                val read = recorder.read(readBuf, 0, readBuf.size)
                when {
                    read > 0 -> {
                        synchronized(bufferLock) {
                            for (i in 0 until read) {
                                buffer.add(readBuf[i] / 32768.0f)
                            }
                        }
                        bufferedSampleCount += read
                    }
                    read < 0 -> {
                        Log.e(TAG, "error=AudioRecord.read returned $read")
                        break
                    }
                }
            }
            Log.d(TAG, "readLoop ended totalSamples=$bufferedSampleCount")
        }, "armi-audio-capture").apply { isDaemon = true }

        captureThread?.start()
        Log.d(TAG, "start sampleRate=$SAMPLE_RATE source=VOICE_RECOGNITION")
        return true
    }

    /**
     * 캡처를 중지하고 결과를 반환한다.
     * read loop join에 최대 2초 대기하므로 호출측에서 별도 스레드에서 호출 권장.
     */
    fun stopCapture(): NativeAudioCaptureResult {
        if (!capturing) {
            Log.w(TAG, "stopCapture called but not capturing")
            return NativeAudioCaptureResult(
                success = false,
                samples = FloatArray(0),
                sampleRate = SAMPLE_RATE,
                durationMs = 0L,
                sampleCount = 0,
                rms = 0f,
                error = "not_capturing",
            )
        }

        capturing = false
        captureThread?.join(2000)
        captureThread = null

        safeStopRelease()
        val durationMs = System.currentTimeMillis() - captureStartMs

        val samples: FloatArray
        synchronized(bufferLock) {
            samples = buffer.toFloatArray()
            buffer.clear()
        }
        bufferedSampleCount = 0

        val rms = computeRms(samples)
        Log.d(TAG, "stop durationMs=$durationMs sampleCount=${samples.size} rms=${"%.4f".format(rms)}")

        val result = NativeAudioCaptureResult(
            success = true,
            samples = samples,
            sampleRate = SAMPLE_RATE,
            durationMs = durationMs,
            sampleCount = samples.size,
            rms = rms,
        )
        synchronized(resultLock) { lastResult = result }
        return result
    }

    /** 마지막 캡처 결과를 반환한다. startCapture() 호출 시 null로 초기화된다. */
    fun getLastResult(): NativeAudioCaptureResult? = synchronized(resultLock) { lastResult }

    fun isCapturing(): Boolean = capturing

    fun getStatus(): Map<String, Any?> = mapOf(
        "isCapturing" to capturing,
        "sampleRate" to SAMPLE_RATE,
        "bufferedSampleCount" to bufferedSampleCount,
    )

    /** AudioRecord 리소스를 해제한다. */
    fun release() {
        capturing = false
        captureThread?.interrupt()
        captureThread = null
        safeStopRelease()
        synchronized(bufferLock) { buffer.clear() }
        bufferedSampleCount = 0
        synchronized(resultLock) { lastResult = null }
    }

    // ── Private ────────────────────────────────────────────────────

    private fun safeStopRelease() {
        try { audioRecord?.stop() } catch (e: Exception) {
            Log.w(TAG, "AudioRecord stop error: $e")
        }
        try { audioRecord?.release() } catch (e: Exception) {
            Log.w(TAG, "AudioRecord release error: $e")
        }
        audioRecord = null
    }

    private fun hasPermission(): Boolean =
        ContextCompat.checkSelfPermission(
            context,
            android.Manifest.permission.RECORD_AUDIO,
        ) == PackageManager.PERMISSION_GRANTED

    /** VOICE_RECOGNITION 우선 → 실패 시 MIC fallback */
    private fun tryCreateAudioRecord(bufSize: Int): AudioRecord? {
        for (source in listOf(
            MediaRecorder.AudioSource.VOICE_RECOGNITION,
            MediaRecorder.AudioSource.MIC,
        )) {
            try {
                val r = AudioRecord(source, SAMPLE_RATE, CHANNEL_CONFIG, AUDIO_FORMAT, bufSize)
                if (r.state == AudioRecord.STATE_INITIALIZED) {
                    Log.d(TAG, "AudioRecord created source=$source bufSize=$bufSize")
                    return r
                }
                r.release()
            } catch (e: Exception) {
                Log.w(TAG, "AudioRecord source=$source failed: $e")
            }
        }
        return null
    }

    private fun computeRms(samples: FloatArray): Float {
        if (samples.isEmpty()) return 0f
        var sum = 0.0
        for (s in samples) sum += s * s
        return sqrt((sum / samples.size).toFloat())
    }
}

/** AudioRecord 캡처 결과. samples는 Native 내부 연결용 — Flutter로 전송하지 않는다. */
data class NativeAudioCaptureResult(
    val success: Boolean,
    val samples: FloatArray,      // Native 내부 연결용 (Flutter 전달 금지)
    val sampleRate: Int,
    val durationMs: Long,
    val sampleCount: Int,
    val rms: Float,
    val error: String? = null,
) {
    /** Flutter로 전달할 메타데이터만 추출한다 (samples 제외). */
    fun toMetadataMap(): Map<String, Any?> = mapOf(
        "success" to success,
        "sampleRate" to sampleRate,
        "durationMs" to durationMs,
        "sampleCount" to sampleCount,
        "rms" to rms,
        "error" to error,
    )

    // FloatArray를 포함하는 data class는 equals/hashCode 직접 구현 필요
    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (other !is NativeAudioCaptureResult) return false
        return success == other.success &&
            sampleRate == other.sampleRate &&
            durationMs == other.durationMs &&
            sampleCount == other.sampleCount &&
            rms == other.rms &&
            error == other.error &&
            samples.contentEquals(other.samples)
    }

    override fun hashCode(): Int = samples.contentHashCode()
}
