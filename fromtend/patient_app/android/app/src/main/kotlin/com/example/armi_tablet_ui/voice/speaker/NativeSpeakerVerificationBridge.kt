package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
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
