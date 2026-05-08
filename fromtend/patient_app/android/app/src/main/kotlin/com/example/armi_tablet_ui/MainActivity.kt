package com.example.armi_tablet_ui

import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.util.Log
import com.example.armi_tablet_ui.voice.WakeWordDetector
import com.example.armi_tablet_ui.voice.WakeWordService
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodChannel
import java.util.Locale

class MainActivity : FlutterActivity() {

    companion object {
        private const val CHANNEL = "armi/native_voice"
        private const val WAKE_WORD_METHOD_CHANNEL = "armi/wake_word"
        private const val WAKE_WORD_EVENT_CHANNEL = "armi/wake_word_events"
        private const val TAG = "ArmiNativeVoice"
    }

    // ── Wake Word ─────────────────────────────────────────────────
    private var wakeWordDetector: WakeWordDetector? = null
    private var wakeWordEventSink: EventChannel.EventSink? = null
    private var wakeWordServiceStarted = false

    // ── TTS ──────────────────────────────────────────────────────
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var utteranceCounter = 0
    private var pendingSpeakResult: MethodChannel.Result? = null

    // ── STT ──────────────────────────────────────────────────────
    private var speechRecognizer: SpeechRecognizer? = null
    private var pendingListenResult: MethodChannel.Result? = null
    private var activeListenToken: Long = 0L   // 세션 토큰: 이전 콜백 무시용
    private var isNativeListening: Boolean = false
    private var latestPartialText: String? = null
    private var listenTimeoutHandler: Handler? = null

    private val mainHandler = Handler(Looper.getMainLooper())

    // ── MethodChannel 등록 ────────────────────────────────────────

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        MethodChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            CHANNEL,
        ).setMethodCallHandler { call, result ->
            when (call.method) {
                "initializeVoice" -> initializeVoice(result)
                "speak" -> {
                    val text = call.argument<String>("text") ?: ""
                    speak(text, result)
                }
                "listenOnce" -> {
                    val localeId = call.argument<String>("localeId") ?: "ko-KR"
                    val listenForMs = call.argument<Int>("listenForMs") ?: 8000
                    listenOnce(localeId, listenForMs, result)
                }
                "stopVoice" -> stopVoice(result)
                "disposeVoice" -> disposeVoice(result)
                else -> result.notImplemented()
            }
        }

        // ── Wake Word MethodChannel ───────────────────────────────
        MethodChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            WAKE_WORD_METHOD_CHANNEL,
        ).setMethodCallHandler { call, result ->
            when (call.method) {
                "startWakeWord" -> startWakeWord(result)
                "pauseWakeWord" -> pauseWakeWord(result)
                "resumeWakeWord" -> resumeWakeWord(result)
                "stopWakeWord" -> stopWakeWord(result)
                else -> result.notImplemented()
            }
        }

        // ── Wake Word EventChannel ────────────────────────────────
        EventChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            WAKE_WORD_EVENT_CHANNEL,
        ).setStreamHandler(object : EventChannel.StreamHandler {
            override fun onListen(arguments: Any?, events: EventChannel.EventSink?) {
                wakeWordEventSink = events
                Log.d(TAG, "[WakeWord] EventChannel onListen")
            }

            override fun onCancel(arguments: Any?) {
                wakeWordEventSink = null
                Log.d(TAG, "[WakeWord] EventChannel onCancel")
            }
        })
    }

    // ── 초기화 ────────────────────────────────────────────────────

    private fun initializeVoice(result: MethodChannel.Result) {
        initializeTts()
        // SpeechRecognizer는 listenOnce마다 새로 생성 — 여기서 미리 만들지 않는다
        result.success(null)
    }

    private fun initializeTts() {
        tts = TextToSpeech(this) { status ->
            if (status == TextToSpeech.SUCCESS) {
                val koreanLocale = Locale.forLanguageTag("ko-KR")
                val availability = tts?.isLanguageAvailable(koreanLocale)
                Log.d(TAG, "TTS ko-KR availability=$availability")
                val setResult = tts?.setLanguage(koreanLocale)
                Log.d(TAG, "TTS setLanguage result=$setResult")
                if (setResult == TextToSpeech.LANG_MISSING_DATA ||
                    setResult == TextToSpeech.LANG_NOT_SUPPORTED
                ) {
                    Log.w(TAG, "ko-KR not supported, falling back to system locale")
                }
                tts?.setSpeechRate(0.90f)
                tts?.setPitch(1.0f)
                // UtteranceProgressListener 콜백은 메인 스레드가 아니므로 mainHandler.post 필수
                tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                    override fun onStart(utteranceId: String?) {
                        Log.d(TAG, "[TTS] onStart utteranceId=$utteranceId")
                    }

                    override fun onDone(utteranceId: String?) {
                        Log.d(TAG, "[TTS] onDone utteranceId=$utteranceId")
                        mainHandler.post {
                            pendingSpeakResult?.success(null)
                            pendingSpeakResult = null
                        }
                    }

                    @Deprecated("Deprecated in Java")
                    override fun onError(utteranceId: String?) {
                        Log.e(TAG, "[TTS] onError utteranceId=$utteranceId")
                        mainHandler.post {
                            pendingSpeakResult?.error(
                                "TTS_ERROR",
                                "TTS onError utteranceId=$utteranceId",
                                null,
                            )
                            pendingSpeakResult = null
                        }
                    }
                })
                ttsReady = true
                Log.d(TAG, "TTS initialized successfully")
            } else {
                Log.e(TAG, "TTS initialization failed: $status")
            }
        }
    }

    // ── TTS speak ────────────────────────────────────────────────

    private fun speak(text: String, result: MethodChannel.Result) {
        if (!ttsReady || tts == null) {
            Log.w(TAG, "[TTS] not ready — skipping speak")
            result.success(null)
            return
        }

        // 이전 speak 결과가 남아 있으면 즉시 완료 처리
        pendingSpeakResult?.success(null)
        pendingSpeakResult = result

        val utteranceId = "armi_utterance_${++utteranceCounter}"
        Log.d(TAG, "[TTS] speak request utteranceId=$utteranceId text=$text")

        val speakResult = tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, utteranceId)
        if (speakResult == TextToSpeech.ERROR) {
            Log.e(TAG, "[TTS] speak() returned ERROR utteranceId=$utteranceId")
            pendingSpeakResult?.success(null)
            pendingSpeakResult = null
        }
    }

    // ── STT helpers ──────────────────────────────────────────────

    /**
     * 현재 SpeechRecognizer를 cancel → destroy → null 처리한다.
     * 반드시 메인 스레드에서 호출해야 한다.
     */
    private fun cleanupSpeechRecognizer() {
        listenTimeoutHandler?.removeCallbacksAndMessages(null)
        listenTimeoutHandler = null
        try {
            speechRecognizer?.cancel()
        } catch (e: Exception) {
            Log.w(TAG, "[STT] cleanup cancel failed: $e")
        }
        try {
            speechRecognizer?.destroy()
        } catch (e: Exception) {
            Log.w(TAG, "[STT] cleanup destroy failed: $e")
        }
        speechRecognizer = null
        isNativeListening = false
        latestPartialText = null
    }

    /**
     * listenOnce 결과를 정확히 1회만 Flutter로 전달한다.
     *
     * - token 불일치 → stale 콜백이므로 무시
     * - pendingListenResult가 없으면 이미 완료된 것이므로 무시
     * - recognizer cancel/destroy 후 null 처리
     * - errorCode가 null이면 success, 아니면 error 반환
     *
     * 반드시 메인 스레드에서 호출해야 한다.
     */
    private fun finishListeningOnce(
        token: Long,
        value: String?,
        errorCode: String? = null,
        errorMessage: String? = null,
    ) {
        if (token != activeListenToken) {
            Log.d(TAG, "[STT] finish ignored stale token=$token active=$activeListenToken")
            return
        }

        val pending = pendingListenResult ?: run {
            Log.d(TAG, "[STT] finish ignored: no pending result token=$token")
            return
        }

        // 결과를 먼저 null 처리해 중복 완료 방지
        pendingListenResult = null

        // timeout 핸들러 해제
        listenTimeoutHandler?.removeCallbacksAndMessages(null)
        listenTimeoutHandler = null

        Log.d(TAG, "[STT] finish token=$token value=$value errorCode=$errorCode")

        // recognizer cleanup
        try {
            speechRecognizer?.cancel()
        } catch (e: Exception) {
            Log.w(TAG, "[STT] finish cancel failed: $e")
        }
        try {
            speechRecognizer?.destroy()
        } catch (e: Exception) {
            Log.w(TAG, "[STT] finish destroy failed: $e")
        }
        speechRecognizer = null
        isNativeListening = false
        latestPartialText = null

        Log.d(TAG, "[STT] recognizer destroyed token=$token")

        // Flutter에 결과 전달
        if (errorCode != null) {
            pending.error(errorCode, errorMessage, null)
        } else {
            pending.success(value)
        }
    }

    // ── STT listenOnce ───────────────────────────────────────────

    private fun listenOnce(localeId: String, listenForMs: Int, result: MethodChannel.Result) {
        // 이미 STT 진행 중이면 busy 반환
        if (isNativeListening || pendingListenResult != null) {
            Log.w(TAG, "[STT] RECOGNIZER_BUSY — already listening token=$activeListenToken")
            result.error("RECOGNIZER_BUSY", "STT already in progress", null)
            return
        }

        // 이전 recognizer 완전 정리 후 새 세션 시작
        cleanupSpeechRecognizer()

        // 새 세션 토큰 발급
        activeListenToken += 1
        val token = activeListenToken

        pendingListenResult = result
        isNativeListening = true
        latestPartialText = null

        val normalizedLocale = localeId.replace('_', '-')

        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            Log.w(TAG, "[STT] recognition not available token=$token")
            finishListeningOnce(token, null)
            return
        }

        // listenOnce마다 새 recognizer 생성 (세션 오염 방지)
        val recognizer = SpeechRecognizer.createSpeechRecognizer(this)
        speechRecognizer = recognizer

        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, normalizedLocale)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, normalizedLocale)
            putExtra(RecognizerIntent.EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE, normalizedLocale)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3)
            // 사용자가 말할 수 있는 최소 유예 시간 확보
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_MINIMUM_LENGTH_MILLIS, 5000L)
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 2500L)
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 1800L)
        }

        // Flutter listenForMs 후 강제 stopListening (final result가 늦게 올 경우 대비)
        listenTimeoutHandler = mainHandler
        listenTimeoutHandler?.postDelayed({
            if (token == activeListenToken) {
                Log.d(TAG, "[STT] timeout stopListening token=$token")
                recognizer.stopListening()
            }
        }, listenForMs.toLong())

        // SpeechRecognizer 콜백은 메인 스레드에서 발생하므로 mainHandler.post 불필요
        recognizer.setRecognitionListener(object : RecognitionListener {

            override fun onReadyForSpeech(params: Bundle?) {
                if (token != activeListenToken) {
                    Log.d(TAG, "[STT] ignore stale onReadyForSpeech token=$token active=$activeListenToken")
                    return
                }
                Log.d(TAG, "[STT] onReadyForSpeech token=$token")
            }

            override fun onBeginningOfSpeech() {
                if (token != activeListenToken) {
                    Log.d(TAG, "[STT] ignore stale onBeginningOfSpeech token=$token active=$activeListenToken")
                    return
                }
                Log.d(TAG, "[STT] onBeginningOfSpeech token=$token")
            }

            override fun onRmsChanged(rmsdB: Float) {
                if (token != activeListenToken) return
                Log.d(TAG, "[STT] onRmsChanged=$rmsdB token=$token")
            }

            override fun onBufferReceived(buffer: ByteArray?) {}

            override fun onEndOfSpeech() {
                if (token != activeListenToken) {
                    Log.d(TAG, "[STT] ignore stale onEndOfSpeech token=$token active=$activeListenToken")
                    return
                }
                Log.d(TAG, "[STT] onEndOfSpeech token=$token")
            }

            override fun onError(error: Int) {
                if (token != activeListenToken) {
                    Log.d(TAG, "[STT] ignore stale onError=$error token=$token active=$activeListenToken")
                    return
                }
                Log.e(TAG, "[STT] onError=$error latestPartial=$latestPartialText token=$token")

                val partial = latestPartialText?.trim()?.takeIf { it.isNotEmpty() }

                // partial이 있으면 성공으로 반환
                if (partial != null) {
                    finishListeningOnce(token, partial)
                    return
                }

                when (error) {
                    SpeechRecognizer.ERROR_NO_MATCH,
                    SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> {
                        // 정상 종료 (미인식): null 반환
                        finishListeningOnce(token, null)
                    }
                    SpeechRecognizer.ERROR_CLIENT,
                    SpeechRecognizer.ERROR_RECOGNIZER_BUSY -> {
                        // 세션 충돌/클라이언트 오류: error로 반환 (Flutter catch에서 처리)
                        finishListeningOnce(
                            token,
                            null,
                            errorCode = "STT_CLIENT_ERROR",
                            errorMessage = "SpeechRecognizer client error=$error",
                        )
                    }
                    else -> {
                        finishListeningOnce(token, null)
                    }
                }
            }

            override fun onResults(results: Bundle?) {
                if (token != activeListenToken) {
                    Log.d(TAG, "[STT] ignore stale onResults token=$token active=$activeListenToken")
                    return
                }

                val matches = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                // 한국어 우선, 없으면 첫 번째 결과
                val text = (matches?.firstOrNull { containsKorean(it) }
                    ?: matches?.firstOrNull())
                    ?.trim()
                    ?.takeIf { it.isNotEmpty() }

                Log.d(TAG, "[STT] onResults token=$token text=$text matches=$matches")

                finishListeningOnce(token, text ?: latestPartialText?.trim()?.takeIf { it.isNotEmpty() })
            }

            override fun onPartialResults(partialResults: Bundle?) {
                if (token != activeListenToken) return

                val text = partialResults
                    ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    ?.firstOrNull()
                    ?.trim()
                    ?.takeIf { it.isNotEmpty() }

                if (text != null) {
                    latestPartialText = text
                    Log.d(TAG, "[STT] onPartialResults=$text token=$token")
                }
            }

            override fun onEvent(eventType: Int, params: Bundle?) {}
        })

        recognizer.startListening(intent)
        Log.d(TAG, "[STT] startListening token=$token locale=$normalizedLocale timeout=${listenForMs}ms")
    }

    private fun containsKorean(text: String): Boolean {
        return text.any { it in '가'..'힣' || it in 'ㄱ'..'ㆎ' }
    }

    // ── 중단 / 해제 ──────────────────────────────────────────────

    private fun stopVoice(result: MethodChannel.Result) {
        Log.d(TAG, "[STT] stopVoice — invalidating token=$activeListenToken")

        // 토큰 무효화: 이후 모든 pending callback은 stale로 무시됨
        activeListenToken += 1

        cleanupSpeechRecognizer()

        // pending listen result 완료 처리
        pendingListenResult?.success(null)
        pendingListenResult = null

        // TTS 중단
        tts?.stop()
        pendingSpeakResult?.success(null)
        pendingSpeakResult = null

        result.success(null)
    }

    private fun disposeVoice(result: MethodChannel.Result) {
        Log.d(TAG, "[STT] disposeVoice")

        activeListenToken += 1
        cleanupSpeechRecognizer()

        pendingListenResult?.success(null)
        pendingListenResult = null
        pendingSpeakResult?.success(null)
        pendingSpeakResult = null

        tts?.shutdown()
        tts = null
        ttsReady = false

        result.success(null)
    }

    // ── Wake Word 제어 ────────────────────────────────────────────

    private fun startWakeWord(result: MethodChannel.Result) {
        Log.d(TAG, "[WakeWord] startWakeWord")
        if (wakeWordDetector == null) {
            wakeWordDetector = WakeWordDetector(applicationContext) {
                mainHandler.post {
                    Log.d(TAG, "[WakeWord] onDetected → sending event to Flutter")
                    wakeWordEventSink?.success("wakeWord")
                }
            }
        }
        wakeWordDetector?.start()

        if (!wakeWordServiceStarted) {
            startService(Intent(this, WakeWordService::class.java))
            wakeWordServiceStarted = true
        }

        result.success(null)
    }

    private fun pauseWakeWord(result: MethodChannel.Result) {
        Log.d(TAG, "[WakeWord] pauseWakeWord")
        wakeWordDetector?.pause()
        result.success(null)
    }

    private fun resumeWakeWord(result: MethodChannel.Result) {
        Log.d(TAG, "[WakeWord] resumeWakeWord")
        wakeWordDetector?.resume()
        result.success(null)
    }

    private fun stopWakeWord(result: MethodChannel.Result) {
        Log.d(TAG, "[WakeWord] stopWakeWord")
        wakeWordDetector?.stop()
        wakeWordDetector = null

        if (wakeWordServiceStarted) {
            stopService(Intent(this, WakeWordService::class.java))
            wakeWordServiceStarted = false
        }

        result.success(null)
    }

    // ── Activity 생명주기 ─────────────────────────────────────────

    override fun onDestroy() {
        activeListenToken += 1
        cleanupSpeechRecognizer()
        pendingListenResult?.success(null)
        pendingSpeakResult?.success(null)
        tts?.shutdown()

        wakeWordDetector?.stop()
        wakeWordDetector = null
        if (wakeWordServiceStarted) {
            stopService(Intent(this, WakeWordService::class.java))
            wakeWordServiceStarted = false
        }

        super.onDestroy()
    }
}
