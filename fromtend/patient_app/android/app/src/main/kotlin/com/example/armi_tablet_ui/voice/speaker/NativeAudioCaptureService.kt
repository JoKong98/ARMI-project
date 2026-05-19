package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.util.Log
import androidx.core.content.ContextCompat
import java.io.File
import java.io.FileOutputStream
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
    /**
     * 캡처를 시작한다.
     * @param preferMic true이면 MIC 소스를 우선 사용한다.
     *   SpeechRecognizer와 동시에 실행할 때 VOICE_RECOGNITION 충돌을 피하기 위해 사용한다.
     * @return true: 시작 성공 / false: 권한 없음 또는 AudioRecord 초기화 실패
     */
    fun startCapture(preferMic: Boolean = false): Boolean {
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

        val recorder = tryCreateAudioRecord(readChunkBytes, preferMic = preferMic)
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
            var lastLogAt = 0  // 진행중 rms 주기 로그용 (concurrent mic state)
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
                        // ~1초마다 chunk rms 로그 → SpeechRecognizer와 동시 실행 중
                        // 마이크가 실제로 살아있는지(무음 굶음 여부) 실측
                        if (bufferedSampleCount - lastLogAt >= SAMPLE_RATE) {
                            lastLogAt = bufferedSampleCount
                            var s = 0.0
                            for (i in 0 until read) {
                                val x = readBuf[i] / 32768.0f
                                s += x * x
                            }
                            val chunkRms = sqrt(s / read)
                            Log.d(TAG, "[AUDIO RECORD] live t=${System.currentTimeMillis()} bufferedSamples=$bufferedSampleCount chunkRms=${"%.4f".format(chunkRms)}")
                        }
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
        val sourceUsed = if (preferMic) "MIC_preferred" else "VOICE_RECOGNITION_preferred"
        Log.d(TAG, "[AUDIO RECORD] start epochMs=${System.currentTimeMillis()} sampleRate=$SAMPLE_RATE source=$sourceUsed")
        return true
    }

    /**
     * 마지막 캡처 PCM(FloatArray)을 16-bit mono WAV로 저장한다 (PoC 검증용).
     * 저장 경로: getExternalFilesDir/captures/cap_<ts>.wav  (adb pull 가능)
     * @return 저장 파일 절대경로, 실패 시 null
     */
    fun saveAsWav(samples: FloatArray, sampleRate: Int): String? {
        return try {
            val dir = File(context.getExternalFilesDir(null), "captures")
            if (!dir.exists()) dir.mkdirs()
            val file = File(dir, "cap_${System.currentTimeMillis()}.wav")
            val pcm = ByteArray(samples.size * 2)
            var j = 0
            for (sample in samples) {
                val v = (sample.coerceIn(-1f, 1f) * 32767f).toInt()
                pcm[j++] = (v and 0xFF).toByte()
                pcm[j++] = ((v shr 8) and 0xFF).toByte()
            }
            FileOutputStream(file).use { out ->
                out.write(buildWavHeader(pcm.size, sampleRate, 1, 16))
                out.write(pcm)
            }
            Log.d(TAG, "[AUDIO RECORD] WAV written path=${file.absolutePath} bytes=${pcm.size} sr=$sampleRate")
            file.absolutePath
        } catch (e: Exception) {
            Log.e(TAG, "[AUDIO RECORD] saveAsWav failed: $e")
            null
        }
    }

    private fun buildWavHeader(dataLen: Int, sampleRate: Int, channels: Int, bits: Int): ByteArray {
        val byteRate = sampleRate * channels * bits / 8
        val totalLen = dataLen + 36
        val h = ByteArray(44)
        fun putStr(o: Int, s: String) { for (i in s.indices) h[o + i] = s[i].code.toByte() }
        fun putInt(o: Int, v: Int) {
            h[o] = (v and 0xFF).toByte(); h[o + 1] = ((v shr 8) and 0xFF).toByte()
            h[o + 2] = ((v shr 16) and 0xFF).toByte(); h[o + 3] = ((v shr 24) and 0xFF).toByte()
        }
        fun putShort(o: Int, v: Int) { h[o] = (v and 0xFF).toByte(); h[o + 1] = ((v shr 8) and 0xFF).toByte() }
        putStr(0, "RIFF"); putInt(4, totalLen); putStr(8, "WAVE"); putStr(12, "fmt ")
        putInt(16, 16); putShort(20, 1); putShort(22, channels); putInt(24, sampleRate)
        putInt(28, byteRate); putShort(32, channels * bits / 8); putShort(34, bits)
        putStr(36, "data"); putInt(40, dataLen)
        return h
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

    /**
     * VAD(Voice Activity Detection) 기반 자동 종료 캡처.
     * 오디오 소스: VOICE_RECOGNITION → MIC 순서로 시도.
     * [minMs] 경과 후 [silenceMs]ms 연속 무음(RMS < [rmsThreshold]) 또는
     * [maxMs]ms 초과 시 자동 종료한다. 결과는 [lastResult]에 저장된다.
     */
    fun captureWithVad(
        maxMs: Int = 6000,
        minMs: Int = 800,
        silenceMs: Int = 1000,
        rmsThreshold: Float = 0.01f,
    ): NativeAudioCaptureResult {
        if (!hasPermission()) {
            Log.e(TAG, "[AUDIO RECORD VAD] permission denied")
            return NativeAudioCaptureResult(
                success = false, samples = FloatArray(0), sampleRate = SAMPLE_RATE,
                durationMs = 0L, sampleCount = 0, rms = 0f, error = "permission_denied",
            )
        }
        val minBufSize = AudioRecord.getMinBufferSize(SAMPLE_RATE, CHANNEL_CONFIG, AUDIO_FORMAT)
        if (minBufSize <= 0) {
            Log.e(TAG, "[AUDIO RECORD VAD] getMinBufferSize=$minBufSize")
            return NativeAudioCaptureResult(
                success = false, samples = FloatArray(0), sampleRate = SAMPLE_RATE,
                durationMs = 0L, sampleCount = 0, rms = 0f, error = "buf_size_failed",
            )
        }
        val readChunkBytes = maxOf(minBufSize, SAMPLE_RATE / 10 * 2)  // ~100ms chunks
        val recorder = tryCreateAudioRecord(readChunkBytes, preferMic = false)
        if (recorder == null || recorder.state != AudioRecord.STATE_INITIALIZED) {
            recorder?.release()
            Log.e(TAG, "[AUDIO RECORD VAD] AudioRecord init failed")
            return NativeAudioCaptureResult(
                success = false, samples = FloatArray(0), sampleRate = SAMPLE_RATE,
                durationMs = 0L, sampleCount = 0, rms = 0f, error = "init_failed",
            )
        }

        val vadBuffer = ArrayList<Float>(SAMPLE_RATE * (maxMs / 1000 + 1))
        val readBuf = ShortArray(readChunkBytes / 2)
        val startMs = System.currentTimeMillis()
        var silenceStartMs = -1L

        recorder.startRecording()
        Log.d(TAG, "[AUDIO RECORD VAD] start epochMs=$startMs maxMs=$maxMs minMs=$minMs silenceMs=$silenceMs rmsThreshold=$rmsThreshold")

        try {
            while (true) {
                val now = System.currentTimeMillis()
                val elapsed = now - startMs
                if (elapsed >= maxMs) {
                    Log.d(TAG, "[AUDIO RECORD VAD] max reached elapsed=${elapsed}ms")
                    break
                }
                val read = recorder.read(readBuf, 0, readBuf.size)
                if (read <= 0) {
                    Log.w(TAG, "[AUDIO RECORD VAD] read=$read — stopping")
                    break
                }
                for (i in 0 until read) vadBuffer.add(readBuf[i] / 32768.0f)
                var sum = 0.0
                for (i in 0 until read) { val x = readBuf[i] / 32768.0f; sum += x * x }
                val chunkRms = sqrt(sum / read).toFloat()
                Log.d(TAG, "[AUDIO RECORD VAD] elapsed=${elapsed}ms samples=${vadBuffer.size} chunkRms=${"%.4f".format(chunkRms)}")
                if (elapsed < minMs) { silenceStartMs = -1L; continue }
                if (chunkRms < rmsThreshold) {
                    if (silenceStartMs < 0) silenceStartMs = now
                    val silenceDur = now - silenceStartMs
                    if (silenceDur >= silenceMs) {
                        Log.d(TAG, "[AUDIO RECORD VAD] silence stop elapsed=${elapsed}ms silenceDur=${silenceDur}ms")
                        break
                    }
                } else {
                    silenceStartMs = -1L
                }
            }
        } finally {
            try { recorder.stop() } catch (e: Exception) { Log.w(TAG, "VAD recorder.stop: $e") }
            try { recorder.release() } catch (e: Exception) { Log.w(TAG, "VAD recorder.release: $e") }
        }

        val durationMs = System.currentTimeMillis() - startMs
        val samples = vadBuffer.toFloatArray()
        val rms = computeRms(samples)
        Log.d(TAG, "[AUDIO RECORD VAD] done durationMs=${durationMs}ms sampleCount=${samples.size} rms=${"%.4f".format(rms)}")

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

    /**
     * 마지막 캡처 오디오를 LINEAR16 (16-bit PCM little-endian) ByteArray로 반환한다.
     * Google Cloud STT REST API 전달용.
     * @return 16-bit PCM bytes, 캡처 결과 없으면 null
     */
    fun getLastCapturedLinear16(): ByteArray? {
        val captured = synchronized(resultLock) { lastResult } ?: return null
        if (captured.samples.isEmpty()) return null
        val bytes = ByteArray(captured.samples.size * 2)
        var i = 0
        for (sample in captured.samples) {
            val v = (sample.coerceIn(-1f, 1f) * 32767f).toInt()
            bytes[i++] = (v and 0xFF).toByte()
            bytes[i++] = ((v shr 8) and 0xFF).toByte()
        }
        Log.d(TAG, "[AUDIO RECORD VAD] getLastCapturedLinear16 bytes=${bytes.size}")
        return bytes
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

    /**
     * AudioRecord를 생성한다.
     * @param preferMic true이면 MIC → VOICE_RECOGNITION 순으로 시도한다.
     *   SpeechRecognizer와 동시 실행 시 VOICE_RECOGNITION 충돌을 피하기 위해 사용한다.
     *   false(기본)이면 VOICE_RECOGNITION → MIC 순.
     */
    private fun tryCreateAudioRecord(bufSize: Int, preferMic: Boolean = false): AudioRecord? {
        val sources = if (preferMic) {
            listOf(MediaRecorder.AudioSource.MIC, MediaRecorder.AudioSource.VOICE_RECOGNITION)
        } else {
            listOf(MediaRecorder.AudioSource.VOICE_RECOGNITION, MediaRecorder.AudioSource.MIC)
        }
        for (source in sources) {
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
