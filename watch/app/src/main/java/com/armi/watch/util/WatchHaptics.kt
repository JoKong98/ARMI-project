package com.armi.watch.util

import android.content.Context
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.util.Log

object WatchHaptics {
    private const val TAG_HAPTIC = "ARMI_WATCH_HAPTIC"

    fun vibrateNormalCall(context: Context) {
        vibrate(context, longArrayOf(0, 100))
    }

    fun vibrateEmergencyCall(context: Context) {
        vibrate(context, longArrayOf(0, 200, 100, 200, 100, 300))
    }

    fun vibrateActionSuccess(context: Context) {
        vibrate(context, longArrayOf(0, 70))
    }

    private fun vibrate(context: Context, pattern: LongArray) {
        try {
            val vibrator = context.defaultVibrator() ?: return
            if (!vibrator.hasVibrator()) {
                return
            }

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                vibrator.vibrate(VibrationEffect.createWaveform(pattern, -1))
            } else {
                @Suppress("DEPRECATION")
                vibrator.vibrate(pattern, -1)
            }
        } catch (exception: SecurityException) {
            Log.w(TAG_HAPTIC, "Haptic failed", exception)
        } catch (exception: Exception) {
            Log.w(TAG_HAPTIC, "Haptic failed", exception)
        }
    }

    private fun Context.defaultVibrator(): Vibrator? {
        return try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                getSystemService(VibratorManager::class.java)?.defaultVibrator
            } else {
                @Suppress("DEPRECATION")
                getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator
            }
        } catch (exception: Exception) {
            Log.w(TAG_HAPTIC, "Haptic failed", exception)
            null
        }
    }
}
