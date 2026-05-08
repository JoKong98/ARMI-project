package com.example.armi_tablet_ui.voice

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.util.Log

/**
 * Android SpeechRecognizer 기반의 키워드 감지 루프.
 * MainActivity 에서 생성·소유하며, 메인 스레드에서만 사용한다.
 *
 * 동작 흐름:
 *  start()  → SpeechRecognizer 루프 시작 (서비스 기동과 무관)
 *  pause()  → 현재 인식 중단 (루프 일시 정지)
 *  resume() → 루프 재개
 *  stop()   → 루프 완전 종료 및 리소스 해제
 *
 * Wake word 감지 시 [onDetected] 콜백이 메인 스레드에서 호출된다.
 * 연속 감지 방지를 위해 [DEBOUNCE_MS] 동안 재감지를 차단한다.
 */
class WakeWordDetector(
    private val context: Context,
    private val onDetected: () -> Unit,
) {
    companion object {
        private const val TAG = "WakeWordDetector"
        private const val DEBOUNCE_MS = 3_000L
        private const val RESTART_DELAY_MS = 300L
        private const val BUSY_RESTART_DELAY_MS = 1_000L

        private val WAKE_WORDS = listOf("아미야", "아 미야", "아미 야", "armiya", "amiya")
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private var recognizer: SpeechRecognizer? = null

    // 세션 카운터: 오래된 콜백을 무시하기 위한 토큰
    private var sessionId = 0

    private var isRunning = false
    private var isPaused = false
    private var lastDetectedMs = 0L

    // ── 공개 제어 API ─────────────────────────────────────────────

    fun start() {
        mainHandler.post {
            if (isRunning) return@post
            isRunning = true
            isPaused = false
            startLoop()
        }
    }

    fun pause() {
        mainHandler.post {
            if (!isRunning || isPaused) return@post
            isPaused = true
            sessionId++          // 현재 루프 콜백 무효화
            destroyRecognizer()
            Log.d(TAG, "paused")
        }
    }

    fun resume() {
        mainHandler.post {
            if (!isRunning) return@post
            if (!isPaused) return@post
            isPaused = false
            startLoop()
            Log.d(TAG, "resumed")
        }
    }

    fun stop() {
        mainHandler.post {
            isRunning = false
            isPaused = false
            sessionId++
            destroyRecognizer()
            mainHandler.removeCallbacksAndMessages(null)
            Log.d(TAG, "stopped")
        }
    }

    // ── 내부 루프 ─────────────────────────────────────────────────

    private fun startLoop() {
        if (!isRunning || isPaused) return

        destroyRecognizer()

        if (!SpeechRecognizer.isRecognitionAvailable(context)) {
            Log.w(TAG, "SpeechRecognition not available")
            return
        }

        val currentSession = ++sessionId
        val rec = SpeechRecognizer.createSpeechRecognizer(context)
        recognizer = rec

        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM,
            )
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ko-KR")
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_MINIMUM_LENGTH_MILLIS, 1_000L)
            putExtra(
                RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS,
                1_500L,
            )
            putExtra(
                RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS,
                1_200L,
            )
        }

        rec.setRecognitionListener(object : RecognitionListener {

            override fun onReadyForSpeech(params: Bundle?) {
                Log.v(TAG, "onReadyForSpeech session=$currentSession")
            }

            override fun onBeginningOfSpeech() {}

            override fun onRmsChanged(rmsdB: Float) {}

            override fun onBufferReceived(buffer: ByteArray?) {}

            override fun onEndOfSpeech() {
                Log.v(TAG, "onEndOfSpeech session=$currentSession")
            }

            override fun onError(error: Int) {
                if (currentSession != sessionId || !isRunning || isPaused) return
                Log.d(TAG, "onError=$error session=$currentSession")

                val delayMs = if (error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY) {
                    destroyRecognizer()
                    BUSY_RESTART_DELAY_MS
                } else {
                    RESTART_DELAY_MS
                }
                mainHandler.postDelayed({ startLoop() }, delayMs)
            }

            override fun onResults(results: Bundle?) {
                if (currentSession != sessionId || !isRunning || isPaused) return

                val text = results
                    ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    ?.firstOrNull()
                    ?.trim()
                    ?.lowercase()
                    ?: ""

                Log.d(TAG, "onResults='$text' session=$currentSession")

                if (containsWakeWord(text)) {
                    handleDetection()
                } else {
                    mainHandler.postDelayed({ startLoop() }, RESTART_DELAY_MS)
                }
            }

            override fun onPartialResults(partialResults: Bundle?) {
                if (currentSession != sessionId || !isRunning || isPaused) return

                val text = partialResults
                    ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    ?.firstOrNull()
                    ?.trim()
                    ?.lowercase()
                    ?: return

                if (containsWakeWord(text)) {
                    Log.d(TAG, "onPartialResults wake='$text' session=$currentSession")
                    // sessionId 증가로 이후 onResults/onError 콜백을 무효화
                    sessionId++
                    destroyRecognizer()
                    handleDetection()
                }
            }

            override fun onEvent(eventType: Int, params: Bundle?) {}
        })

        rec.startListening(intent)
        Log.d(TAG, "startListening session=$currentSession")
    }

    private fun handleDetection() {
        val now = System.currentTimeMillis()
        if (now - lastDetectedMs < DEBOUNCE_MS) {
            Log.d(TAG, "detection debounced")
            mainHandler.postDelayed({ startLoop() }, RESTART_DELAY_MS)
            return
        }
        lastDetectedMs = now
        Log.d(TAG, "wake word DETECTED")
        onDetected()
        // 디바운스 시간 이후 루프 재시작
        mainHandler.postDelayed({ startLoop() }, DEBOUNCE_MS)
    }

    private fun containsWakeWord(text: String): Boolean {
        return WAKE_WORDS.any { word -> text.contains(word) }
    }

    private fun destroyRecognizer() {
        try {
            recognizer?.cancel()
        } catch (e: Exception) {
            Log.w(TAG, "cancel failed: $e")
        }
        try {
            recognizer?.destroy()
        } catch (e: Exception) {
            Log.w(TAG, "destroy failed: $e")
        }
        recognizer = null
    }
}
