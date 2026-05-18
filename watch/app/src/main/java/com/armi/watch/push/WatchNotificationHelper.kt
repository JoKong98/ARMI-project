package com.armi.watch.push

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import com.armi.watch.MainActivity
import com.armi.watch.data.model.PRIORITY_EMERGENCY
import com.armi.watch.data.model.locationLabel

object WatchNotificationHelper {
    fun showCallNotification(
        context: Context,
        call: PushNurseCall,
    ) {
        runCatching {
            createChannelIfNeeded(context)

            val intent = call.putExtras(
                Intent(context, MainActivity::class.java).apply {
                    flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP
                },
            )

            val pendingIntent = PendingIntent.getActivity(
                context,
                call.nurseCallId.toInt(),
                intent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )

            val title = if (call.priority == PRIORITY_EMERGENCY) {
                "🚨 긴급 호출"
            } else {
                "🔔 간호사 호출"
            }

            val content = buildString {
                append(call.toNurseCallItem().locationLabel())
                append(" ")
                append(call.patientName)
                append(" 환자")
                call.requestText?.takeIf { it.isNotBlank() }?.let {
                    append("\n")
                    append(it)
                }
            }

            val notification = NotificationCompat.Builder(context, WatchAlertConfig.CHANNEL_ID)
                .setSmallIcon(android.R.drawable.ic_dialog_info)
                .setContentTitle(title)
                .setContentText(content)
                .setStyle(NotificationCompat.BigTextStyle().bigText(content))
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setCategory(NotificationCompat.CATEGORY_ALARM)
                .setAutoCancel(true)
                .setContentIntent(pendingIntent)
                .build()

            Log.d(
                TAG_PUSH,
                "Notification ready: id=${call.nurseCallId}, channel=${WatchAlertConfig.CHANNEL_ID}, title=$title",
            )
            NotificationManagerCompat.from(context).notify(call.nurseCallId.toInt(), notification)
            Log.d(TAG_PUSH, "Notification displayed: id=${call.nurseCallId}")
        }.onFailure { throwable ->
            Log.w(TAG_PUSH, "Notification publish failed", throwable)
        }
    }

    private fun createChannelIfNeeded(context: Context) {
        runCatching {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
                return
            }

            val manager = context.getSystemService(NotificationManager::class.java) ?: return
            val channel = NotificationChannel(
                WatchAlertConfig.CHANNEL_ID,
                WatchAlertConfig.CHANNEL_NAME,
                NotificationManager.IMPORTANCE_HIGH,
            ).apply {
                description = "환자 호출 알림"
                enableVibration(true)
            }
            manager.createNotificationChannel(channel)
            Log.d(TAG_PUSH, "Notification channel ready: id=${channel.id}")
        }.onFailure { throwable ->
            Log.w(TAG_PUSH, "Notification channel creation failed", throwable)
        }
    }

    private const val TAG_PUSH = "ARMI_WATCH_PUSH"
}
