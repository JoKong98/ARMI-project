package com.example.armi_tablet_ui

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.util.Log
import com.example.armi_tablet_ui.voice.WakeWordService
import com.example.armi_tablet_ui.voice.speaker.NativeSpeakerVerificationBridge
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodChannel
import java.io.ByteArrayOutputStream
import java.util.Locale

class MainActivity : FlutterActivity() {

    companion object {
        private const val CHANNEL = "armi/native_voice"
        private const val WAKE_WORD_METHOD_CHANNEL = "armi/wake_word"
        private const val WAKE_WORD_EVENT_CHANNEL = "armi/wake_word_events"
        private const val TAG = "ArmiNativeVoice"
    }

    // ── Wake Word ─────────────────────────────────────────────────
    private var wakeWordReceiver: BroadcastReceiver? = null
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
    private var latestPartialText: String = ""
    private var latestFinalText: String = ""
    private var lastSpeechUpdateAt: Long = 0L
    private var listenTimeoutHandler: Handler? = null
    private val sttAudioBuffer = ByteArrayOutputStream()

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

        // ── Native Speaker Verification ───────────────────────────
        NativeSpeakerVerificationBridge(
            context = this,
            binaryMessenger = flutterEngine.dartExecutor.binaryMessenger,
        ).register()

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
        latestPartialText = ""
        latestFinalText = ""
        lastSpeechUpdateAt = 0L
        sttAudioBuffer.reset()
    }

    /**
     * partial/final 후보 목록에서 가장 긴 텍스트를 선택한다.
     */
    private fun selectBestText(matches: List<String>?): String {
        return matches
            ?.map { it.trim() }
            ?.filter { it.isNotEmpty() }
            ?.maxByOrNull { it.length }
            ?: ""
    }

    /**
     * final과 latestPartial 중 더 적절한 텍스트를 반환한다.
     * - final이 비어 있으면 partial 사용
     * - partial이 final보다 2자 이상 길면 partial 사용 (더 완전한 문장)
     * - 그 외에는 final 사용
     */
    private fun resolveRecognizedText(finalText: String): String {
        val finalTrimmed = finalText.trim()
        val partialTrimmed = latestPartialText.trim()
        return when {
            finalTrimmed.isEmpty() && partialTrimmed.isNotEmpty() -> partialTrimmed
            partialTrimmed.length > finalTrimmed.length + 2 -> partialTrimmed
            finalTrimmed.isNotEmpty() -> finalTrimmed
            else -> ""
        }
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
        latestPartialText = ""
        latestFinalText = ""
        lastSpeechUpdateAt = 0L

        Log.d(TAG, "[STT] recognizer destroyed token=$token")

        // Flutter에 결과 전달
        if (errorCode != null) {
            pending.error(errorCode, errorMessage, null)
        } else {
            val capturedBytes = sttAudioBuffer.toByteArray().takeIf { it.isNotEmpty() }
            sttAudioBuffer.reset()
            Log.d(TAG, "[STT] audioBytes=${capturedBytes?.size ?: 0} token=$token")
            pending.success(mapOf("text" to value, "audioBytes" to capturedBytes))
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
        latestPartialText = ""
        latestFinalText = ""
        lastSpeechUpdateAt = 0L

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
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 5)
            // 환자 앱: 빠른 응답보다 "끝까지 듣기" 우선
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_MINIMUM_LENGTH_MILLIS, 4000L)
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
                sttAudioBuffer.reset()
                Log.d(TAG, "[STT] ready token=$token")
            }

            override fun onBeginningOfSpeech() {
                if (token != activeListenToken) {
                    Log.d(TAG, "[STT] ignore stale onBeginningOfSpeech token=$token active=$activeListenToken")
                    return
                }
                lastSpeechUpdateAt = System.currentTimeMillis()
                Log.d(TAG, "[STT] beginningOfSpeech token=$token")
            }

            override fun onRmsChanged(rmsdB: Float) {}

            override fun onBufferReceived(buffer: ByteArray?) {
                buffer?.let { sttAudioBuffer.write(it) }
            }

            override fun onEndOfSpeech() {
                if (token != activeListenToken) {
                    Log.d(TAG, "[STT] ignore stale onEndOfSpeech token=$token active=$activeListenToken")
                    return
                }
                // 즉시 결과를 보내지 않는다 — onResults가 올 때까지 대기
                Log.d(TAG, "[STT] endOfSpeech, waiting final result token=$token latestPartial='$latestPartialText'")
            }

            override fun onError(error: Int) {
                if (token != activeListenToken) {
                    Log.d(TAG, "[STT] ignore stale onError=$error token=$token active=$activeListenToken")
                    return
                }
                Log.e(TAG, "[STT] error=$error latestPartial='$latestPartialText' token=$token")

                // ERROR_NO_MATCH / ERROR_SPEECH_TIMEOUT: 사용자가 실제로 말했으나 final이 안 온 경우
                // → latestPartial로 살린다
                if ((error == SpeechRecognizer.ERROR_NO_MATCH ||
                     error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) &&
                    latestPartialText.isNotBlank()) {
                    Log.d(TAG, "[STT] fallback partial='$latestPartialText' token=$token")
                    finishListeningOnce(token, latestPartialText)
                    return
                }

                when (error) {
                    SpeechRecognizer.ERROR_NO_MATCH,
                    SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> {
                        // partial도 없음 — 미인식 정상 종료
                        finishListeningOnce(token, null)
                    }
                    SpeechRecognizer.ERROR_CLIENT,
                    SpeechRecognizer.ERROR_RECOGNIZER_BUSY -> {
                        // 세션 충돌/클라이언트 오류: Flutter catch에서 처리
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
                val finalText = selectBestText(matches)
                latestFinalText = finalText

                Log.d(TAG, "[STT] final='$finalText' latestPartial='$latestPartialText' token=$token")

                val resolved = resolveRecognizedText(finalText)
                Log.d(TAG, "[STT] resolved='$resolved' token=$token")

                finishListeningOnce(token, resolved.takeIf { it.isNotEmpty() })
            }

            override fun onPartialResults(partialResults: Bundle?) {
                if (token != activeListenToken) return

                val matches = partialResults?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                val text = selectBestText(matches)

                if (text.isNotEmpty()) {
                    // 더 길거나 같은 길이일 때만 갱신 (퇴행 방지)
                    if (text.length >= latestPartialText.length) {
                        latestPartialText = text
                    }
                    lastSpeechUpdateAt = System.currentTimeMillis()
                    Log.d(TAG, "[STT] partial='$text' latestPartial='$latestPartialText' token=$token")
                }
            }

            override fun onEvent(eventType: Int, params: Bundle?) {}
        })

        recognizer.startListening(intent)
        Log.d(TAG, "[STT] startListening epochMs=${System.currentTimeMillis()} token=$token locale=$normalizedLocale timeout=${listenForMs}ms silence=2500ms minSpeech=4000ms")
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

        // BroadcastReceiver 등록 (최초 1회)
        if (wakeWordReceiver == null) {
            wakeWordReceiver = object : BroadcastReceiver() {
                override fun onReceive(context: Context, intent: Intent) {
                    if (intent.action != WakeWordService.BROADCAST_ACTION) return
                    Log.d(TAG, "[WakeWord] broadcast received")
                    val payload = mapOf(
                        "type" to "wakeWordDetected",
                        "text" to (intent.getStringExtra(WakeWordService.EXTRA_RAW_TEXT) ?: ""),
                        "wakeWord" to (intent.getStringExtra(WakeWordService.EXTRA_WAKE_WORD) ?: ""),
                        "commandText" to (intent.getStringExtra(WakeWordService.EXTRA_COMMAND_TEXT) ?: ""),
                        "audioBytes" to intent.getByteArrayExtra(WakeWordService.EXTRA_AUDIO_BYTES),
                    )
                    wakeWordEventSink?.success(payload)
                }
            }
            val filter = IntentFilter(WakeWordService.BROADCAST_ACTION)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                registerReceiver(wakeWordReceiver, filter, RECEIVER_NOT_EXPORTED)
            } else {
                @Suppress("UnspecifiedRegisterReceiverFlag")
                registerReceiver(wakeWordReceiver, filter)
            }
        }

        // 서비스 기동 + ACTION_START
        startService(Intent(this, WakeWordService::class.java).apply {
            action = WakeWordService.ACTION_START
        })
        wakeWordServiceStarted = true

        result.success(null)
    }

    private fun pauseWakeWord(result: MethodChannel.Result) {
        Log.d(TAG, "[WakeWord] pauseWakeWord")
        startService(Intent(this, WakeWordService::class.java).apply {
            action = WakeWordService.ACTION_PAUSE
        })
        result.success(null)
    }

    private fun resumeWakeWord(result: MethodChannel.Result) {
        Log.d(TAG, "[WakeWord] resumeWakeWord")
        startService(Intent(this, WakeWordService::class.java).apply {
            action = WakeWordService.ACTION_RESUME
        })
        result.success(null)
    }

    private fun stopWakeWord(result: MethodChannel.Result) {
        Log.d(TAG, "[WakeWord] stopWakeWord")
        startService(Intent(this, WakeWordService::class.java).apply {
            action = WakeWordService.ACTION_STOP
        })
        unregisterWakeWordReceiver()

        if (wakeWordServiceStarted) {
            stopService(Intent(this, WakeWordService::class.java))
            wakeWordServiceStarted = false
        }

        result.success(null)
    }

    private fun unregisterWakeWordReceiver() {
        wakeWordReceiver?.let {
            try { unregisterReceiver(it) } catch (e: Exception) {
                Log.w(TAG, "[WakeWord] unregisterReceiver failed: $e")
            }
            wakeWordReceiver = null
        }
    }

    // ── Activity 생명주기 ─────────────────────────────────────────

    override fun onDestroy() {
        activeListenToken += 1
        cleanupSpeechRecognizer()
        pendingListenResult?.success(null)
        pendingSpeakResult?.success(null)
        tts?.shutdown()

        unregisterWakeWordReceiver()
        if (wakeWordServiceStarted) {
            stopService(Intent(this, WakeWordService::class.java))
            wakeWordServiceStarted = false
        }

        super.onDestroy()
    }
}
