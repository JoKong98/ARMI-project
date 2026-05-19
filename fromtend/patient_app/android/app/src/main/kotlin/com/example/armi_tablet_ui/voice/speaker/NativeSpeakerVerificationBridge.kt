package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.Log
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodChannel
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.sqrt

/**
 * Flutter ↔ Android 발화자 검증 MethodChannel 브리지.
 *
 * Channel: armi/native_speaker_verification
 *
 * 지원 메서드:
 *   - initializeSpeakerVerification(patientId: String)
 *   - getSpeakerVerificationStatus() → Map
 *   - hasVoiceProfile(patientId: String) → Boolean
 *   - clearVoiceProfile(patientId: String)
 *   - enrollVoiceProfileStub(patientId: String) → Map
 *   - verifyVoiceProfileStub(patientId: String) → Map
 *   - startNativeAudioCapture() → Boolean
 *   - stopNativeAudioCapture() → Map (메타데이터; samples 제외)
 *   - getNativeAudioCaptureStatus() → Map
 *   - enrollCapturedVoiceProfileStub(patientId: String) → Map
 *   - verifyCapturedVoiceProfileStub(patientId: String) → Map
 *   - enrollCapturedVoiceProfile(patientId: String) → Map  (실제 임베딩)
 *   - verifyCapturedVoiceProfile(patientId: String) → Map  (실제 임베딩)
 */
class NativeSpeakerVerificationBridge(
    private val context: Context,
    private val binaryMessenger: BinaryMessenger,
) {
    companion object {
        private const val CHANNEL = "armi/native_speaker_verification"
        private const val TAG = "NativeSpeakerVerBridge"
    }

    private val service = NativeSpeakerVerificationService(context)
    private val audioCapture = NativeAudioCaptureService(context)
    private val mainHandler = Handler(Looper.getMainLooper())

    fun register() {
        MethodChannel(binaryMessenger, CHANNEL).setMethodCallHandler { call, result ->
            Log.d(TAG, "method=${call.method}")
            try {
                when (call.method) {
                    "initializeSpeakerVerification" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        val ok = service.initialize(patientId)
                        result.success(ok)
                    }

                    "getSpeakerVerificationStatus" -> {
                        result.success(service.getStatus())
                    }

                    "hasVoiceProfile" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        service.initialize(patientId)
                        result.success(service.hasProfile())
                    }

                    "hasEmbeddingVoiceProfile" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        service.initialize(patientId)
                        result.success(service.hasEmbeddingProfile())
                    }

                    "enrollSamplesVoiceProfile" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        val samplesBytes = call.argument<ByteArray>("samples")
                        val sampleRate = call.argument<Int>("sampleRate") ?: 16000
                        if (samplesBytes == null) {
                            result.error("INVALID_ARGUMENT", "samples is required", null)
                            return@setMethodCallHandler
                        }
                        Thread(Thread.currentThread().threadGroup, {
                            try {
                                val samples = bytesToFloats(samplesBytes)
                                val durationMs = samples.size.toLong() * 1000L / sampleRate
                                val rms = computeRms(samples)
                                service.initialize(patientId)
                                val success = service.enrollCaptured(
                                    patientId = patientId,
                                    samples = samples,
                                    sampleRate = sampleRate,
                                    durationMs = durationMs,
                                    rms = rms,
                                )
                                Log.d(TAG, "enrollSamplesVoiceProfile patientId=$patientId success=$success sampleCount=${samples.size}")
                                mainHandler.post {
                                    result.success(mapOf(
                                        "success" to success,
                                        "sampleCount" to samples.size,
                                        "durationMs" to durationMs,
                                        "rms" to rms,
                                    ))
                                }
                            } catch (e: Exception) {
                                Log.e(TAG, "enrollSamplesVoiceProfile error: $e")
                                mainHandler.post { result.error("ENROLL_FAILED", e.message, null) }
                            }
                        }, "armi-enroll").apply { isDaemon = true }.start()
                    }

                    "verifySamplesVoiceProfile" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        val samplesBytes = call.argument<ByteArray>("samples")
                        val sampleRate = call.argument<Int>("sampleRate") ?: 16000
                        if (samplesBytes == null) {
                            result.error("INVALID_ARGUMENT", "samples is required", null)
                            return@setMethodCallHandler
                        }
                        Thread(Thread.currentThread().threadGroup, {
                            try {
                                val samples = bytesToFloats(samplesBytes)
                                val durationMs = samples.size.toLong() * 1000L / sampleRate
                                val rms = computeRms(samples)
                                service.initialize(patientId)
                                val verifyResult = service.verifyCaptured(
                                    patientId = patientId,
                                    samples = samples,
                                    sampleRate = sampleRate,
                                    durationMs = durationMs,
                                    rms = rms,
                                )
                                Log.d(TAG, "verifySamplesVoiceProfile patientId=$patientId accepted=${verifyResult.accepted} score=${verifyResult.score}")
                                mainHandler.post {
                                    result.success(verifyResult.toMap() + mapOf(
                                        "sampleCount" to samples.size,
                                        "durationMs" to durationMs,
                                        "rms" to rms,
                                    ))
                                }
                            } catch (e: Exception) {
                                Log.e(TAG, "verifySamplesVoiceProfile error: $e")
                                mainHandler.post { result.error("VERIFY_FAILED", e.message, null) }
                            }
                        }, "armi-verify").apply { isDaemon = true }.start()
                    }

                    "clearVoiceProfile" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        service.initialize(patientId)
                        service.clearProfile()
                        result.success(null)
                    }

                    "enrollVoiceProfileStub" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        service.initialize(patientId)
                        val r = service.enrollStub()
                        result.success(r.toMap())
                    }

                    "verifyVoiceProfileStub" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        service.initialize(patientId)
                        val r = service.verifyStub()
                        result.success(r.toMap())
                    }

                    "startNativeAudioCapture" -> {
                        // preferMic=true: SpeechRecognizer와 동시 실행 시 VOICE_RECOGNITION 충돌 방지
                        val preferMic = call.argument<Boolean>("preferMic") ?: false
                        val started = audioCapture.startCapture(preferMic = preferMic)
                        if (started) {
                            result.success(true)
                        } else {
                            // 권한 없음과 초기화 실패를 구분하기 위해 isCapturing 상태로 판별
                            val code = if (audioCapture.isCapturing()) {
                                "AUDIO_CAPTURE_START_FAILED"
                            } else {
                                "AUDIO_PERMISSION_DENIED"
                            }
                            result.error(code, "startCapture returned false", null)
                        }
                    }

                    "stopNativeAudioCapture" -> {
                        // stopCapture()는 join(2000) 포함 → 백그라운드 스레드에서 실행 후 메인 스레드로 복귀
                        Thread(Thread.currentThread().threadGroup, {
                            try {
                                val captureResult = audioCapture.stopCapture()
                                mainHandler.post { result.success(captureResult.toMetadataMap()) }
                            } catch (e: Exception) {
                                Log.e(TAG, "stopNativeAudioCapture error: $e")
                                mainHandler.post {
                                    result.error("AUDIO_CAPTURE_STOP_FAILED", e.message, null)
                                }
                            }
                        }, "armi-audio-stop").apply { isDaemon = true }.start()
                    }

                    "getNativeAudioCaptureStatus" -> {
                        result.success(audioCapture.getStatus())
                    }

                    "saveLastCapturedWav" -> {
                        val captured = audioCapture.getLastResult()
                        if (captured == null || captured.samples.isEmpty()) {
                            result.error("NO_CAPTURED_AUDIO", "No captured audio to save", null)
                        } else {
                            val path = audioCapture.saveAsWav(captured.samples, captured.sampleRate)
                            if (path != null) {
                                result.success(path)
                            } else {
                                result.error("WAV_SAVE_FAILED", "wav write failed", null)
                            }
                        }
                    }

                    "enrollCapturedVoiceProfileStub" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        Log.d(TAG, "enrollCapturedVoiceProfileStub patientId=$patientId")
                        val captured = audioCapture.getLastResult()
                        if (captured == null) {
                            Log.w(TAG, "no captured audio")
                            result.error("NO_CAPTURED_AUDIO", "No captured audio available", null)
                            return@setMethodCallHandler
                        }
                        service.initialize(patientId)
                        val success = service.enrollCapturedStub(
                            patientId = patientId,
                            samples = captured.samples,
                            sampleRate = captured.sampleRate,
                            durationMs = captured.durationMs,
                            rms = captured.rms,
                        )
                        result.success(mapOf(
                            "success" to success,
                            "sampleCount" to captured.sampleCount,
                            "durationMs" to captured.durationMs,
                            "rms" to captured.rms,
                        ))
                    }

                    "verifyCapturedVoiceProfileStub" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        Log.d(TAG, "verifyCapturedVoiceProfileStub patientId=$patientId")
                        val captured = audioCapture.getLastResult()
                        if (captured == null) {
                            Log.w(TAG, "no captured audio")
                            result.error("NO_CAPTURED_AUDIO", "No captured audio available", null)
                            return@setMethodCallHandler
                        }
                        service.initialize(patientId)
                        val verifyResult = service.verifyCapturedStub(
                            patientId = patientId,
                            samples = captured.samples,
                            sampleRate = captured.sampleRate,
                            durationMs = captured.durationMs,
                            rms = captured.rms,
                        )
                        result.success(verifyResult.toMap() + mapOf(
                            "sampleCount" to captured.sampleCount,
                            "durationMs" to captured.durationMs,
                            "rms" to captured.rms,
                        ))
                    }

                    "enrollCapturedVoiceProfile" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        Log.d(TAG, "enrollCapturedVoiceProfile patientId=$patientId")
                        val captured = audioCapture.getLastResult()
                        if (captured == null) {
                            Log.w(TAG, "no captured audio")
                            result.error("NO_CAPTURED_AUDIO", "No captured audio available", null)
                            return@setMethodCallHandler
                        }
                        service.initialize(patientId)
                        val success = service.enrollCaptured(
                            patientId = patientId,
                            samples = captured.samples,
                            sampleRate = captured.sampleRate,
                            durationMs = captured.durationMs,
                            rms = captured.rms,
                        )
                        result.success(mapOf(
                            "success" to success,
                            "sampleCount" to captured.sampleCount,
                            "durationMs" to captured.durationMs,
                            "rms" to captured.rms,
                        ))
                    }

                    "verifyCapturedVoiceProfile" -> {
                        val patientId = requirePatientId(call.argument("patientId"), result) ?: return@setMethodCallHandler
                        Log.d(TAG, "verifyCapturedVoiceProfile patientId=$patientId")
                        val captured = audioCapture.getLastResult()
                        if (captured == null) {
                            Log.w(TAG, "no captured audio")
                            result.error("NO_CAPTURED_AUDIO", "No captured audio available", null)
                            return@setMethodCallHandler
                        }
                        service.initialize(patientId)
                        val verifyResult = service.verifyCaptured(
                            patientId = patientId,
                            samples = captured.samples,
                            sampleRate = captured.sampleRate,
                            durationMs = captured.durationMs,
                            rms = captured.rms,
                        )
                        result.success(verifyResult.toMap() + mapOf(
                            "sampleCount" to captured.sampleCount,
                            "durationMs" to captured.durationMs,
                            "rms" to captured.rms,
                        ))
                    }

                    "captureWithVad" -> {
                        val maxMs = call.argument<Int>("maxMs") ?: 6000
                        val minMs = call.argument<Int>("minMs") ?: 800
                        val silenceMs = call.argument<Int>("silenceMs") ?: 1000
                        val rmsThreshold = (call.argument<Double>("rmsThreshold") ?: 0.01).toFloat()
                        Thread(Thread.currentThread().threadGroup, {
                            try {
                                val r = audioCapture.captureWithVad(
                                    maxMs = maxMs,
                                    minMs = minMs,
                                    silenceMs = silenceMs,
                                    rmsThreshold = rmsThreshold,
                                )
                                mainHandler.post { result.success(r.toMetadataMap()) }
                            } catch (e: Exception) {
                                Log.e(TAG, "captureWithVad error: $e")
                                mainHandler.post { result.error("VAD_CAPTURE_FAILED", e.message, null) }
                            }
                        }, "armi-vad-capture").apply { isDaemon = true }.start()
                    }

                    "getLastCapturedLinear16" -> {
                        val bytes = audioCapture.getLastCapturedLinear16()
                        if (bytes != null) {
                            result.success(bytes)
                        } else {
                            result.error("NO_CAPTURED_AUDIO", "No captured audio available", null)
                        }
                    }

                    else -> result.notImplemented()
                }
            } catch (e: Exception) {
                Log.e(TAG, "method=${call.method} error: $e")
                result.error("INTERNAL_ERROR", e.message, null)
            }
        }
        Log.d(TAG, "registered channel=$CHANNEL")
    }

    // ── Private ────────────────────────────────────────────────────

    private fun requirePatientId(id: String?, result: MethodChannel.Result): String? {
        if (id.isNullOrBlank()) {
            result.error("INVALID_ARGUMENT", "patientId is required", null)
            return null
        }
        return id
    }

    /**
     * Float32 little-endian ByteArray를 FloatArray로 변환한다.
     * Flutter의 Float32List.buffer.asUint8List() 와 대응된다.
     */
    private fun bytesToFloats(bytes: ByteArray): FloatArray {
        val buf = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        return FloatArray(buf.limit()) { buf.get() }
    }

    /** RMS 에너지를 계산한다. */
    private fun computeRms(samples: FloatArray): Float {
        if (samples.isEmpty()) return 0f
        var sum = 0.0
        for (s in samples) sum += s * s.toDouble()
        return sqrt(sum / samples.size).toFloat()
    }
}

private fun NativeVerificationResult.toMap(): Map<String, Any?> = mapOf(
    "accepted" to accepted,
    "score" to score,
    "threshold" to threshold,
    "reason" to reason,
)
