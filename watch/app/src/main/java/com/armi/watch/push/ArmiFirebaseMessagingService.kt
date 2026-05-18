package com.armi.watch.push

import android.content.Context
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.util.Log
import com.armi.watch.ArmiWatchApplication
import com.armi.watch.data.ArmiRepository
import com.armi.watch.data.model.PRIORITY_EMERGENCY
import com.armi.watch.util.WatchHaptics
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import java.util.Locale
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

class ArmiFirebaseMessagingService : FirebaseMessagingService() {
    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNewToken(token: String) {
        Log.d(TAG_PUSH, "FCM token refreshed: length=${token.length}")
        serviceScope.launch {
            runCatching {
                repository().registerWatchFcmToken(token)
            }.onFailure { throwable ->
                Log.w(TAG_PUSH, "FCM token registration skipped", throwable)
            }
        }
    }

    override fun onMessageReceived(message: RemoteMessage) {
        Log.d(
            TAG_PUSH,
            "Raw push received: " +
                "messageId=${message.messageId}, " +
                "from=${message.from}, " +
                "data=${message.data}, " +
                "notification=${message.notification}, " +
                "priority=${message.priority}, " +
                "originalPriority=${message.originalPriority}",
        )

        val call = PushNurseCall.fromRemoteData(message.data)
        if (call == null) {
            Log.w(TAG_PUSH, "Push parse failed: data=${message.data}")
            return
        }

        Log.d(TAG_PUSH, "Push parsed: id=${call.nurseCallId} priority=${call.priority}")
        WatchNotificationHelper.showCallNotification(this, call)
        Log.d(TAG_PUSH, "Notification dispatch requested: id=${call.nurseCallId}")

        if (call.priority == PRIORITY_EMERGENCY) {
            WatchHaptics.vibrateEmergencyCall(this)
        } else {
            WatchHaptics.vibrateNormalCall(this)
        }

        if (WatchAlertConfig.ENABLE_TTS_ALERT) {
            speakAlert(call)
        }
    }

    private fun repository(): ArmiRepository {
        return (application as ArmiWatchApplication).repository
    }

    private fun speakAlert(call: PushNurseCall) {
        runCatching {
            var textToSpeech: TextToSpeech? = null
            textToSpeech = TextToSpeech(applicationContext) { status ->
                if (status != TextToSpeech.SUCCESS) {
                    Log.w(TAG_TTS, "TTS init failed: status=$status")
                    textToSpeech?.shutdown()
                    return@TextToSpeech
                }

                textToSpeech?.language = Locale.KOREAN
                textToSpeech?.setOnUtteranceProgressListener(
                    object : UtteranceProgressListener() {
                        override fun onStart(utteranceId: String?) = Unit

                        override fun onDone(utteranceId: String?) {
                            textToSpeech?.shutdown()
                        }

                        override fun onError(utteranceId: String?) {
                            textToSpeech?.shutdown()
                        }
                    },
                )

                val speech = buildAlertSpeech(call)
                Log.d(TAG_TTS, "Speaking push alert: $speech")
                textToSpeech?.speak(speech, TextToSpeech.QUEUE_FLUSH, null, "armi-watch-push")
            }
        }.onFailure { throwable ->
            Log.w(TAG_TTS, "TTS failed", throwable)
        }
    }

    private fun buildAlertSpeech(call: PushNurseCall): String {
        val location = buildString {
            append(call.roomCode?.takeIf { it.isNotBlank() } ?: "미지정")
            append("호 ")
            append(call.bedNumber?.takeIf { it.isNotBlank() } ?: "미지정")
            append("침상")
        }

        return call.requestText?.takeIf { it.isNotBlank() }?.let { requestText ->
            "$location ${call.patientName} 환자, $requestText"
        } ?: if (call.priority == PRIORITY_EMERGENCY) {
            "$location ${call.patientName} 환자 긴급 호출입니다."
        } else {
            "$location ${call.patientName} 환자 간호사 호출입니다."
        }
    }

    companion object {
        private const val TAG_PUSH = "ARMI_WATCH_PUSH"
        private const val TAG_TTS = "ARMI_WATCH_TTS"
    }
}

fun registerWatchPushToken(
    context: Context,
    repository: ArmiRepository,
) {
    val firebaseReady = runCatching {
        FirebaseApp.getApps(context).isNotEmpty()
    }.getOrDefault(false)

    if (!firebaseReady) {
        Log.w(
            "ARMI_WATCH_PUSH",
            "Firebase token fetch skipped because FirebaseApp is not initialized. " +
                "Place google-services.json under watch/app and reinstall the app.",
        )
        return
    }

    runCatching {
        FirebaseMessaging.getInstance().token
            .addOnSuccessListener { token ->
                CoroutineScope(SupervisorJob() + Dispatchers.IO).launch {
                    runCatching {
                        repository.registerWatchFcmToken(token)
                    }.onFailure { throwable ->
                        Log.w("ARMI_WATCH_PUSH", "FCM token registration failed", throwable)
                    }
                }
            }
            .addOnFailureListener { throwable ->
                Log.w("ARMI_WATCH_PUSH", "FCM token fetch failed", throwable)
            }
    }.onFailure { throwable ->
        Log.w(
            "ARMI_WATCH_PUSH",
            "Firebase is not configured. google-services.json is required.",
            throwable,
        )
    }
}
