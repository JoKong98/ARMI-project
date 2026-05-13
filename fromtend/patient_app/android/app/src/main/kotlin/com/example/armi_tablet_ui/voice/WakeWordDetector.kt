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
import java.io.ByteArrayOutputStream

/** wake word 감지 결과 및 함께 발화된 명령어 텍스트 */
data class WakeWordParseResult(
    val detected: Boolean,
    val rawText: String,
    val wakeWord: String?,
    val commandText: String?,
    /** onBufferReceived 로 캡처된 PCM 16-bit 16kHz 모노 오디오 (없으면 null) */
    val audioBytes: ByteArray? = null,
) {
    // ByteArray는 구조적 equals/hashCode가 자동 생성되지 않으므로 명시
    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (other !is WakeWordParseResult) return false
        return detected == other.detected &&
            rawText == other.rawText &&
            wakeWord == other.wakeWord &&
            commandText == other.commandText &&
            (audioBytes contentEquals other.audioBytes)
    }

    override fun hashCode(): Int {
        var result = detected.hashCode()
        result = 31 * result + rawText.hashCode()
        result = 31 * result + (wakeWord?.hashCode() ?: 0)
        result = 31 * result + (commandText?.hashCode() ?: 0)
        result = 31 * result + (audioBytes?.contentHashCode() ?: 0)
        return result
    }
}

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
    private val onDetected: (WakeWordParseResult) -> Unit,
) {
    companion object {
        private const val TAG = "WakeWordDetector"
        private const val DEBOUNCE_MS = 3_000L
        private const val RESTART_DELAY_MS = 300L
        private const val BUSY_RESTART_DELAY_MS = 1_000L
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private var recognizer: SpeechRecognizer? = null

    // 세션 카운터: 오래된 콜백을 무시하기 위한 토큰
    private var sessionId = 0

    // 발화 오디오 버퍼 (onBufferReceived → PCM 16-bit 16kHz 모노)
    private val audioBuffer = ByteArrayOutputStream()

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
                audioBuffer.reset()   // 세션마다 버퍼 초기화
            }

            override fun onBeginningOfSpeech() {}

            override fun onRmsChanged(rmsdB: Float) {}

            override fun onBufferReceived(buffer: ByteArray?) {
                // PCM 오디오를 버퍼에 누적 (기기/구현에 따라 호출 안 될 수 있음)
                buffer?.let { audioBuffer.write(it) }
            }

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

                val parseResult = parseWakeWordCommand(text)
                if (parseResult.detected) {
                    handleDetection(parseResult)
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

                val parseResult = parseWakeWordCommand(text)
                if (parseResult.detected) {
                    if (parseResult.commandText != null) {
                        // 뒤에 명령어가 붙어 있으면 최종 결과까지 대기 (commandText 완성 후 전달)
                        Log.d(TAG, "onPartialResults wake+cmd='$text' waiting final session=$currentSession")
                    } else {
                        // wake word만 있으면 조기 취소 → 빠른 응답
                        Log.d(TAG, "onPartialResults wake='$text' session=$currentSession")
                        sessionId++
                        destroyRecognizer()
                        handleDetection(parseResult)
                    }
                }
            }

            override fun onEvent(eventType: Int, params: Bundle?) {}
        })

        rec.startListening(intent)
        Log.d(TAG, "startListening session=$currentSession")
    }

    private fun handleDetection(parseResult: WakeWordParseResult) {
        val now = System.currentTimeMillis()
        if (now - lastDetectedMs < DEBOUNCE_MS) {
            Log.d(TAG, "detection debounced")
            mainHandler.postDelayed({ startLoop() }, RESTART_DELAY_MS)
            return
        }
        lastDetectedMs = now

        // 버퍼에 쌓인 발화 오디오 (없으면 null — 기기가 onBufferReceived 미지원)
        val capturedBytes = audioBuffer.toByteArray().takeIf { it.isNotEmpty() }
        Log.d(TAG, "[WakeWord] DETECTED raw='${parseResult.rawText}' commandText='${parseResult.commandText}' audioBytes=${capturedBytes?.size ?: 0}")

        onDetected(parseResult.copy(audioBytes = capturedBytes))
        // 디바운스 시간 이후 루프 재시작
        mainHandler.postDelayed({ startLoop() }, DEBOUNCE_MS)
    }

    /**
     * wake word 포함 여부를 판단하고 뒤따르는 commandText를 추출한다.
     *
     * - 명시적 패턴 목록에서 순서대로 검색 (첫 번째 매칭 사용)
     * - 매칭 실패 시 공백 제거 후 재시도 (STT 공백 삽입 대응)
     * - commandText: wake word 이후 텍스트, 없으면 null
     */
    private fun parseWakeWordCommand(text: String): WakeWordParseResult {
        val raw = text.trim()
        if (raw.isEmpty()) return WakeWordParseResult(false, text, null, null)

        val wakeWords = listOf("아미야", "아니야", "아미아", "아미 야", "아 미야", "armiya", "amiya")
        for (word in wakeWords) {
            val index = raw.indexOf(word)
            if (index >= 0) {
                val after = raw.substring(index + word.length)
                    .trim()
                    .trimStart(',', '.', '!', '?')
                    .trim()
                val commandText = after.ifEmpty { null }
                Log.d(TAG, "[WakeWord] parsed wakeWord='$word' commandText='$commandText'")
                return WakeWordParseResult(true, raw, word, commandText)
            }
        }

        // 공백 제거 후 재시도 — commandText 추출 불가이므로 commandText=null
        val normalized = raw.replace(" ", "")
        val normalizedWakeWords = listOf("아미야", "아니야", "아미아", "armiya", "amiya")
        for (word in normalizedWakeWords) {
            if (normalized.contains(word)) {
                Log.d(TAG, "[WakeWord] normalized match wakeWord='$word' commandText=null")
                return WakeWordParseResult(true, raw, word, null)
            }
        }

        return WakeWordParseResult(false, text, null, null)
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
