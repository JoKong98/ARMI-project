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
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.util.Locale

class MainActivity : FlutterActivity() {

    companion object {
        private const val CHANNEL = "armi/native_voice"
        private const val TAG = "ArmiNativeVoice"
        private const val UTTERANCE_ID = "armi_utterance"
    }

    private var tts: TextToSpeech? = null
    private var speechRecognizer: SpeechRecognizer? = null
    private var ttsReady = false

    private var pendingSpeakResult: MethodChannel.Result? = null
    private var pendingListenResult: MethodChannel.Result? = null
    private var listenTimeoutHandler: Handler? = null
    private var latestPartialText: String? = null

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
    }

    // ── 초기화 ────────────────────────────────────────────────────

    private fun initializeVoice(result: MethodChannel.Result) {
        initializeTts()
        initializeSpeechRecognizer()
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
                tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                    override fun onStart(utteranceId: String?) {
                        Log.d(TAG, "TTS onStart: $utteranceId")
                    }

                    override fun onDone(utteranceId: String?) {
                        Log.d(TAG, "TTS onDone: $utteranceId")
                        mainHandler.post {
                            pendingSpeakResult?.success(null)
                            pendingSpeakResult = null
                        }
                    }

                    @Deprecated("Deprecated in Java")
                    override fun onError(utteranceId: String?) {
                        Log.w(TAG, "TTS onError: $utteranceId")
                        mainHandler.post {
                            pendingSpeakResult?.success(null)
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

    private fun initializeSpeechRecognizer() {
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            Log.w(TAG, "SpeechRecognizer not available on this device")
            return
        }
        speechRecognizer = SpeechRecognizer.createSpeechRecognizer(this)
        Log.d(TAG, "SpeechRecognizer created")
    }

    // ── TTS speak ────────────────────────────────────────────────

    private fun speak(text: String, result: MethodChannel.Result) {
        if (!ttsReady || tts == null) {
            Log.w(TAG, "TTS not ready — skipping speak")
            result.success(null)
            return
        }

        // 이전 speak 결과가 남아 있으면 즉시 완료
        pendingSpeakResult?.success(null)
        pendingSpeakResult = result

        val speakResult = tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, UTTERANCE_ID)
        if (speakResult == TextToSpeech.ERROR) {
            Log.e(TAG, "TTS speak() returned ERROR")
            pendingSpeakResult?.success(null)
            pendingSpeakResult = null
        }
    }

    // ── STT listenOnce ───────────────────────────────────────────

    private fun listenOnce(localeId: String, listenForMs: Int, result: MethodChannel.Result) {
        val recognizer = speechRecognizer
        if (recognizer == null) {
            Log.w(TAG, "SpeechRecognizer not initialized — returning null")
            result.success(null)
            return
        }

        // 이전 pending 결과 정리
        pendingListenResult?.success(null)
        pendingListenResult = result
        latestPartialText = null

        // Normalize: 언더스코어 → 하이픈, IETF language tag 형식 보장 (ko-KR)
        val normalizedLocale = localeId.replace('_', '-')
        Log.d(TAG, "listenOnce localeId=$normalizedLocale")

        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, normalizedLocale)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, normalizedLocale)
            putExtra(RecognizerIntent.EXTRA_ONLY_RETURN_LANGUAGE_PREFERENCE, normalizedLocale)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3)
        }

        // listenForMs 후 강제 종료 (final result가 오지 않을 경우 대비)
        listenTimeoutHandler = mainHandler
        listenTimeoutHandler?.postDelayed({
            Log.d(TAG, "listenOnce timeout — calling stopListening()")
            recognizer.stopListening()
        }, listenForMs.toLong())

        recognizer.setRecognitionListener(object : RecognitionListener {

            private fun completePending(text: String?) {
                listenTimeoutHandler?.removeCallbacksAndMessages(null)
                mainHandler.post {
                    val pending = pendingListenResult
                    pendingListenResult = null
                    pending?.success(text?.takeIf { it.isNotBlank() })
                }
            }

            override fun onReadyForSpeech(params: Bundle?) {
                Log.d(TAG, "onReadyForSpeech")
            }

            override fun onBeginningOfSpeech() {
                Log.d(TAG, "onBeginningOfSpeech")
            }

            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}

            override fun onEndOfSpeech() {
                Log.d(TAG, "onEndOfSpeech")
                listenTimeoutHandler?.removeCallbacksAndMessages(null)
            }

            override fun onError(error: Int) {
                Log.w(TAG, "onError: $error (latestPartial=$latestPartialText)")
                // ERROR_NO_MATCH(7), ERROR_SPEECH_TIMEOUT(6) — partial이 있으면 그걸 반환
                completePending(latestPartialText)
            }

            override fun onResults(results: Bundle?) {
                val matches = results
                    ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                Log.d(TAG, "recognition results=$matches")
                val selected = matches?.firstOrNull { containsKorean(it) }
                    ?: matches?.firstOrNull()
                Log.d(TAG, "selected result=$selected")
                completePending(selected ?: latestPartialText)
            }

            override fun onPartialResults(partialResults: Bundle?) {
                val partial = partialResults
                    ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    ?.firstOrNull()
                if (!partial.isNullOrBlank()) {
                    latestPartialText = partial
                    Log.d(TAG, "onPartialResults: $partial")
                }
            }

            override fun onEvent(eventType: Int, params: Bundle?) {}
        })

        recognizer.startListening(intent)
        Log.d(TAG, "SpeechRecognizer.startListening() called (locale=$normalizedLocale, timeout=${listenForMs}ms)")
    }

    private fun containsKorean(text: String): Boolean {
        return text.any { it in '가'..'힣' || it in 'ㄱ'..'ㆎ' }
    }

    // ── 중단 / 해제 ──────────────────────────────────────────────

    private fun stopVoice(result: MethodChannel.Result) {
        listenTimeoutHandler?.removeCallbacksAndMessages(null)
        try {
            speechRecognizer?.stopListening()
        } catch (e: Exception) {
            Log.w(TAG, "stopListening error: $e")
        }
        tts?.stop()

        // TTS pending 즉시 완료
        pendingSpeakResult?.success(null)
        pendingSpeakResult = null

        result.success(null)
    }

    private fun disposeVoice(result: MethodChannel.Result) {
        listenTimeoutHandler?.removeCallbacksAndMessages(null)

        // 대기 중인 Dart future 완료 처리
        pendingListenResult?.success(null)
        pendingListenResult = null
        pendingSpeakResult?.success(null)
        pendingSpeakResult = null

        speechRecognizer?.destroy()
        speechRecognizer = null

        tts?.shutdown()
        tts = null
        ttsReady = false

        result.success(null)
    }

    // ── Activity 생명주기 ─────────────────────────────────────────

    override fun onDestroy() {
        listenTimeoutHandler?.removeCallbacksAndMessages(null)
        pendingListenResult?.success(null)
        pendingSpeakResult?.success(null)
        speechRecognizer?.destroy()
        tts?.shutdown()
        super.onDestroy()
    }
}
