package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.Log
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodChannel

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
                        val started = audioCapture.startCapture()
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
}

private fun NativeVerificationResult.toMap(): Map<String, Any?> = mapOf(
    "accepted" to accepted,
    "score" to score,
    "threshold" to threshold,
    "reason" to reason,
)
