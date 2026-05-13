package com.example.armi_tablet_ui.voice.speaker

import android.content.Context
import android.util.Log
import java.io.File

/**
 * Flutter asset에 번들된 발화자 검증 모델을 내부 저장소로 복사·관리한다.
 *
 * Android에서 Flutter asset은 APK 내 `flutter_assets/` 아래에 위치한다.
 * 내부 복사 경로: context.filesDir/native_models/speaker/{MODEL_NAME}
 *
 * 재복사 조건: 파일이 없거나 size == 0
 */
internal class NativeModelAssetManager(private val context: Context) {

    companion object {
        private const val TAG = "NativeSpeakerModel"
        const val MODEL_NAME =
            "3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx"
        private const val FLUTTER_ASSET_PATH = "flutter_assets/assets/models/$MODEL_NAME"
        private const val MODELS_DIR = "native_models/speaker"
    }

    /**
     * 모델 파일을 내부 저장소로 복사한다.
     * 이미 존재하고 size > 0이면 재복사하지 않는다.
     *
     * @return 복사된(또는 기존) 모델 File
     * @throws Exception asset 열기 실패 또는 IO 오류
     */
    fun ensureModelCopied(): File {
        val dest = getModelFile()

        if (dest.exists() && dest.length() > 0) {
            Log.d(TAG, "already exists path=${dest.absolutePath} size=${dest.length()}")
            return dest
        }

        dest.parentFile?.mkdirs()
        Log.d(TAG, "copy start asset=$FLUTTER_ASSET_PATH")
        val start = System.currentTimeMillis()

        try {
            context.assets.open(FLUTTER_ASSET_PATH).use { input ->
                dest.outputStream().use { output ->
                    input.copyTo(output, bufferSize = 8 * 1024)
                }
            }
            val elapsed = System.currentTimeMillis() - start
            Log.d(TAG, "copy done path=${dest.absolutePath} size=${dest.length()} elapsedMs=$elapsed")
        } catch (e: Exception) {
            Log.e(TAG, "copy failed error=$e")
            // 불완전 파일 제거
            if (dest.exists()) dest.delete()
            throw e
        }

        return dest
    }

    /** 내부 저장소의 모델 파일 참조를 반환한다 (존재 여부 무관). */
    fun getModelFile(): File = File(File(context.filesDir, MODELS_DIR), MODEL_NAME)

    /**
     * 현재 모델 파일 상태 Map을 반환한다.
     * Flutter getStatus() 응답에 병합하여 사용한다.
     */
    fun getModelStatus(): Map<String, Any?> {
        val file = getModelFile()
        val exists = file.exists() && file.length() > 0
        return mapOf(
            "modelName" to MODEL_NAME,
            "modelPath" to file.absolutePath,
            "modelExists" to exists,
            "modelSizeBytes" to if (file.exists()) file.length() else 0L,
        )
    }
}
