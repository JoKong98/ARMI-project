package com.example.armi_tablet_ui.voice

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.os.Build
import android.os.IBinder
import android.util.Log
import androidx.core.app.NotificationCompat

/**
 * ARMI 웨이크워드 포그라운드 서비스.
 *
 * WakeWordDetector를 직접 소유하여, 앱이 백그라운드로 내려가거나
 * 시스템이 MainActivity를 종료해도 감지 루프가 유지된다.
 *
 * 감지 이벤트는 BROADCAST_ACTION 브로드캐스트로 MainActivity에 전달된다.
 *
 * 제어 흐름:
 *   startService(intent.action = ACTION_START)  → 감지 시작
 *   startService(intent.action = ACTION_PAUSE)  → 일시 정지
 *   startService(intent.action = ACTION_RESUME) → 재개
 *   startService(intent.action = ACTION_STOP)   → 중단 (stopService도 함께 호출)
 *
 * START_STICKY → 시스템 킬 후 인텐트 없이 재시작 시 detector도 자동 재시작.
 */
class WakeWordService : Service() {

    companion object {
        private const val TAG = "WakeWordService"
        private const val NOTIFICATION_ID = 9001
        private const val CHANNEL_ID = "armi_wake_word_channel"
        private const val CHANNEL_NAME = "ARMI 호출 대기"

        // Intent actions (MainActivity → Service 제어)
        const val ACTION_START  = "armi.wakeword.START"
        const val ACTION_PAUSE  = "armi.wakeword.PAUSE"
        const val ACTION_RESUME = "armi.wakeword.RESUME"
        const val ACTION_STOP   = "armi.wakeword.STOP"

        // Broadcast (Service → MainActivity 이벤트 전달)
        const val BROADCAST_ACTION       = "armi.wakeword.DETECTED"
        const val EXTRA_RAW_TEXT         = "rawText"
        const val EXTRA_WAKE_WORD        = "wakeWord"
        const val EXTRA_COMMAND_TEXT     = "commandText"
        const val EXTRA_AUDIO_BYTES      = "audioBytes"
    }

    private var detector: WakeWordDetector? = null

    override fun onCreate() {
        super.onCreate()
        Log.d(TAG, "onCreate")
        createNotificationChannel()
        startForegroundWithNotification()

        detector = WakeWordDetector(applicationContext) { result ->
            Log.d(TAG, "[WakeWord] detected raw='${result.rawText}' cmd='${result.commandText}'")
            val intent = Intent(BROADCAST_ACTION).apply {
                putExtra(EXTRA_RAW_TEXT,     result.rawText)
                putExtra(EXTRA_WAKE_WORD,    result.wakeWord ?: "")
                putExtra(EXTRA_COMMAND_TEXT, result.commandText ?: "")
                putExtra(EXTRA_AUDIO_BYTES,  result.audioBytes)
                setPackage(packageName) // 같은 패키지만 수신 (보안)
            }
            sendBroadcast(intent)
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val action = intent?.action
        Log.d(TAG, "onStartCommand action=$action")
        when (action) {
            ACTION_START  -> detector?.start()
            ACTION_PAUSE  -> detector?.pause()
            ACTION_RESUME -> detector?.resume()
            ACTION_STOP   -> detector?.stop()
            else          -> detector?.start() // START_STICKY 재시작 시 intent=null → 자동 재개
        }
        return START_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onDestroy() {
        Log.d(TAG, "onDestroy")
        detector?.stop()
        detector = null
        super.onDestroy()
    }

    // ── 알림 ─────────────────────────────────────────────────────

    private fun createNotificationChannel() {
        val channel = NotificationChannel(
            CHANNEL_ID,
            CHANNEL_NAME,
            NotificationManager.IMPORTANCE_LOW,
        ).apply {
            description = "ARMI 음성 호출 대기 중"
            setShowBadge(false)
        }
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(channel)
    }

    private fun startForegroundWithNotification() {
        val notification = buildNotification()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(
                NOTIFICATION_ID,
                notification,
                android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE,
            )
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    private fun buildNotification(): Notification {
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("ARMI 호출 대기 중")
            .setContentText("'아미야'라고 말씀해 주세요")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setOngoing(true)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .build()
    }
}
